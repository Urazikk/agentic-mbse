"""Adaptateur local : un seul worker moteur, validation explicite et stockage V2 isolé."""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import secrets
import threading
import time
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

from benchmark.fournisseurs import FOURNISSEURS, PLATEFORMES
from interface import document, session
from orchestration import quota
from sf5 import import_capella as ic
from studio import providers as provider_settings

APP = Path(__file__).resolve().parent.parent
IDENTIFIANT = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
DEMO_CASES = [{"id": "drone_s2_provisoire", "label": "Drone de surveillance",
               "description": "Démo hors ligne : cinq exigences et réponses préenregistrées du projet."}]
LABELS = {"faux": "Démo hors ligne", "codestral": "Mistral · Codestral",
          "ministral-14b": "Mistral · Ministral 14B", "ministral-8b": "Mistral · Ministral 8B",
          "mistral-small": "Mistral Small", "mistral-large": "Mistral Large",
          "groq-gptoss": "Groq", "gemini-flash": "Google Gemini", "ollama-qwen": "Ollama · local"}
STATUS = {"exporte": "exported", "export_incomplet": "export_incomplete", "refuse": "rejected",
          "echec": "failed", "interrompu": "interrupted", "en_pause": "awaiting_review"}
SECRETS_ENV = {f["cle"] for f in [*FOURNISSEURS.values(), *PLATEFORMES.values()] if f.get("cle")}
SECRETS_ENV |= provider_settings.SECRET_KEYS
DISABLED_ENV = {"CAPELLA_HOME", "CAPELLA_WORKSPACE", "CAPELLA_DIAGRAMMES", "CAPELLA_OUVRIR",
                "GROQ_MODELE", "GEMINI_MODELE", "OLLAMA_URL", "OLLAMA_NUM_CTX",
                "MISTRAL_REQUETES_MINUTE", "LIMITE_TOKENS_MOIS"}


class APIError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.chmod(0o600)
    temporary.replace(path)


def _identifier(value: str) -> str:
    if not isinstance(value, str) or not IDENTIFIANT.fullmatch(value):
        raise APIError(400, "invalid_id", "Identifiant invalide.")
    return value


def _inside(path: Path, parent: Path) -> Path:
    resolved = path.resolve()
    if not resolved.is_relative_to(parent.resolve()):
        raise APIError(400, "invalid_path", "Le fichier sort du dossier de travail autorisé.")
    return resolved


def _fields(data: dict, allowed: set[str]) -> None:
    if not isinstance(data, dict) or set(data) - allowed:
        raise APIError(400, "invalid_fields", "Champs de requête inconnus ou format incorrect.")


def _text(value, maximum=60_000) -> str:
    if not isinstance(value, str) or len(value) > maximum:
        raise APIError(400, "invalid_text", f"Texte attendu, limité à {maximum} caractères.")
    return value.strip()


class StudioService:
    """Une instance par processus. Aucune configuration ni sortie de V1 n'est chargée."""

    def __init__(self, base: Path | str | None = None):
        self.base = Path(base or os.getenv("PFE_MBSE_ROOT") or APP.parent).resolve()
        self.data = self.base / "Donnees"
        self.runs = self.data / "analyses"
        self.imports = self.data / "imports"
        self.workspace = self.base / "Modeles" / "Workspace-V2"
        self.config_file = self.data / "config.env"
        for path in (self.data, self.runs, self.imports, self.runs / "studio"):
            path.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.token = secrets.token_urlsafe(32)
        self.lock = threading.RLock()
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="mbse-moteur")
        self.jobs: dict[str, dict] = {}
        self.busy: set[str] = set()
        self.testing_connection = False
        self._ollama_probe: tuple[tuple[str, str], float, dict] | None = None
        self.config_values: dict[str, str] = {}
        for name in SECRETS_ENV | DISABLED_ENV:
            os.environ.pop(name, None)
        # Diagrammes natifs vérifiés sur une copie dans Capella 7.0.1 sur ce Mac.
        os.environ["CAPELLA_DIAGRAMMES"] = "1"
        os.environ["CAPELLA_OUVRIR"] = "0"
        # Lecture d'un format env restreint, sans interpolation ni chargement du .env du dépôt.
        if self.config_file.exists():
            for line in self.config_file.read_text(encoding="utf-8").splitlines():
                key, sep, value = line.partition("=")
                if sep and (key in SECRETS_ENV or key == "STUDIO_PROVIDER"
                            or key.startswith(("STUDIO_MODEL_", "STUDIO_URL_"))):
                    self.config_values[key] = value
            self.config_file.chmod(0o600)
        for key in SECRETS_ENV:
            if self.config_values.get(key):
                os.environ[key] = self.config_values[key]
        quota.FICHIER = self.data / "quota.json"
        # Initialise le checkpointer avant que les threads HTTP puissent le consulter.
        session._points(self.runs)

    def close(self):
        self.executor.shutdown(wait=True)

    def _redact(self, value):
        text = json.dumps(value, ensure_ascii=False)
        for key in SECRETS_ENV:
            secret = self.config_values.get(key, "")
            if len(secret) >= 8:
                text = text.replace(secret, "***").replace(secret[-8:], "***")
        return json.loads(text)

    def config(self) -> dict:
        with self.lock:
            providers = [{"id": "faux", "label": LABELS["faux"], "configured": True, "local": True}]
            for name, value in provider_settings.CATALOGUE.items():
                effective = provider_settings.settings(name, self.config_values)
                local = bool(effective["url"]) and provider_settings.local_url(effective["url"])
                requires_key = bool(value.get("cle")) and not local
                configured = bool(effective["modele"] and effective["url"]
                                  and (not requires_key or self.config_values.get(value["cle"])))
                availability = {}
                if name == "ollama-qwen":
                    probe_key = (effective["url"], effective["modele"])
                    if (self._ollama_probe is None or self._ollama_probe[0] != probe_key
                            or time.monotonic() - self._ollama_probe[1] >= 5):
                        self._ollama_probe = (probe_key, time.monotonic(),
                                              provider_settings.ollama_availability(effective))
                    availability = self._ollama_probe[2]
                    configured = bool(availability["available"])
                providers.append({"id": name, "label": value.get("label", LABELS.get(name, name)),
                                  "configured": configured, "local": local, "requires_key": requires_key,
                                  "key_saved": bool(self.config_values.get(value.get("cle"))),
                                  "model": effective["modele"], "base_url": effective["url"],
                                  "custom_url": name in {"custom", "ollama-qwen"},
                                  "console_url": value.get("console_url",
                                      provider_settings.CONSOLES.get(value.get("cle"), "")),
                                  "description": value.get("description", "Modèle et clé configurables sur ce poste."),
                                  **availability})
            return {"providers": providers, "default_provider": self.config_values.get("STUDIO_PROVIDER", "faux"),
                    "demo_cases": DEMO_CASES, "csrf_token": self.token,
                    "capella": self.capella_config()}

    def _capella_home(self):
        tools = self.base / "Outils"
        candidates = [*tools.glob("*/Capella.app"), *tools.glob("Capella.app"), *tools.glob("*")]
        for home in candidates:
            _inside(home, tools)
            if ic.executable(home).is_file() and ic.plugins(home):
                return home
        return None

    def capella_config(self):
        home = self._capella_home()
        return {"installed": home is not None, "version": ic.version_capella(home) if home else None,
                "requirements": ic.PLUGIN_EXIGENCES in ic.plugins(home) if home else False,
                "auto_import": False, "validation": "not_checked"}

    def _connection_values(self, data: dict) -> tuple[str, dict]:
        """Valide un formulaire sans modifier ni le disque, ni le client actif."""
        _fields(data, {"provider", "api_key", "model", "base_url", "remove_key"})
        provider = data.get("provider")
        if not isinstance(provider, str) or provider not in {"faux", *provider_settings.CATALOGUE}:
            raise APIError(400, "invalid_provider", "Fournisseur inconnu.")
        if type(data.get("remove_key", False)) is not bool:
            raise APIError(400, "invalid_key", "Le champ remove_key attend un booléen.")
        values = dict(self.config_values)
        profile = provider_settings.CATALOGUE.get(provider, {})
        key_name = profile.get("cle")
        key = _text(data.get("api_key", ""), 512)
        if key and (not key_name or not re.fullmatch(r"[!-~]{16,512}", key)):
            raise APIError(400, "invalid_key", "Utilisez une clé API de 16 à 512 caractères, sans espace.")
        if data.get("remove_key"):
            if not key_name or key:
                raise APIError(400, "invalid_key", "Choisissez de remplacer ou de supprimer la clé, pas les deux.")
            values.pop(key_name, None)
        if key:
            values[key_name] = key
        if "model" in data:
            model = _text(data["model"], 200)
            if model and (provider == "faux" or not provider_settings.MODEL.fullmatch(model)):
                raise APIError(400, "invalid_model", "Nom de modèle invalide.")
            if model:
                values["STUDIO_MODEL_" + provider] = model
            else:
                values.pop("STUDIO_MODEL_" + provider, None)
        if "base_url" in data:
            raw = _text(data["base_url"], 500)
            if provider not in {"custom", "ollama-qwen"}:
                if raw != profile.get("url", ""):
                    raise APIError(400, "invalid_url", "Choisissez « Autre API » pour modifier l’adresse.")
            else:
                try:
                    url = provider_settings.validate_url(raw or profile["url"])
                except ValueError as exc:
                    raise APIError(400, "invalid_url", str(exc)) from None
                if provider == "ollama-qwen" and not provider_settings.local_url(url):
                    raise APIError(400, "invalid_url", "Ce profil Ollama est réservé au serveur local de ce poste.")
                old = values.get("STUDIO_URL_" + provider, profile["url"])
                if url != old and key_name and values.get(key_name) and not key:
                    raise APIError(400, "key_for_new_url", "L’adresse a changé. Saisissez la clé destinée "
                                   "à cette nouvelle API, ou supprimez la clé enregistrée.")
                values["STUDIO_URL_" + provider] = url
        if not data.get("remove_key"):
            values["STUDIO_PROVIDER"] = provider
        return provider, values

    def _settings_available(self):
        if self.testing_connection or any(j["state"] in {"queued", "running"} for j in self.jobs.values()):
            raise APIError(409, "busy", "Attendez la fin de l’opération avant de modifier ou tester les réglages.")

    def configure(self, data: dict) -> dict:
        with self.lock:
            self._settings_available()
            _, values = self._connection_values(data)
            temporary = self.config_file.with_suffix(".tmp")
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                stream.write("".join(f"{k}={v}\n" for k, v in sorted(values.items())))
            temporary.chmod(0o600)  # normalise aussi un ancien fichier temporaire
            temporary.replace(self.config_file)
            self.config_values = values
            self._ollama_probe = None
            for key in SECRETS_ENV:
                if values.get(key):
                    os.environ[key] = values[key]
                else:
                    os.environ.pop(key, None)
            # Les clients en pause seront reconstruits avec la nouvelle configuration.
            for run_id in self._known_ids():
                if self._sidecar(run_id)["provider"] != "faux":
                    session._LLMS.pop(run_id, None)
            return self.config()

    def test_connection(self, data: dict) -> dict:
        with self.lock:
            self._settings_available()
            provider, values = self._connection_values(data)
            if provider == "faux":
                return {"ok": True, "message": "Le mode exemple fonctionne sans connexion ni clé.",
                        "latency_ms": 0, "model": ""}
            config = self._provider_config(provider, values)
            # La clé transitoire n'entre jamais dans l'environnement, les journaux ou le fichier de configuration.
            key = values.get(config.get("cle"), "")
            self.testing_connection = True
        start = time.monotonic()
        try:
            result = provider_settings.connection(config, key)
            return result | {"latency_ms": round((time.monotonic() - start) * 1000), "model": config["modele"]}
        finally:
            with self.lock:
                self.testing_connection = False

    def upload(self, files: list[tuple[str, bytes]], text: str = "") -> dict:
        text = _text(text)
        if not files or len(files) > 20 or sum(len(data) for _, data in files) > 20 * 1024 * 1024:
            raise APIError(400, "upload_limit", "Déposez 1 à 20 fichiers, de 20 Mo au total maximum.")
        wrappers = []
        for name, data in files:
            if not name or Path(name).name != name or "\\" in name or "\x00" in name or len(name) > 240:
                raise APIError(400, "invalid_filename", "Nom de fichier invalide.")
            value = io.BytesIO(data)
            value.name = name
            wrappers.append(value)
        entry = SimpleNamespace(text=text, files=wrappers)
        upload_id = uuid.uuid4().hex
        folder = self.imports / upload_id
        if document.est_projet(entry):
            project, error = document.lire_projet(entry, folder / "projet")
            if error:
                raise APIError(400, "unreadable_upload", error)
            aird = _inside(Path(project["aird"]), folder)
            case = session.cas_depuis_projet(str(aird), project["projet"], text)
            kind, names, extracted = "capella", project["noms"], ""
        else:
            doc, error = document.lire(entry)
            if error or not doc:
                raise APIError(400, "unreadable_upload", error or "Document vide.")
            case = session.cas_depuis_document(doc["texte"])
            kind, names, extracted = "document", doc["noms"], doc["texte"]
            folder.mkdir(parents=True, exist_ok=True, mode=0o700)
            for name, data in files:
                (folder / name).write_bytes(data)
        stored = {"upload_id": upload_id, "kind": kind, "names": names, "text": extracted,
                  "scenario": case["scenario"], "requirements_count": len(case.get("exigences_fournies", [])),
                  "case": case}
        _write_json(folder / "upload.json", stored)
        return {key: value for key, value in stored.items() if key != "case"}

    def _known_ids(self):
        return [p.stem for p in (self.runs / "studio").glob("*.json") if IDENTIFIANT.fullmatch(p.stem)]

    def _sidecar(self, run_id: str) -> dict:
        path = self.runs / "studio" / f"{_identifier(run_id)}.json"
        if not path.is_file():
            raise APIError(404, "not_found", "Analyse introuvable dans cette application.")
        _inside(path, self.runs)
        return json.loads(path.read_text(encoding="utf-8"))

    def _save_sidecar(self, run_id, value):
        _write_json(self.runs / "studio" / f"{_identifier(run_id)}.json", value)

    def _provider_config(self, provider: str, values: dict | None = None) -> dict:
        values = self.config_values if values is None else values
        config = provider_settings.settings(provider, values)
        if not config["modele"] or not provider_settings.MODEL.fullmatch(config["modele"]):
            raise APIError(400, "missing_model", "Indiquez le nom du modèle dans les réglages.")
        try:
            config["url"] = provider_settings.validate_url(config["url"])
        except ValueError as exc:
            raise APIError(400, "invalid_url", str(exc)) from None
        if config.get("cle") and not values.get(config["cle"]):
            if provider_settings.local_url(config["url"]):
                config["cle"] = None
            else:
                raise APIError(400, "missing_key", "Configurez la clé de ce fournisseur dans les réglages.")
        return config

    def _effective_provider(self, provider: str) -> str:
        if provider == "faux":
            return provider
        return provider_settings.register(self._provider_config(provider))

    def _restore_provider(self, run_id: str, meta: dict):
        """Reprise avec le modèle d'origine, jamais avec une clé envoyée à une ancienne adresse."""
        provider = meta["provider"]
        if provider == "faux":
            return
        current = self._provider_config(provider)
        saved = meta.get("provider_config")
        if not saved:  # analyses antérieures aux profils : le moteur garde son ancien nom de modèle
            return
        if saved.get("url") != current["url"]:
            raise APIError(409, "provider_changed", "L’adresse de cette API a changé depuis l’analyse. "
                           "Rétablissez son adresse et sa clé dans les réglages avant de reprendre.")
        if (set(saved) - provider_settings.CONFIG_FIELDS or saved.get("cle") != current.get("cle")
                or not provider_settings.MODEL.fullmatch(saved.get("modele", ""))):
            raise APIError(409, "provider_changed", "La connexion de cette analyse doit être reconfigurée.")
        name = provider_settings.register(saved)
        if session._meta(self.runs, run_id).get("llm") != name:
            raise APIError(409, "unsafe_session", "Le profil enregistré ne correspond pas à cette analyse.")

    def create_session(self, data: dict) -> dict:
        _fields(data, {"text", "upload_id", "case_id", "provider", "max_corrections", "title"})
        with self.lock:
            if self.testing_connection:
                raise APIError(409, "busy", "Attendez la fin du test de connexion avant de lancer une analyse.")
            provider = data.get("provider", self.config_values.get("STUDIO_PROVIDER", "faux"))
            if not isinstance(provider, str) or provider not in {"faux", *provider_settings.CATALOGUE}:
                raise APIError(400, "invalid_provider", "Fournisseur inconnu.")
            text, title = _text(data.get("text", "")), _text(data.get("title", ""), 160)
            limit = data.get("max_corrections", 3)
            if type(limit) is not int or not 0 <= limit <= 5:
                raise APIError(400, "invalid_limit", "Le nombre de corrections doit être compris entre 0 et 5.")
            case_id, upload_id = data.get("case_id"), data.get("upload_id")
            if case_id:
                if not isinstance(case_id, str) or case_id not in {c["id"] for c in DEMO_CASES} or text or upload_id:
                    raise APIError(400, "invalid_case", "Choisissez un cas de démonstration seul, sans autre entrée.")
                case = case_id
                scenario = "S2"
            elif provider == "faux":
                raise APIError(400, "demo_only", "La démo rejoue un cas enregistré. Sélectionnez le drone "
                               "ou configurez un LLM pour votre besoin.")
            elif upload_id:
                path = self.imports / _identifier(upload_id) / "upload.json"
                _inside(path, self.imports)
                if not path.is_file():
                    raise APIError(404, "upload_not_found", "Document importé introuvable.")
                case = json.loads(path.read_text(encoding="utf-8"))["case"]
                if text:
                    if case["scenario"] == "S3":
                        case["besoin"] = text
                    else:
                        raise APIError(400, "duplicate_input", "Le texte doit être joint au dépôt du document.")
                scenario = case["scenario"]
            elif text:
                case = session.cas_depuis_message(text)
                scenario = case["scenario"]
            else:
                raise APIError(400, "missing_input", "Saisissez un besoin ou déposez un document.")
            effective = self._effective_provider(provider)
            connection = self._provider_config(provider) if provider != "faux" else None
            model = session.MODELES["modèle Capella vide"]
            if isinstance(case, dict) and case.get("modele_entree"):
                model = str(_inside(Path(case["modele_entree"]), self.imports))
            job = self._new_job()

            def launch():
                def start(run_id):
                    with self.lock:
                        job["session_id"] = run_id
                        self.busy.add(run_id)
                        self._save_sidecar(run_id, {"title": title, "provider": provider, "scenario": scenario,
                                                  "provider_config": connection, "demo": provider == "faux",
                                                  "updated": _now(), "steps": []})
                session.lancer(case, effective, modele=model, max_corrections=limit, sortie=self.runs,
                               en_place=False, suivi=lambda step: self._step(job, step), au_depart=start)

            self._submit(job, launch)
            return {"job_id": job["id"], "session_id": None}

    def _new_job(self, run_id=None):
        job = {"id": uuid.uuid4().hex, "state": "queued", "session_id": run_id, "steps": [], "error": None}
        self.jobs[job["id"]] = job
        return job

    def _step(self, job, step):
        with self.lock:
            job["steps"].append(self._redact(step))

    def _submit(self, job, action):
        def work():
            with self.lock:
                job["state"] = "running"
            error = None
            try:
                action()
            except Exception as exc:
                error = {"code": "engine_error", "message": self._redact(str(exc))[:1000]}
            finally:
                with self.lock:
                    job["error"] = error
                    run_id = job["session_id"]
                    if run_id:
                        self.busy.discard(run_id)
                        meta = self._sidecar(run_id)
                        meta["steps"] = meta.get("steps", []) + job["steps"]
                        meta["updated"] = _now()
                        meta["last_error"] = job["error"]
                        self._save_sidecar(run_id, meta)
                    job["state"] = "failed" if error else "done"
        self.executor.submit(work)

    def job(self, job_id: str) -> dict:
        with self.lock:
            job = self.jobs.get(_identifier(job_id))
            if not job:
                raise APIError(404, "not_found", "Opération introuvable après ce démarrage de l'application.")
            return json.loads(json.dumps(job))

    def _validate_engine_meta(self, run_id):
        meta = session._meta(self.runs, run_id)
        case = Path(meta["cas"])
        if case.resolve() not in {(session.DEFINITIONS / f"{c['id']}.json").resolve() for c in DEMO_CASES}:
            _inside(case, self.runs / "reprise")
        if meta.get("en_place"):
            raise APIError(409, "unsafe_session", "Cette analyse demande une écriture en place interdite.")
        blank = Path(session.MODELES["modèle Capella vide"]).resolve()
        if meta.get("modele") and Path(meta["modele"]).resolve() != blank:
            _inside(Path(meta["modele"]), self.imports)

    def _detail(self, run_id: str, artifacts=True) -> dict:
        meta = self._sidecar(run_id)
        self._validate_engine_meta(run_id)
        view = session.lire(run_id, self.runs)
        pause = view.get("pause") or {}
        model = view.get("etat") or pause.get("etat") or {}
        status = "awaiting_review" if view["en_pause"] else STATUS.get(view["statut"], "interrupted")
        if run_id in self.busy:
            status = "running"
        revision_data = {"view": view, "last_decision": meta.get("last_decision")}
        revision = hashlib.sha256(json.dumps(revision_data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        items = self._artifacts(run_id, view) if artifacts and status in {"exported", "export_incomplete"} else []
        view["fichiers"] = [Path(name).name for name in view.get("fichiers", [])]
        steps = list(meta.get("steps", []))
        for job in self.jobs.values():
            if job["session_id"] == run_id and job["state"] in {"queued", "running"}:
                steps += job["steps"]
        return self._redact({"id": run_id, "title": meta["title"] or model.get("titre") or "Nouvelle analyse",
                             "status": status, "revision": revision, "provider": meta["provider"],
                             "view": view, "model": model,
                             "anomalies": pause.get("anomalies", meta.get("anomalies", [])),
                             "demo": meta["demo"], "artifacts": items, "steps": steps,
                             "capella": {k: v for k, v in meta.get("capella", {}).items() if k != "report_path"},
                             "updated": meta["updated"], "scenario": meta["scenario"], "error": meta.get("last_error")})

    def detail(self, run_id):
        with self.lock:
            return self._detail(run_id)

    def list_sessions(self):
        with self.lock:
            results = []
            for run_id in self._known_ids():
                try:
                    value = self._detail(run_id, artifacts=False)
                    results.append({key: value[key] for key in ("id", "title", "status", "updated", "scenario")}
                                   | {"requirement_count": len(value["model"].get("exigences", []))})
                except (APIError, ValueError, OSError, KeyError):
                    continue
            return {"sessions": sorted(results, key=lambda v: v["updated"], reverse=True)}

    def decide(self, run_id: str, data: dict, resume=False):
        _fields(data, {"revision"} if resume else {"revision", "verdict", "comment"})
        with self.lock:
            if self.testing_connection:
                raise APIError(409, "busy", "Attendez la fin du test de connexion avant de reprendre une analyse.")
            current = self._detail(run_id, artifacts=False)
            if run_id in self.busy or data.get("revision") != current["revision"]:
                raise APIError(409, "stale_revision", "Cette proposition a évolué ou une opération est en cours. "
                               "Rechargez-la.")
            if resume:
                if current["status"] != "interrupted":
                    raise APIError(409, "not_interrupted", "Cette analyse n'est pas interrompue.")
            elif not current["view"]["en_pause"]:
                raise APIError(409, "not_paused", "Cette analyse n'attend pas de validation.")
            verdict = data.get("verdict")
            comment = _text(data.get("comment", ""), 6000)
            if not resume and (verdict not in {"accord", "refus"} or (verdict == "refus" and not comment)):
                raise APIError(400, "invalid_decision", "Choisissez accord ou refus ; "
                               "précisez les corrections en cas de refus.")
            meta = self._sidecar(run_id)
            self._restore_provider(run_id, meta)
            self.busy.add(run_id)
            meta["last_decision"] = {"at": _now(), "verdict": verdict, "comment": comment, "revision": data["revision"]}
            meta["anomalies"] = current["anomalies"]
            self._save_sidecar(run_id, meta)
            job = self._new_job(run_id)
            def action():
                if resume:
                    session.poursuivre(run_id, sortie=self.runs, suivi=lambda s: self._step(job, s))
                else:
                    session.decider(run_id, verdict, commentaire=comment, sortie=self.runs,
                                    suivi=lambda s: self._step(job, s))
            self._submit(job, action)
            return {"job_id": job["id"], "session_id": run_id}

    def validate_capella(self, run_id: str, data: dict):
        """Import sur action explicite, dans le seul workspace V2. Jamais de variables globales Capella."""
        _fields(data, {"revision", "open"})
        if type(data.get("open", False)) is not bool:
            raise APIError(400, "invalid_open", "Le champ open attend un booléen.")
        with self.lock:
            current = self._detail(run_id, artifacts=False)
            if run_id in self.busy or data.get("revision") != current["revision"]:
                raise APIError(409, "stale_revision", "L'analyse a évolué ou une opération est en cours.")
            if current["status"] not in {"exported", "export_incomplete"}:
                raise APIError(409, "not_exported", "Validez et exportez le modèle avant son ouverture dans Capella.")
            home = self._capella_home()
            if not home:
                raise APIError(409, "capella_missing", "Capella n'est pas installé dans le dossier Outils de V2.")
            _inside(self.workspace, self.base / "Modeles")
            view = session.lire(run_id, self.runs)
            aird = next((p for _, p in self._artifact_sources(run_id, view) if p.suffix == ".aird"), None)
            if aird is None:
                raise APIError(409, "capella_missing_export", "Aucun modèle Capella n'a pu être exporté.")
            meta = self._sidecar(run_id)
            previous = meta.get("capella", {})
            project_name = f"MBSE_V2_{run_id}"
            project = _inside(self.workspace / project_name, self.workspace)
            already_validated = previous.get("status") == "validated" and project.is_dir()
            if ic.workspace_verrouille(self.workspace) and not already_validated:
                raise APIError(409, "capella_busy", "Fermez Capella puis réessayez : le workspace V2 est utilisé.")
            if project.exists() and not already_validated:
                raise APIError(409, "capella_existing", "Le projet est déjà présent dans le workspace V2. "
                               "Consultez son rapport de validation avant de réessayer.")
            self.busy.add(run_id)
            job = self._new_job(run_id)

            def action():
                result = previous
                if not already_validated:
                    self._step(job, "Capella : import et validation du modèle dans le workspace V2")
                    report = ic.importer(aird, project_name, home, self.workspace,
                                         journaux=self.runs / run_id)
                    report_path = report.rapport_validation
                    if report_path:
                        _inside(Path(report_path), project)
                    result = {"status": "validated" if report.ok else "failed", "errors": report.erreurs,
                              "warnings": report.avertissements, "project": project_name if report.projet else None,
                              "notes": report.notes, "report_path": report_path,
                              "complete": not report.regles_ignorees, "disabled_rules": report.regles_ignorees,
                              "report": f"/api/sessions/{run_id}/artifacts/capella-report" if report_path else None}
                    with self.lock:
                        saved = self._sidecar(run_id)
                        saved["capella"] = result
                        self._save_sidecar(run_id, saved)
                    if not report.ok:
                        self._step(job, "Capella : validation à vérifier")
                    elif report.regles_ignorees:
                        self._step(job, "Capella : validation partielle, certaines règles n'ont pas été évaluées")
                    else:
                        self._step(job, "Capella : validation réussie")
                if data.get("open") and result.get("status") == "validated":
                    if not ic.workspace_verrouille(self.workspace):
                        ic.ouvrir_capella(home, self.workspace)
                    self._step(job, "Capella : projet disponible dans la fenêtre de l'application")

            self._submit(job, action)
            return {"job_id": job["id"], "session_id": run_id}

    def _artifact_sources(self, run_id, view):
        root = self.runs / run_id
        for name in view.get("fichiers", []):
            path = _inside(Path(name), root)
            if path.is_file() and path.suffix.lower() in {".md", ".docx", ".json", ".aird", ".svg", ".png"}:
                artifact_id = hashlib.sha256(str(path.relative_to(root)).encode()).hexdigest()[:20]
                yield artifact_id, path

    def _archive(self, run_id, path):
        root = self.runs / run_id
        target = self.runs / "archives" / run_id / "modele-capella.zip"
        files = [p for p in path.parent.rglob("*") if p.is_file()]
        for file in files:
            _inside(file, root)
        if not target.exists() or target.stat().st_mtime < max(p.stat().st_mtime for p in files):
            target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            temp = target.with_suffix(".tmp")
            with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as archive:
                for file in files:
                    archive.write(file, str(Path(path.parent.name) / file.relative_to(path.parent)))
            temp.replace(target)
        return target

    def _artifacts(self, run_id, view):
        result = []
        for artifact_id, source in self._artifact_sources(run_id, view):
            kinds = {".aird": "capella", ".docx": "word", ".md": "markdown", ".json": "json"}
            kind = kinds.get(source.suffix, "diagram")
            path = self._archive(run_id, source) if kind == "capella" else source
            result.append({"id": artifact_id, "name": path.name, "kind": kind,
                           "url": f"/api/sessions/{run_id}/artifacts/{artifact_id}", "size": path.stat().st_size})
        report = self._capella_report(run_id)
        if report:
            result.append({"id": "capella-report", "name": report.name, "kind": "capella_report",
                           "url": f"/api/sessions/{run_id}/artifacts/capella-report", "size": report.stat().st_size})
        return result

    def _capella_report(self, run_id):
        report = self._sidecar(run_id).get("capella", {}).get("report_path")
        if report:
            path = _inside(Path(report), self.workspace / f"MBSE_V2_{run_id}")
            if path.is_file():
                return path
        return None

    def artifact(self, run_id, artifact_id):
        with self.lock:
            current = self._detail(run_id, artifacts=False)
            if current["status"] not in {"exported", "export_incomplete"}:
                raise APIError(409, "not_exported", "Validez la proposition avant de télécharger les livrables.")
            if artifact_id == "capella-report" and (report := self._capella_report(run_id)):
                return report
            view = session.lire(run_id, self.runs)
            for identifier, path in self._artifact_sources(run_id, view):
                if identifier == _identifier(artifact_id):
                    return self._archive(run_id, path) if path.suffix == ".aird" else path
            raise APIError(404, "artifact_not_found", "Livrable introuvable.")
