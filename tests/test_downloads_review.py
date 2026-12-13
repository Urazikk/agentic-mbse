"""Non-régression des téléchargements Word / Markdown (revue du 13/12, retour du tuteur : « impossible de
télécharger doc/markdown »). Moteur réel, réponses préenregistrées, aucun réseau, aucun Capella."""
import io
import urllib.request
import zipfile
from urllib.parse import unquote

import pytest

from studio.service import APIError
from tests.test_studio_api import done, request

pytest_plugins = ["tests.test_studio_api"]   # fixtures `service` et `http`


def _exporte(http, service):
    token = {"X-MBSE-Token": request(http, "/api/config")[1]["csrf_token"]}
    _, reponse = request(http, "/api/sessions", {"case_id": "drone_s2_provisoire", "provider": "faux"}, token)
    identifiant = done(service, reponse)
    revision = request(http, f"/api/sessions/{identifiant}")[1]["revision"]
    _, reponse = request(http, f"/api/sessions/{identifiant}/decision",
                         {"verdict": "accord", "revision": revision}, token)
    done(service, reponse)
    return identifiant


def _brut(base, chemin):
    with urllib.request.urlopen(urllib.request.Request(base + chemin), timeout=30) as reponse:
        return reponse.status, dict(reponse.headers), reponse.read()


def test_word_and_markdown_download_headers_and_content(http, service):
    identifiant = _exporte(http, service)
    livrables = {a["kind"]: a for a in request(http, f"/api/sessions/{identifiant}")[1]["artifacts"]}
    assert {"word", "markdown"} <= livrables.keys()
    for genre, nom, debut in (("word", "specification.docx", b"PK"), ("markdown", "specification.md", b"#")):
        statut, en_tetes, corps = _brut(http, livrables[genre]["url"])
        assert statut == 200 and len(corps) == livrables[genre]["size"] > 0
        assert en_tetes["Content-Disposition"].startswith("attachment;")
        assert unquote(en_tetes["Content-Disposition"].split("''", 1)[1]) == nom
        assert corps.startswith(debut)
        if genre == "word":
            archive = zipfile.ZipFile(io.BytesIO(corps))
            assert archive.testzip() is None and "word/document.xml" in archive.namelist()
    # Le Markdown téléchargé est exactement le fichier de l'analyse.
    assert _brut(http, livrables["markdown"]["url"])[2] == service.artifact(
        identifiant, livrables["markdown"]["id"]).read_bytes()


def test_downloads_stay_available_while_an_operation_runs_on_the_analysis(http, service):
    # Validation Capella (jusqu'à plusieurs minutes) ou autre opération : l'analyse est « busy », mais ses livrables
    # existent déjà. Avant correction : liste vide et 409 « Validez la proposition avant de télécharger ».
    identifiant = _exporte(http, service)
    avant = request(http, f"/api/sessions/{identifiant}")[1]["artifacts"]
    assert avant
    service.busy.add(identifiant)
    try:
        pendant = request(http, f"/api/sessions/{identifiant}")[1]
        assert pendant["status"] == "running"
        assert [a["id"] for a in pendant["artifacts"]] == [a["id"] for a in avant]
        for artefact in avant:
            statut, _, corps = _brut(http, artefact["url"])
            assert statut == 200 and len(corps) == artefact["size"]
    finally:
        service.busy.discard(identifiant)


def test_downloads_still_refused_before_export(http, service):
    token = {"X-MBSE-Token": request(http, "/api/config")[1]["csrf_token"]}
    _, reponse = request(http, "/api/sessions", {"case_id": "drone_s2_provisoire", "provider": "faux"}, token)
    identifiant = done(service, reponse)   # en pause : rien n'est approuvé
    assert request(http, f"/api/sessions/{identifiant}")[1]["artifacts"] == []
    with pytest.raises(APIError) as erreur:
        service.artifact(identifiant, "0" * 20)
    assert erreur.value.status == 409


def _bloquer_documentaire(monkeypatch, erreur=None):
    """Agent documentaire retenu par un Event (aucun sleep) : le graphe est actif, l'export déjà enregistré."""
    import threading
    from orchestration import noeuds
    entre, liberer = threading.Event(), threading.Event()
    original = noeuds.agent_documentaire

    def retenu(*args, **kwargs):
        entre.set()
        assert liberer.wait(30)
        if erreur:
            raise erreur
        return original(*args, **kwargs)

    monkeypatch.setattr(noeuds, "agent_documentaire", retenu)
    return entre, liberer


def _accord(http, service):
    token = {"X-MBSE-Token": request(http, "/api/config")[1]["csrf_token"]}
    _, reponse = request(http, "/api/sessions", {"case_id": "drone_s2_provisoire", "provider": "faux"}, token)
    identifiant = done(service, reponse)
    revision = request(http, f"/api/sessions/{identifiant}")[1]["revision"]
    _, decision = request(http, f"/api/sessions/{identifiant}/decision",
                          {"verdict": "accord", "revision": revision}, token)
    return identifiant, decision


def _id_livrable(nom):
    import hashlib
    return hashlib.sha256(nom.encode()).hexdigest()[:20]


def test_no_download_while_documentary_agent_rewrites_then_allowed_and_during_capella(http, service, monkeypatch):
    entre, liberer = _bloquer_documentaire(monkeypatch)
    try:
        identifiant, decision = _accord(http, service)
        assert entre.wait(30)
        # Export enregistré, specification.md déjà sur le disque, mais l'agent documentaire va la réécrire.
        dossier = service.runs / identifiant
        assert (dossier / "specification.md").is_file()
        assert request(http, f"/api/sessions/{identifiant}")[1]["artifacts"] == []
        for nom in ("specification.md", "specification.docx", "etat_approuve.json"):
            assert request(http, f"/api/sessions/{identifiant}/artifacts/{_id_livrable(nom)}")[0] == 409
    finally:
        liberer.set()
    done(service, decision)
    livrables = request(http, f"/api/sessions/{identifiant}")[1]["artifacts"]
    assert {"word", "markdown"} <= {a["kind"] for a in livrables}
    fichier = {a["kind"]: _brut(http, a["url"]) for a in livrables if a["kind"] in {"word", "markdown"}}
    assert all(statut == 200 for statut, _, _ in fichier.values())
    # Validation Capella simulée : analyse occupée, livrables inchangés et toujours servis, octet pour octet.
    service.busy.add(identifiant)
    try:
        assert [a["id"] for a in request(http, f"/api/sessions/{identifiant}")[1]["artifacts"]] == [
            a["id"] for a in livrables]
        for a in livrables:
            if a["kind"] in fichier:
                assert _brut(http, a["url"])[2] == fichier[a["kind"]][2]
    finally:
        service.busy.discard(identifiant)


def test_no_download_when_graph_stopped_before_documentary_agent_finished(http, service, monkeypatch):
    from orchestration import noeuds
    original = noeuds.agent_documentaire
    entre, liberer = _bloquer_documentaire(monkeypatch, erreur=RuntimeError("arrêt simulé"))
    identifiant, decision = _accord(http, service)
    assert entre.wait(30)
    liberer.set()
    job = None
    import time
    fin = time.monotonic() + 30
    while time.monotonic() < fin and (job := service.job(decision["job_id"]))["state"] not in {"done", "failed"}:
        time.sleep(0.02)
    assert job["state"] == "failed"
    from interface import session
    assert session.etat_run(identifiant, service.runs) == "interrompu"
    assert request(http, f"/api/sessions/{identifiant}")[1]["artifacts"] == []
    assert request(http, f"/api/sessions/{identifiant}/artifacts/{_id_livrable('specification.md')}")[0] == 409
    # La page rechargée doit permettre de reprendre, et non afficher un export terminé sans fichiers.
    detail = request(http, f"/api/sessions/{identifiant}")[1]
    assert detail["status"] == "interrupted"
    monkeypatch.setattr(noeuds, "agent_documentaire", original)
    token = {"X-MBSE-Token": request(http, "/api/config")[1]["csrf_token"]}
    statut, reprise = request(http, f"/api/sessions/{identifiant}/resume", {"revision": detail["revision"]}, token)
    assert statut == 202
    done(service, reprise)
    termine = request(http, f"/api/sessions/{identifiant}")[1]
    assert termine["status"] == "exported"
    assert {"word", "markdown"} <= {a["kind"] for a in termine["artifacts"]}
