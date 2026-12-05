"""Smoke réel de l'image Docker Atelier MBSE V2 (poste local ou CI), sans clé API ni réseau sortant.

Projet compose, port et volume propres au smoke : aucune collision avec une installation en service (port 18742,
volume atelier-mbse-v2-data). Parcours : santé, Host/Origin/CSRF, configuration Docker, démo hors ligne, accord
humain, export, téléchargement des livrables, refus Capella 409, rapport d'usage, conteneur non root en lecture
seule, arrêt sans -v puis redémarrage et historique retrouvé. Volume du smoke effacé à la fin (sauf --garder).

  python V2/docker/smoke_docker.py                       # dépôt : compose.yaml, construit l'image
  python V2/docker/smoke_docker.py --no-build            # image atelier-mbse-v2:docker-preview déjà présente
  python smoke_docker.py --compose compose.dist.yaml     # paquet extrait (image chargée par docker load)
"""
from __future__ import annotations

import argparse
import io
import json
import os
import secrets
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
DEPOT = ICI.parent.parent
PREFIXE_VOLUME = "atelier-mbse-v2-smoke-"


def compose_par_defaut() -> Path:
    """Dépôt : compose.yaml (construction depuis les sources) ; paquet extrait : compose.dist.yaml à côté."""
    if (DEPOT / "Dockerfile").is_file() and (DEPOT / "compose.yaml").is_file():
        return DEPOT / "compose.yaml"
    return ICI / "compose.dist.yaml"


def port_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Smoke:
    def __init__(self, compose: Path, port: int, projet: str, volume: str, journal: list):
        self.compose, self.port, self.projet, self.volume, self.journal = compose, port, projet, volume, journal
        self.base = f"http://127.0.0.1:{port}"
        self.env = {**os.environ, "COMPOSE_DISABLE_ENV_FILE": "1", "ATELIER_MBSE_PORT": str(port),
                    "ATELIER_MBSE_VOLUME": volume}
        self.token = ""

    def log(self, message):
        ligne = f"[{time.strftime('%H:%M:%S')}] {message}"
        print(ligne, flush=True)
        self.journal.append(ligne)

    def docker(self, *args, check=True, timeout=1800):
        commande = ["docker", "compose", "-p", self.projet, "-f", str(self.compose), *args]
        r = subprocess.run(commande, env=self.env, capture_output=True, text=True, timeout=timeout,
                           cwd=self.compose.parent, check=False)
        if check and r.returncode != 0:
            raise AssertionError(f"{' '.join(commande)} : {r.returncode}\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}")
        return r

    def http(self, chemin, data=None, headers=None, methode=None, brut=False):
        headers = dict(headers or {})
        corps = None
        if data is not None:
            corps = json.dumps(data).encode()
            headers.setdefault("Content-Type", "application/json")
            headers.setdefault("X-MBSE-Token", self.token)
        requete = urllib.request.Request(self.base + chemin, data=corps, headers=headers, method=methode)
        try:
            reponse = urllib.request.urlopen(requete, timeout=60)
        except urllib.error.HTTPError as erreur:
            reponse = erreur
        with reponse:
            contenu = reponse.read()
            if brut:
                return reponse.status, contenu, reponse.headers
            return reponse.status, json.loads(contenu or b"null")

    def attendre_sante(self, delai=300):
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            try:
                statut, corps = self.http("/api/health")
                if statut == 200 and corps.get("ready"):
                    return corps
            except (OSError, ValueError):
                pass
            time.sleep(2)
        logs = self.docker("logs", "--tail", "80", check=False).stdout
        raise AssertionError(f"Santé non atteinte en {delai} s.\n{logs}")

    def attendre_healthy(self, delai=300):
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            ident = self.docker("ps", "-q", "atelier").stdout.strip()
            if ident:
                etat = subprocess.run(["docker", "inspect", "-f", "{{.State.Health.Status}}", ident],
                                      capture_output=True, text=True, check=True).stdout.strip()
                if etat == "healthy":
                    return ident
            time.sleep(3)
        raise AssertionError("Healthcheck Docker jamais « healthy ».")

    def job(self, job_id, delai=600):
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            statut, job = self.http(f"/api/jobs/{job_id}")
            assert statut == 200, job
            if job["state"] in {"done", "failed"}:
                assert job["state"] == "done", job
                return job
            time.sleep(0.75)
        raise AssertionError("Job non terminé dans le délai.")

    def config(self):
        statut, config = self.http("/api/config")
        assert statut == 200, config
        self.token = config["csrf_token"]
        return config


def verifier(s: Smoke, construire: bool) -> dict:
    resultat = {}
    s.log(f"compose={s.compose} projet={s.projet} port=127.0.0.1:{s.port} volume={s.volume}")
    debut = time.monotonic()
    s.docker("up", "-d", "--build" if construire else "--no-build")
    sante = s.attendre_sante()
    assert sante["data_root"] == "/data", sante
    ident = s.attendre_healthy()
    resultat["demarrage_s"] = round(time.monotonic() - debut, 1)
    s.log(f"santé OK ({resultat['demarrage_s']} s), healthcheck Docker healthy")

    # Conteneur : non root, racine en lecture seule, données dans le volume, aucune clé ni .env embarqués.
    uid = s.docker("exec", "-T", "atelier", "id", "-u").stdout.strip()
    assert uid != "0", uid
    ro = s.docker("exec", "-T", "atelier", "sh", "-c", "touch /app/essai 2>&1 || echo LECTURE_SEULE", check=False)
    assert "LECTURE_SEULE" in ro.stdout, ro.stdout
    fuites = s.docker("exec", "-T", "atelier", "sh", "-c",
                      "find /app -name '.env*' -o -name '.git' -o -name 'config.env' | head -5", check=False)
    assert not fuites.stdout.strip(), fuites.stdout
    inspect = json.loads(subprocess.check_output(["docker", "inspect", ident], text=True))[0]
    hote = inspect["HostConfig"]
    assert hote["ReadonlyRootfs"] is True and "ALL" in (hote.get("CapDrop") or []), hote
    assert any("no-new-privileges" in o for o in hote.get("SecurityOpt") or []), hote
    liaisons = hote["PortBindings"]["18741/tcp"]
    assert all(b["HostIp"] == "127.0.0.1" for b in liaisons), liaisons
    image = json.loads(subprocess.check_output(["docker", "image", "inspect", inspect["Image"]], text=True))[0]
    assert (image["Os"], image["Architecture"]) == ("linux", "amd64"), image["Architecture"]
    resultat["securite_conteneur"] = {"uid": uid, "read_only": True, "cap_drop": hote["CapDrop"],
                                      "port": liaisons, "architecture": "linux/amd64", "image_id": image["Id"]}
    s.log(f"conteneur : uid {uid}, rootfs lecture seule, cap_drop ALL, no-new-privileges, port {liaisons}")

    # Host, Origin et CSRF.
    assert s.http("/api/health", headers={"Host": "evil.example:18742"})[0] == 403
    assert s.http("/api/health", headers={"Host": f"localhost:{s.port}"})[0] == 200
    assert s.http("/api/health", headers={"Host": "127.0.0.1:18741"})[0] == (200 if s.port == 18741 else 403)
    config = s.config()
    assert s.http("/api/config", headers={"Origin": "http://evil.example"})[0] == 403
    assert s.http("/api/sessions", {"provider": "faux", "case_id": "drone_s2_provisoire"},
                  headers={"X-MBSE-Token": "faux"})[0] == 403
    assert config["capabilities"] == {"runtime": "docker", "capella_native": False}, config.get("capabilities")
    assert config["capella"]["installed"] is False and "Docker" in config["capella"]["message"]
    resultat["capabilities"] = config["capabilities"]
    s.log("Host/Origin/CSRF refusent l'extérieur ; capabilities docker, capella_native false")

    # Besoin libre sans fournisseur : refus explicite, aucune clé embarquée.
    statut, erreur = s.http("/api/sessions", {"provider": "faux", "text": "Le drone doit voler."})
    assert statut == 400, erreur

    # Démo hors ligne, accord humain, export.
    statut, lance = s.http("/api/sessions", {"provider": "faux", "case_id": "drone_s2_provisoire"})
    assert statut == 202, lance
    run_id = s.job(lance["job_id"])["session_id"]
    statut, detail = s.http(f"/api/sessions/{run_id}")
    assert detail["status"] == "awaiting_review", detail["status"]
    statut, refus = s.http(f"/api/sessions/{run_id}/capella", {"revision": detail["revision"], "open": False})
    assert statut == 409 and refus["error"]["code"] == "capella_unavailable_docker", refus
    statut, accord = s.http(f"/api/sessions/{run_id}/decision", {"verdict": "accord", "revision": detail["revision"]})
    assert statut == 202, accord
    s.job(accord["job_id"])
    statut, detail = s.http(f"/api/sessions/{run_id}")
    assert detail["status"] == "exported", detail["status"]
    s.log(f"démo {run_id} : pause humaine, accord, statut exported")

    livrables = {}
    for artefact in detail["artifacts"]:
        statut, contenu, entetes = s.http(artefact["url"], brut=True)
        assert statut == 200 and len(contenu) == artefact["size"], (artefact, statut)
        assert "attachment" in entetes.get("Content-Disposition", "")
        if artefact["kind"] == "capella":
            noms = zipfile.ZipFile(io.BytesIO(contenu)).namelist()
            assert {Path(n).suffix for n in noms} >= {".aird", ".capella", ".afm"}, noms
        if artefact["kind"] == "word":
            assert zipfile.ZipFile(io.BytesIO(contenu)).testzip() is None
        if artefact["name"].endswith(".png"):
            assert contenu.startswith(b"\x89PNG"), artefact["name"]
        if artefact["kind"] == "json":
            json.loads(contenu)
        livrables.setdefault(artefact["kind"], []).append(artefact["name"])
    assert {"capella", "word", "markdown", "json"} <= set(livrables), livrables
    assert any(n.endswith(".png") for n in livrables.get("diagram", [])), livrables
    resultat["livrables"] = livrables
    s.log(f"livrables téléchargés et vérifiés : { {k: len(v) for k, v in livrables.items()} }")

    statut, refus = s.http(f"/api/sessions/{run_id}/capella", {"revision": detail["revision"], "open": True})
    assert statut == 409 and refus["error"]["code"] == "capella_unavailable_docker", refus
    s.log("validation Capella refusée : 409 capella_unavailable_docker")

    statut, rapport = s.http("/api/usage-report", {})
    assert statut == 200 and rapport["report"]["analyses"], rapport
    statut, fichier, _ = s.http(rapport["download_url"], brut=True)
    assert statut == 200 and json.loads(fichier)["analyses"]
    resultat["rapport_usage"] = {"analyses": len(rapport["report"]["analyses"]), "fichier": rapport["filename"]}
    s.log("rapport d'usage préparé et téléchargé")

    # Arrêt sans -v puis redémarrage : historique retrouvé dans le volume.
    s.docker("down")
    volumes = subprocess.run(["docker", "volume", "ls", "-q", "--filter", f"name=^{s.volume}$"],
                             capture_output=True, text=True, check=True).stdout.split()
    assert volumes == [s.volume], volumes
    s.docker("up", "-d", "--no-build")
    s.attendre_sante()
    s.attendre_healthy()
    s.config()
    statut, sessions = s.http("/api/sessions")
    retrouve = {x["id"]: x["status"] for x in sessions["sessions"]}
    assert retrouve.get(run_id) == "exported", retrouve
    statut, detail = s.http(f"/api/sessions/{run_id}")
    assert detail["status"] == "exported" and detail["artifacts"], detail["status"]
    resultat["redemarrage"] = {"session": run_id, "statut": retrouve[run_id]}
    s.log("down (sans -v) puis up : analyse exportée retrouvée dans l'historique")
    return resultat


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--compose", type=Path, default=None)
    parser.add_argument("--port", type=int, default=0, help="port de l'hôte (0 = port libre choisi)")
    parser.add_argument("--no-build", action="store_true", help="utiliser l'image déjà présente")
    parser.add_argument("--garder", action="store_true", help="laisser le conteneur et le volume du smoke")
    parser.add_argument("--resultat", type=Path, default=None, help="fichier JSON du bilan")
    args = parser.parse_args(argv)
    compose = (args.compose or compose_par_defaut()).resolve()
    construire = not args.no_build and compose.name != "compose.dist.yaml"
    suffixe = secrets.token_hex(4)
    journal: list[str] = []
    s = Smoke(compose, args.port or port_libre(), f"atelier-mbse-v2-smoke-{suffixe}", PREFIXE_VOLUME + suffixe,
              journal)
    bilan = {"ok": False, "compose": compose.name, "port": s.port, "projet": s.projet}
    try:
        bilan.update(verifier(s, construire))
        bilan["ok"] = True
        s.log("SMOKE DOCKER OK")
    except Exception as erreur:   # bilan écrit quoi qu'il arrive
        bilan["erreur"] = f"{type(erreur).__name__}: {erreur}"[:4000]
        s.log("SMOKE DOCKER ÉCHEC : " + bilan["erreur"])
        bilan["logs"] = s.docker("logs", "--tail", "60", check=False).stdout[-6000:]
    finally:
        if not args.garder:
            # Seul le volume propre à ce smoke est effacé, jamais celui d'une installation en service.
            assert s.volume.startswith(PREFIXE_VOLUME)
            s.docker("down", "-v", "--remove-orphans", check=False)
        bilan["journal"] = journal
        if args.resultat:
            args.resultat.parent.mkdir(parents=True, exist_ok=True)
            args.resultat.write_text(json.dumps(bilan, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if bilan["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
