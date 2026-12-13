"""Mode Docker explicite : origine publiée, absence de Capella natif et isolation du mode bureau."""
import hashlib
import os
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from studio.docker_entry import port_public
from studio.server import StudioHTTPServer, arguments
from studio.service import APIError, StudioService
from tests import test_studio_api as api_tests

service = api_tests.service
request = api_tests.request


def test_desktop_remains_loopback_only(service):
    assert service.config()["capabilities"] == {"runtime": "desktop", "capella_native": True}
    with pytest.raises(ValueError):
        StudioHTTPServer(("0.0.0.0", 0), service)
    with pytest.raises(ValueError):
        StudioHTTPServer(("127.0.0.1", 0), service, public_port=18742)
    for args in (["--host", "0.0.0.0"], ["--public-port", "18742"]):
        with pytest.raises(SystemExit):
            arguments(args)


def test_docker_capella_refusal_never_starts_job(service, monkeypatch):
    service.runtime = "docker"
    monkeypatch.setattr(service, "_capella_home", lambda: pytest.fail("No native tools in Docker"))
    config = service.config()
    assert config["capabilities"] == {"runtime": "docker", "capella_native": False}
    assert config["capella"]["installed"] is False and "ZIP" in config["capella"]["message"]
    with pytest.raises(APIError) as error:
        service.validate_capella("deadbeef", {"open": True})
    assert error.value.status == 409 and error.value.code == "capella_unavailable_docker"
    assert service.jobs == {}


def test_docker_public_origin_and_csrf(service):
    service.runtime = "docker"
    server = StudioHTTPServer(("127.0.0.1", 0), service, public_port=18742)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        host = {"Host": "127.0.0.1:18742"}
        assert request(base, "/api/health", headers=host)[0] == 200
        assert request(base, "/api/health", headers={"Host": "localhost:18742"})[0] == 200
        for value in ("evil.example:18742", "127.0.0.1:18741", "localhost:9999"):
            assert request(base, "/api/config", headers={"Host": value})[0] == 403
        token = request(base, "/api/config", headers=host)[1]["csrf_token"]
        assert request(base, "/api/usage-report", {}, host)[0] == 403
        headers = host | {"X-MBSE-Token": token}
        assert request(base, "/api/usage-report", {}, headers | {"Origin": "http://evil.example"})[0] == 403
        assert request(base, "/api/usage-report", {}, headers | {"Sec-Fetch-Site": "cross-site"})[0] == 403
        status, preview = request(base, "/api/usage-report", {}, headers | {"Origin": "http://127.0.0.1:18742"})
        assert status == 200 and preview["report"]["analyses"] == []
        assert request(base, preview["download_url"], headers=host)[1] == preview["report"]
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.mark.parametrize("value", ["0", "65536", "-1", "127.0.0.1:80", "80;echo", "True"])
def test_invalid_public_ports_rejected(value):
    with pytest.raises(SystemExit):
        port_public(value)


def test_explicit_docker_arguments_and_runtime(tmp_path):
    parsed = arguments(["--docker", "--host", "0.0.0.0", "--public-port", "18743"])
    assert parsed.docker and parsed.public_port == 18743 and parsed.host == "0.0.0.0"
    with pytest.raises(ValueError):
        StudioService(tmp_path, runtime="server")
    assert port_public("18743") == 18743


@pytest.mark.skipif(os.name == "nt", reason="Lanceur shell macOS/Linux, cmd.exe vérifié séparément")
def test_distribution_launcher_loads_new_package_even_with_existing_image(tmp_path):
    package = tmp_path / "paquet (2) !"
    package.mkdir()
    source = Path(__file__).resolve().parents[1] / "V2/docker"
    for name in ("demarrer-docker.sh", "compose.dist.yaml"):
        shutil.copyfile(source / name, package / name)
    archive = package / "atelier-mbse-v2-image.tar.gz"
    archive.write_bytes(b"new image archive")
    (package / "SHA256SUMS.txt").write_text(hashlib.sha256(archive.read_bytes()).hexdigest()
                                          + "  " + archive.name + "\n")
    commands = tmp_path / "bin"
    commands.mkdir()
    fake = commands / "docker"
    fake.write_text('''#!/bin/sh
case "$*" in
  "info --format "*) echo linux;;
  "info"|"compose version"|"image inspect "*) exit 0;;
  "load -i "*) echo load >> "$LOAD_LOG";;
  "compose -f compose.dist.yaml up "*) exit 0;;
  "compose -f compose.dist.yaml ps -q atelier") echo test-container;;
  "inspect -f "*) echo healthy;;
  *) echo "unexpected command: $*" >&2; exit 1;;
esac
''')
    fake.chmod(0o755)
    log = tmp_path / "loaded.txt"
    env = os.environ | {"PATH": str(commands) + os.pathsep + os.environ.get("PATH", ""),
                        "LOAD_LOG": str(log), "ATELIER_MBSE_NAVIGATEUR": "0"}
    for _ in range(2):
        result = subprocess.run(["sh", str(package / "demarrer-docker.sh")], env=env,
                                capture_output=True, text=True, check=False)
        assert result.returncode == 0, result.stdout + result.stderr
    assert log.read_text().splitlines() == ["load", "load"]
    archive.write_bytes(b"corrupt image archive")
    refused = subprocess.run(["sh", str(package / "demarrer-docker.sh")], env=env,
                             capture_output=True, text=True, check=False)
    assert refused.returncode != 0 and "corrompue" in refused.stderr
    assert log.read_text().splitlines() == ["load", "load"]


def test_paquet_serveur_scripts_et_empreintes(tmp_path):
    """Paquet web app serveur : compose sans construction en mode serveur, réglages, guide, empreintes."""
    import importlib.util
    chemin = Path(__file__).resolve().parents[1] / "V2/docker/paquet_docker.py"
    spec = importlib.util.spec_from_file_location("paquet_docker", chemin)
    paquet_docker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(paquet_docker)
    assert paquet_docker.main(["--sortie", str(tmp_path), "--sans-image", "--serveur"]) == 0
    dossier = tmp_path / paquet_docker.NOM_SERVEUR
    noms = {p.name for p in dossier.iterdir()}
    assert noms == set(paquet_docker.FICHIERS_SERVEUR) | {"SHA256SUMS.txt"}
    compose = (dossier / "compose.serveur.dist.yaml").read_text()
    assert 'MBSE_MODE_SERVEUR: "1"' in compose and "pull_policy: never" in compose and "build:" not in compose
    assert "read_only: true" in compose and 'cap_drop: ["ALL"]' in compose
    assert os.access(dossier / "demarrer-serveur.sh", os.X_OK)
    assert "Atelier MBSE : web app sur un serveur" in (dossier / "LISEZMOI.md").read_text()
    sommes = (dossier / "SHA256SUMS.txt").read_text()
    assert "mbse.env.exemple" in sommes and "mbse.env\n" not in sommes


def test_demarrage_serveur_cree_les_reglages_et_verifie_l_image(tmp_path):
    paquet = tmp_path / "serveur"
    paquet.mkdir()
    source = Path(__file__).resolve().parents[1] / "docker"
    for nom in ("demarrer-serveur.sh", "compose.serveur.dist.yaml", "mbse.env.exemple"):
        shutil.copyfile(source / nom, paquet / nom)
    archive = paquet / "atelier-mbse-v2-image.tar.gz"
    archive.write_bytes(b"image")
    (paquet / "SHA256SUMS.txt").write_text(hashlib.sha256(b"image").hexdigest() + "  " + archive.name + "\n")
    commandes = tmp_path / "bin"
    commandes.mkdir()
    faux = commandes / "docker"
    faux.write_text('''#!/bin/sh
case "$*" in
  "info --format "*) echo linux;;
  "info"|"compose version") exit 0;;
  "load -i "*) echo load >> "$LOAD_LOG";;
  "compose -f compose.serveur.dist.yaml up -d --no-build") exit 0;;
  "compose -f compose.serveur.dist.yaml ps -q atelier") echo conteneur;;
  "inspect -f "*) echo healthy;;
  *) echo "commande inattendue : $*" >&2; exit 1;;
esac
''')
    faux.chmod(0o755)
    journal = tmp_path / "load.txt"
    env = os.environ | {"PATH": str(commandes) + os.pathsep + os.environ.get("PATH", ""), "LOAD_LOG": str(journal)}
    commande = ["sh", str(paquet / "demarrer-serveur.sh")]
    # Premier lancement : mbse.env créé depuis le modèle, sans identifiants : arrêt avant tout chargement d'image.
    premier = subprocess.run(commande, env=env, capture_output=True, text=True, check=False)
    assert premier.returncode != 0 and "MBSE_AUTH_AMONT" in premier.stderr and not journal.exists()
    assert (paquet / "mbse.env").read_text() == (paquet / "mbse.env.exemple").read_text()
    # Identifiant sans mot de passe, ou l'inverse : arrêt immédiat, avant tout chargement (le conteneur le refuserait
    # et le script attendait 3 minutes avant « Moteur pas prêt »).
    reglages = paquet / "mbse.env"
    modele = reglages.read_text()
    utilisateur = modele.replace("MBSE_UTILISATEUR=\n", "MBSE_UTILISATEUR=ingenieur\n")
    mot_de_passe = modele.replace("MBSE_MOT_DE_PASSE=\n", "MBSE_MOT_DE_PASSE=secret\n")
    for incomplet in (utilisateur, mot_de_passe):
        assert incomplet != modele
        reglages.write_text(incomplet)
        refus = subprocess.run(commande, env=env, capture_output=True, text=True, check=False)
        assert refus.returncode != 0 and "vont ensemble" in refus.stderr and not journal.exists()
    # « MBSE_AUTH_AMONT=10 » n'est pas « 1 » pour le serveur : refusé ici aussi.
    reglages.write_text(modele.replace("MBSE_AUTH_AMONT=0", "MBSE_AUTH_AMONT=10"))
    refus = subprocess.run(commande, env=env, capture_output=True, text=True, check=False)
    assert refus.returncode != 0 and "Aucun identifiant" in refus.stderr and not journal.exists()
    # Accès confié au proxy ou au SSO de l'entreprise : démarrage avec un avertissement.
    reglages.write_text(modele.replace("MBSE_AUTH_AMONT=0", "MBSE_AUTH_AMONT=1"))
    resultat = subprocess.run(commande, env=env, capture_output=True, text=True, check=False)
    assert resultat.returncode == 0, resultat.stdout + resultat.stderr
    assert "Aucun identifiant" in resultat.stdout and journal.read_text() == "load\n"
    # Identifiants complets : démarrage sans avertissement.
    reglages.write_text(utilisateur.replace("MBSE_MOT_DE_PASSE=\n", "MBSE_MOT_DE_PASSE=secret\n"))
    complet = subprocess.run(commande, env=env, capture_output=True, text=True, check=False)
    assert complet.returncode == 0 and "Aucun identifiant" not in complet.stdout, complet.stdout + complet.stderr
    archive.write_bytes(b"autre")
    refus = subprocess.run(commande, env=env, capture_output=True, text=True, check=False)
    assert refus.returncode != 0 and "corrompue" in refus.stderr


def test_tag_image_unique_et_donnees_conservees_a_la_mise_a_jour(tmp_path):
    """Un seul tag d'image dans tout ce qui est livré ; projets Compose et volumes inchangés (données gardées)."""
    import importlib.util
    racine = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("paquet_docker", racine / "V2/docker/paquet_docker.py")
    paquet_docker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(paquet_docker)
    tag = paquet_docker.IMAGE
    assert tag == "atelier-mbse-v2:2.4.0"
    attendus = {
        "compose.yaml": ("atelier-mbse-v2", "atelier-mbse-v2-data"),
        "V2/docker/compose.dist.yaml": ("atelier-mbse-v2", "atelier-mbse-v2-data"),
        "compose.serveur.yaml": ("atelier-mbse-serveur", "atelier-mbse-serveur-data"),
        "docker/compose.serveur.dist.yaml": ("atelier-mbse-serveur", "atelier-mbse-serveur-data"),
    }
    for fichier, (projet, volume) in attendus.items():
        texte = (racine / fichier).read_text(encoding="utf-8")
        assert f"image: {tag}\n" in texte and "docker-preview" not in texte, fichier
        assert f"\nname: {projet}\n" in texte and f"-{volume}}}" in texte, fichier
    for lanceur in ("V2/docker/Demarrer-Atelier-MBSE-Docker.cmd", "V2/docker/demarrer-docker.sh"):
        assert tag in (racine / lanceur).read_text(encoding="utf-8")
    with pytest.raises(SystemExit, match="--image doit rester"):
        paquet_docker.main(["--sortie", str(tmp_path), "--image", "atelier-mbse-v2:autre"])
    assert not (tmp_path / paquet_docker.NOM).exists()
