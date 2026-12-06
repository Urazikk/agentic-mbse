"""Recette de l'adaptateur HTTP, avec moteur réel et réponses préenregistrées uniquement."""
import io
import json
import os
import shutil
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import pytest

from interface import session
from benchmark.fournisseurs import FOURNISSEURS
from sf5 import diagrammes_capella
from sf5 import import_capella as ic
from studio.server import StudioHTTPServer
from studio import providers
from studio.service import APIError, DISABLED_ENV, SECRETS_ENV, StudioService


@pytest.fixture
def service(tmp_path, monkeypatch):
    initial_providers = dict(FOURNISSEURS)
    monkeypatch.setattr(providers, "ollama_availability", lambda config:
                        {"available": False, "availability_message": "Sonde désactivée pour la recette hors réseau."})
    # Restaure l'environnement initial, y compris les suppressions faites par le service.
    for name in SECRETS_ENV | DISABLED_ENV:
        monkeypatch.setenv(name, os.getenv(name, ""))
    monkeypatch.setenv("MISTRAL_API_KEY", "inherited_key_must_not_be_used")
    monkeypatch.setenv("CAPELLA_HOME", str(tmp_path / "outside-installation"))
    monkeypatch.setenv("CAPELLA_WORKSPACE", str(tmp_path / "outside-workspace"))
    instance = StudioService(tmp_path / "V2")
    yield instance
    instance.close()
    saver = session._POINTS.pop(str(instance.runs.resolve()), None)
    if saver:
        saver.conn.close()
    for identifier in instance._known_ids():
        session._LLMS.pop(identifier, None)
    FOURNISSEURS.clear()
    FOURNISSEURS.update(initial_providers)


def done(service, response, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = service.job(response["job_id"])
        if job["state"] in {"done", "failed"}:
            assert job["state"] == "done", job
            return job["session_id"]
        time.sleep(0.02)
    pytest.fail("Le moteur local n'a pas terminé dans le délai de recette.")


def demo(service):
    return done(service, service.create_session({"provider": "faux", "case_id": "drone_s2_provisoire"}))


def test_workflow_human_gate_exports_restart_and_stale_approval(service):
    identifier = demo(service)
    first = service.detail(identifier)
    assert first["status"] == "awaiting_review"
    assert first["demo"] is True
    assert len(first["model"]["exigences"]) == 5
    assert first["artifacts"] == []
    assert not (service.runs / identifier / "etat_approuve.json").exists()
    assert not list((service.runs / identifier).rglob("*.capella"))
    with pytest.raises(APIError, match="Validez"):
        service.artifact(identifier, "anything")
    with pytest.raises(APIError) as stale:
        service.decide(identifier, {"verdict": "accord", "revision": "outdated"})
    assert stale.value.status == 409
    with pytest.raises(APIError) as missing_comment:
        service.decide(identifier, {"verdict": "refus", "revision": first["revision"]})
    assert missing_comment.value.status == 400
    assert service.detail(identifier)["revision"] == first["revision"]
    approval = {"verdict": "accord", "revision": first["revision"]}
    job = service.decide(identifier, approval)
    with pytest.raises(APIError) as double:
        service.decide(identifier, approval)
    assert double.value.status == 409
    done(service, job)
    final = service.detail(identifier)
    assert final["status"] == "exported", final["view"]["journal"]
    assert final["revision"] != first["revision"]
    assert {"word", "markdown", "capella", "json"} <= {item["kind"] for item in final["artifacts"]}
    for item in final["artifacts"]:
        path = service.artifact(identifier, item["id"])
        assert path.stat().st_size == item["size"]
        assert path.resolve().is_relative_to(service.data)
        if item["kind"] == "capella":
            with zipfile.ZipFile(path) as archive:
                assert {".aird", ".capella", ".afm"} <= {Path(n).suffix for n in archive.namelist()}
                aird = next(n for n in archive.namelist() if n.endswith(".aird"))
                # diagrammes natifs activés (04/12) : le [SAB] et le [SDFB] de l'outil sont dans la copie
                assert all(nom.encode() in archive.read(aird) for nom in diagrammes_capella.NOMS)
        if item["kind"] == "word":
            with zipfile.ZipFile(path) as archive:
                assert "word/document.xml" in archive.namelist()
                assert any(n.startswith("word/media/") and n.endswith(".png") for n in archive.namelist())
    # vues en image toujours produites, même sans diagramme natif : PNG proposés au téléchargement, SVG à côté
    assert any(item["kind"] == "diagram" and item["name"].endswith(".png") for item in final["artifacts"])
    vues = list((service.runs / identifier).rglob("diagrammes/*"))
    assert {".svg", ".png"} <= {p.suffix for p in vues}
    # aperçu des livrables (04/12) : toutes les vues (architecture et une par chaîne), PNG et SVG, chacune une fois,
    # téléchargeables par leur identifiant
    diagrammes = sorted(item["name"] for item in final["artifacts"] if item["kind"] == "diagram")
    assert diagrammes == sorted(p.name for p in vues) and len(set(diagrammes)) == len(diagrammes)
    for item in final["artifacts"]:
        if item["kind"] == "diagram":
            assert service.artifact(identifier, item["id"]).name == item["name"]
    # L'historique se reconstruit sans job en mémoire ni appel LLM.
    service.jobs.clear()
    assert service.list_sessions()["sessions"][0]["id"] == identifier
    assert service.detail(identifier)["status"] == "exported"


def test_rejection_reopens_review_without_export(service):
    identifier = demo(service)
    first = service.detail(identifier)
    done(service, service.decide(identifier, {"verdict": "refus", "comment": "Préciser la portée de la vidéo.",
                                             "revision": first["revision"]}))
    updated = service.detail(identifier)
    assert updated["revision"] != first["revision"]
    assert updated["view"]["refus"] == 1
    assert updated["status"] in {"awaiting_review", "rejected", "failed"}
    assert updated["artifacts"] == []
    assert not (service.runs / identifier / "etat_approuve.json").exists()


def test_fake_does_not_ignore_custom_input_and_no_client_paths(service):
    for data in ({"provider": "faux", "text": "Mon hélicoptère"},
                 {"provider": "faux", "case_id": "drone_s2_provisoire", "text": "Autre besoin"},
                 {"case_id": "../../secret"},
                 {"case_id": "drone_s2_provisoire", "en_place": True},
                 {"case_id": "drone_s2_provisoire", "modele": "/tmp/original.aird"}):
        with pytest.raises(APIError):
            service.create_session(data)
    assert service.jobs == {}
    with pytest.raises(APIError):
        service.detail("../../outside")
    with pytest.raises(APIError):
        service.upload([("../outside.txt", b"abc")])
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("../escaped.txt", "injection")
    with pytest.raises(APIError):
        service.upload([("unsafe.zip", archive.getvalue())])
    assert not (service.imports / "escaped.txt").exists()


def test_upload_classification_and_copy_capella(service):
    document = service.upload([("besoin.txt", "REQ-1 Le système doit mesurer la température.\n"
                                "REQ-2 Le système doit transmettre les mesures.".encode())])
    assert document["scenario"] == "S2"
    assert document["requirements_count"] == 2
    source = Path(session.MODELES["modèle Capella vide"])
    before = {p.name: p.read_bytes() for p in source.parent.iterdir() if p.is_file()}
    result = service.upload([(source.with_suffix(ext).name, source.with_suffix(ext).read_bytes())
                             for ext in (".aird", ".capella", ".afm")], "Compléter le système.")
    assert result["scenario"] == "S3"
    copied = json.loads((service.imports / result["upload_id"] / "upload.json").read_text())["case"]["modele_entree"]
    assert Path(copied).is_relative_to(service.imports)
    assert before == {p.name: p.read_bytes() for p in source.parent.iterdir() if p.is_file()}


def test_configuration_is_local_masked_and_env_isolated(service, monkeypatch):
    inherited = (SECRETS_ENV | DISABLED_ENV) - {"CAPELLA_DIAGRAMMES", "CAPELLA_OUVRIR"}
    assert not any(os.getenv(key) for key in inherited)
    assert os.getenv("CAPELLA_DIAGRAMMES") == "1"   # diagrammes natifs [SAB] et [SDFB] dans la copie (04/12)
    assert os.getenv("CAPELLA_OUVRIR") == "0"
    original = Path(session.RACINE) / ".env"
    before = original.read_bytes() if original.exists() else None
    fake_key = "test_key_local_1234567890"
    result = service.configure({"provider": "codestral", "api_key": fake_key, "model": "codestral-latest"})
    assert fake_key not in json.dumps(result)
    assert result["default_provider"] == "codestral"
    assert next(p for p in result["providers"] if p["id"] == "codestral")["configured"]
    if os.name != "nt":  # Windows protège ce dossier par les ACL du profil utilisateur.
        assert service.config_file.stat().st_mode & 0o777 == 0o600
    assert service.config_file.parent == service.data
    assert (original.read_bytes() if original.exists() else None) == before
    assert service._redact("Erreur " + fake_key + " suffixe 34567890") == "Erreur *** suffixe ***"
    # La configuration n'effectue aucun appel de vérification facturé.
    assert service.jobs == {}


def test_default_provider_is_explicit_and_local_setting_is_used(service, monkeypatch):
    from benchmark.fournisseurs import resoudre
    assert service.config()["default_provider"] == "faux"
    with pytest.raises(APIError) as demo_rejects_custom:
        service.create_session({"text": "Le système doit surveiller la température."})
    assert demo_rejects_custom.value.code == "demo_only"
    result = service.configure({"provider": "ollama-qwen"})
    assert result["default_provider"] == "ollama-qwen"
    assert "STUDIO_PROVIDER=ollama-qwen" in service.config_file.read_text()
    calls = []
    monkeypatch.setattr(session, "lancer", lambda case, llm, **kwargs: calls.append((case, llm, kwargs)))
    done(service, service.create_session({"text": "Le système doit surveiller la température."}))
    assert resoudre(calls[0][1])["modele"] == "qwen2.5:7b"
    assert resoudre(calls[0][1])["type"] == "ollama"
    assert "température" in calls[0][0]["besoin"]
    assert calls[0][2]["en_place"] is False
    assert calls[0][2]["sortie"] == service.runs


def test_one_worker_and_configuration_locked_during_run(service, monkeypatch):
    started, release = threading.Event(), threading.Event()
    active, peak = 0, 0
    def blocked(*args, **kwargs):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        started.set()
        assert release.wait(5)
        active -= 1
    monkeypatch.setattr(session, "lancer", blocked)
    a = service.create_session({"provider": "faux", "case_id": "drone_s2_provisoire"})
    assert started.wait(3)
    b = service.create_session({"provider": "faux", "case_id": "drone_s2_provisoire"})
    assert service.job(b["job_id"])["state"] == "queued"
    try:
        with pytest.raises(APIError) as busy:
            service.configure({"provider": "faux"})
        assert busy.value.status == 409
    finally:
        release.set()
    done(service, a); done(service, b)
    assert peak == 1


@pytest.fixture
def http(service, tmp_path):
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<h1>Studio</h1>")
    server = StudioHTTPServer(("127.0.0.1", 0), service, web=web)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown(); server.server_close(); thread.join()


def request(base, path, data=None, headers=None, raw=None):
    headers = dict(headers or {})
    if data is not None:
        raw = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(base + path, data=raw, headers=headers)
    try:
        response = urllib.request.urlopen(req, timeout=30)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        body = response.read()
        result = json.loads(body) if response.headers.get("Content-Type", "").startswith("application/json") else body
        return response.status, result


def test_http_contract_csrf_same_origin_paths_and_download(http, service):
    from studio import VERSION
    health = request(http, "/api/health")[1]
    assert health["app"] == "pfe-mbse-studio"
    assert health["version"] == VERSION and health["ready"] is True
    assert health["data_root"] == str(service.base.resolve())
    config = request(http, "/api/config")[1]
    token = {"X-MBSE-Token": config["csrf_token"]}
    assert request(http, "/api/sessions")[1] == {"sessions": []}
    case = {"case_id": "drone_s2_provisoire", "provider": "faux"}
    assert request(http, "/api/sessions", case)[0] == 403
    assert request(http, "/api/sessions", case, token | {"Origin": "https://outside.example"})[0] == 403
    assert request(http, "/api/config", headers={"Host": "outside.example"})[0] == 403
    assert request(http, "/%2e%2e/config.env")[0] == 400
    assert request(http, "/")[0] == 200
    status, response = request(http, "/api/sessions", case, token)
    assert status == 202
    identifier = done(service, response)
    detail = request(http, f"/api/sessions/{identifier}")[1]
    assert {"id", "title", "status", "revision", "provider", "view", "artifacts", "steps"} <= detail.keys()
    assert request(http, f"/api/sessions/{identifier}/artifacts/unknown")[0] == 409
    status, response = request(http, f"/api/sessions/{identifier}/decision",
                               {"verdict": "accord", "revision": detail["revision"]}, token)
    assert status == 202
    done(service, response)
    final = request(http, f"/api/sessions/{identifier}")[1]
    for artifact in final["artifacts"]:
        status, data = request(http, artifact["url"])
        assert status == 200
        if isinstance(data, bytes):
            assert len(data) == artifact["size"]
    assert request(http, f"/api/sessions/{identifier}/artifacts/unknown")[0] == 404


def test_http_static_types_ignore_a_wrong_registry(http, monkeypatch, tmp_path):
    # Poste Windows dont le registre associe .js à text/plain : le navigateur refuserait le script avec nosniff.
    import mimetypes
    for extension, wrong in {".js": "text/plain", ".css": "text/plain", ".html": "application/octet-stream",
                             ".svg": "text/plain"}.items():
        monkeypatch.setitem(mimetypes.types_map, extension, wrong)
        mimetypes.add_type(wrong, extension)
    assert mimetypes.guess_type("app.js")[0] == "text/plain"
    web = tmp_path / "web"
    (web / "assets").mkdir()
    (web / "app.js").write_text("console.log('atelier');")
    (web / "styles.css").write_text("body{}")
    (web / "assets" / "illustration.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    (web / "inconnu.bin").write_bytes(b"\x00")
    expected = {"/": "text/html", "/index.html": "text/html", "/app.js": "text/javascript", "/styles.css": "text/css",
                "/assets/illustration.svg": "image/svg+xml", "/inconnu.bin": "application/octet-stream"}
    for path, content_type in expected.items():
        with urllib.request.urlopen(http + path, timeout=30) as response:
            assert response.status == 200
            assert response.headers.get_content_type() == content_type, path
            assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_http_upload_multipart(http, service):
    token = {"X-MBSE-Token": service.token, "Content-Type": "multipart/form-data; boundary=mbse-test"}
    body = (b'--mbse-test\r\nContent-Disposition: form-data; name="files"; filename="besoin.txt"\r\n'
            b'Content-Type: text/plain\r\n\r\nREQ-1 Le systeme doit mesurer la temperature.\n'
            b'REQ-2 Le systeme doit transmettre les mesures.\r\n--mbse-test--\r\n')
    status, result = request(http, "/api/uploads", headers=token, raw=body)
    assert status == 201
    assert result["scenario"] == "S2"
    assert result["names"] == ["besoin.txt"]


@pytest.mark.parametrize(("valid", "ignored"), [(True, []), (False, []), (True, ["test.rule.disabled"])])
def test_explicit_capella_import_result_and_validated_project_reused(service, monkeypatch, valid, ignored):
    identifier = demo(service)
    first = service.detail(identifier)
    with pytest.raises(APIError) as gate:
        service.validate_capella(identifier, {"revision": first["revision"], "open": True})
    assert gate.value.code == "not_exported"
    done(service, service.decide(identifier, {"verdict": "accord", "revision": first["revision"]}))
    ready = service.detail(identifier)
    monkeypatch.setattr(service, "_capella_home", lambda: service.base / "Outils" / "Capella.app")
    monkeypatch.setattr(ic, "workspace_verrouille", lambda ws: False)
    imported, opened = [], []

    def importer(aird, name, home, workspace, journaux):
        assert aird.is_relative_to(service.runs / identifier)
        assert workspace == service.base / "Modeles" / "Workspace-V2"
        assert journaux == service.runs / identifier
        assert not os.getenv("CAPELLA_HOME") and not os.getenv("CAPELLA_WORKSPACE")
        target = workspace / name
        shutil.copytree(aird.parent, target)
        report = target / "validation-results.html"
        report.write_text("<h1>Résultat Capella</h1>")
        imported.append(name)
        return ic.RapportImport(projet=str(target), erreurs=[] if valid else ["Exigence non allouée"],
                                avertissements=2, rapport_validation=str(report), regles_ignorees=ignored)

    monkeypatch.setattr(ic, "importer", importer)
    monkeypatch.setattr(ic, "ouvrir_capella", lambda home, ws: opened.append(ws))
    done(service, service.validate_capella(identifier, {"revision": ready["revision"], "open": True}))
    result = service.detail(identifier)
    assert result["capella"]["status"] == ("validated" if valid else "failed")
    assert result["capella"]["warnings"] == 2
    assert result["capella"]["complete"] == (not ignored)
    assert result["capella"]["disabled_rules"] == ignored
    if ignored:
        assert any("validation partielle" in step for step in result["steps"])
        assert not any("validation réussie" in step for step in result["steps"])
    assert len(opened) == int(valid)
    assert result["capella"]["report"].endswith("/capella-report")
    assert service.artifact(identifier, "capella-report").is_relative_to(service.workspace)
    assert "report_path" not in result["capella"]
    if valid:
        done(service, service.validate_capella(identifier, {"revision": result["revision"], "open": True}))
        assert len(imported) == 1
        assert len(opened) == 2
    else:
        assert result["capella"]["errors"] == ["Exigence non allouée"]


def test_capella_workspace_lock_and_artifact_path_escape(service, monkeypatch, tmp_path):
    identifier = demo(service)
    first = service.detail(identifier)
    done(service, service.decide(identifier, {"verdict": "accord", "revision": first["revision"]}))
    ready = service.detail(identifier)
    monkeypatch.setattr(service, "_capella_home", lambda: service.base / "Outils" / "Capella.app")
    monkeypatch.setattr(ic, "workspace_verrouille", lambda ws: True)
    with pytest.raises(APIError) as locked:
        service.validate_capella(identifier, {"revision": ready["revision"], "open": False})
    assert locked.value.code == "capella_busy"
    assert "Fermez Capella" in locked.value.message
    assert not service.workspace.exists()
    outside = tmp_path / "private.json"
    outside.write_text("secret")
    original_read = session.lire
    monkeypatch.setattr(session, "lire", lambda *args, **kwargs:
                        original_read(*args, **kwargs) | {"fichiers": [str(outside)]})
    with pytest.raises(APIError) as escaped:
        service.artifact(identifier, "untrusted")
    assert escaped.value.code == "invalid_path"


def test_generation_pas_a_pas_dans_la_v2(service):
    """step_by_step : pause sur l'analyse système (stage « sa »), puis proposition complète (stage « final ») ; seule
    la décision finale crée des fichiers."""
    with pytest.raises(APIError) as refus:
        service.create_session({"provider": "faux", "case_id": "drone_s2_provisoire", "step_by_step": "oui"})
    assert refus.value.code == "invalid_step_by_step"
    identifier = done(service, service.create_session({"provider": "faux", "case_id": "drone_s2_provisoire",
                                                       "step_by_step": True}))
    sa = service.detail(identifier)
    assert sa["status"] == "awaiting_review" and sa["stage"] == "sa" and sa["step_by_step"]
    assert sa["model"]["fonctions"] and not sa["model"]["exigences"] and sa["artifacts"] == []
    done(service, service.decide(identifier, {"verdict": "accord", "revision": sa["revision"]}))
    final = service.detail(identifier)
    assert final["status"] == "awaiting_review" and final["stage"] == "final" and final["model"]["exigences"]
    assert not (service.runs / identifier / "etat_approuve.json").exists()
    done(service, service.decide(identifier, {"verdict": "accord", "revision": final["revision"]}))
    fin = service.detail(identifier)
    assert fin["status"] == "exported" and fin["stage"] is None
    sans = service.detail(demo(service))
    assert sans["stage"] == "final" and not sans["step_by_step"]
