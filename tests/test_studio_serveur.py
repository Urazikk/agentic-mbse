"""Mode serveur (image Docker) : écoute hors du poste sur demande seulement, hôtes et identifiants contrôlés,
LLM interne imposé par l'environnement, démo hors ligne sur les trois scénarios. Aucun appel réseau."""
import base64
import threading

import pytest

from studio import providers
from studio.server import ModeServeur, StudioHTTPServer
from studio.service import DEMO_CASES, APIError, StudioService
from tests import test_studio_api as api_tests

service, request, done = api_tests.service, api_tests.request, api_tests.done

IMPOSE = {"MBSE_LLM_URL": "https://llm.interne.exemple/v1", "MBSE_LLM_MODELE": "modele-interne",
          "MBSE_LLM_CLE": "cle_interne_de_recette_123", "MBSE_LLM_NOM": "LLM de l'entreprise"}


def serveur(service, mode, hote="127.0.0.1", public_port=None):
    server = StudioHTTPServer((hote, 0), service, mode=mode, public_port=public_port)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


@pytest.fixture
def arreter():
    lances = []
    yield lances.append
    for server, thread in lances:
        server.shutdown(); server.server_close(); thread.join()


def test_ecoute_hors_du_poste_refusee_sans_mode_serveur(service):
    with pytest.raises(ValueError, match="doit rester sur"):
        StudioHTTPServer(("0.0.0.0", 0), service)
    # Le mode serveur n'existe que dans le conteneur (mode Docker de Hugo), jamais pour l'application de bureau.
    with pytest.raises(ValueError, match="mode Docker"):
        StudioHTTPServer(("127.0.0.1", 0), service, mode=ModeServeur({"MBSE_MODE_SERVEUR": "1",
                                                                      "MBSE_AUTH_AMONT": "1"}))
    with pytest.raises(ValueError, match="vont ensemble"):
        ModeServeur({"MBSE_MODE_SERVEUR": "1", "MBSE_UTILISATEUR": "ingenieur"})


def test_mode_serveur_hotes_et_authentification(service, arreter):
    mode = ModeServeur({"MBSE_MODE_SERVEUR": "1", "MBSE_HOTES": "mbse.intranet:8080",
                        "MBSE_UTILISATEUR": "ingenieur", "MBSE_MOT_DE_PASSE": "secret-recette"})
    service.runtime = "docker"
    server, thread = serveur(service, mode, hote="0.0.0.0", public_port=8080)
    arreter((server, thread))
    base = f"http://127.0.0.1:{server.server_port}"
    poste = {"Host": "127.0.0.1:8080"}  # port publié sur l'hôte (healthcheck de l'image)
    bon = poste | {"Authorization": "Basic " + base64.b64encode(b"ingenieur:secret-recette").decode()}
    faux = poste | {"Authorization": "Basic " + base64.b64encode(b"ingenieur:autre").decode()}
    # Santé sans identifiant (contrôle du conteneur), sans chemin des données.
    status, sante = request(base, "/api/health", headers=poste)
    assert status == 200 and "data_root" not in sante
    assert request(base, "/api/config", headers=poste)[0] == 401
    assert request(base, "/api/config", headers=faux)[0] == 401
    assert request(base, "/api/config", headers=bon | {"Authorization": "Bearer x"})[0] == 401
    assert request(base, "/api/config", headers=bon)[0] == 200
    # Nom d'hôte du navigateur listé dans MBSE_HOTES, origine HTTP ou HTTPS (proxy TLS) du même hôte.
    intranet = bon | {"Host": "mbse.intranet:8080"}
    token = {"X-MBSE-Token": request(base, "/api/config", headers=intranet)[1]["csrf_token"]}
    assert request(base, "/api/config", headers=bon | {"Host": "autre.exemple"})[0] == 403
    cas = {"case_id": "drone_s2_provisoire", "provider": "faux"}
    assert request(base, "/api/sessions", cas, intranet | token | {"Origin": "https://autre.exemple"})[0] == 403
    status, reponse = request(base, "/api/sessions", cas, intranet | token | {"Origin": "https://mbse.intranet:8080"})
    assert status == 202
    done(service, reponse)


def test_mode_poste_inchange(service, arreter):
    server, thread = serveur(service, None)
    arreter((server, thread))
    base = f"http://127.0.0.1:{server.server_port}"
    assert "data_root" in request(base, "/api/health")[1]
    assert request(base, "/api/config", headers={"Host": "mbse.intranet:8080"})[0] == 403


@pytest.mark.parametrize("cas", [c["id"] for c in DEMO_CASES])
def test_demo_hors_ligne_trois_scenarios(service, cas):
    attendu = next(c for c in DEMO_CASES if c["id"] == cas)
    identifiant = done(service, service.create_session({"provider": "faux", "case_id": cas}))
    detail = service.detail(identifiant)
    assert detail["status"] == "awaiting_review" and detail["scenario"] == attendu["scenario"]
    done(service, service.decide(identifiant, {"verdict": "accord", "revision": detail["revision"]}))
    detail = service.detail(identifiant)
    assert detail["status"] == "exported"
    noms = {a["name"] for a in detail["artifacts"]}
    assert {"etat_approuve.json", "specification.md", "specification.docx"} <= noms
    assert ("modele-capella.zip" in noms) is attendu.get("copie_capella", True)


@pytest.fixture
def impose(monkeypatch, tmp_path):
    initial = {k: dict(v) for k, v in providers.CATALOGUE.items()}
    for nom, valeur in IMPOSE.items():
        monkeypatch.setenv(nom, valeur)
    yield
    providers.CATALOGUE.clear()
    providers.CATALOGUE.update(initial)


def test_llm_impose_verrouille_les_reglages(impose, service):
    config = service.config()
    assert config["default_provider"] == "custom" and config["settings_locked"] is True
    custom = next(p for p in config["providers"] if p["id"] == "custom")
    assert custom["label"] == "LLM de l'entreprise" and custom["model"] == "modele-interne"
    assert custom["configured"] is True and IMPOSE["MBSE_LLM_CLE"] not in str(config)
    with pytest.raises(APIError) as refus:
        service.configure({"provider": "gemini-lite", "api_key": "x" * 20})
    assert refus.value.code == "settings_locked"
    assert not service.config_file.exists()   # rien d'écrit : la clé reste hors du volume de données


def test_serveur_sans_identifiants_refuse_sauf_acces_amont():
    """Retour d'Oscar (04/12) : sans identifiants, le serveur répondait à tout le réseau. Il refuse de démarrer,
    sauf si l'administrateur déclare un contrôle d'accès en amont (proxy, SSO) ; il l'avertit alors au démarrage."""
    with pytest.raises(ValueError, match="MBSE_AUTH_AMONT"):
        ModeServeur({"MBSE_MODE_SERVEUR": "1", "MBSE_HOTES": "mbse.intranet:8080"})
    amont = ModeServeur({"MBSE_MODE_SERVEUR": "1", "MBSE_AUTH_AMONT": "1"})
    assert amont.identifiants is None and "tout nom d'hôte" in amont.avertissement()
    assert "tout nom" not in ModeServeur({"MBSE_MODE_SERVEUR": "1", "MBSE_AUTH_AMONT": "1",
                                          "MBSE_HOTES": "mbse.intranet:8080"}).avertissement()
    assert ModeServeur({"MBSE_MODE_SERVEUR": "1", "MBSE_UTILISATEUR": "a", "MBSE_MOT_DE_PASSE": "b"}
                       ).avertissement() is None
    assert ModeServeur({}).avertissement() is None   # application de bureau et Docker du poste : inchangés


def test_reglages_verrouilles_figent_les_consignes(impose, service):
    """Serveur partagé : aucun ingénieur ne change les prompts des autres ; la lecture reste permise."""
    assert service.command({"command": "/sa"})["action"] == "context"
    for commande in ("/sa ajoute : Nomme les acteurs au singulier.", "/sa reinitialiser"):
        with pytest.raises(APIError) as refus:
            service.command({"command": commande})
        assert refus.value.code == "settings_locked"
    assert not service._instructions_file().exists()


def test_llm_impose_teste_seulement_le_llm_impose(impose, service, monkeypatch):
    vus = []
    monkeypatch.setattr(providers, "connection", lambda config, cle: vus.append((config["url"], cle)) or
                        {"ok": True, "message": "ok"})
    resultat = service.test_connection({"provider": "gemini-lite", "api_key": "y" * 20})
    assert resultat["ok"] and vus == [(IMPOSE["MBSE_LLM_URL"], IMPOSE["MBSE_LLM_CLE"])]


def test_llm_impose_sans_cle_et_http_refuse(monkeypatch, tmp_path):
    initial = {k: dict(v) for k, v in providers.CATALOGUE.items()}
    try:
        monkeypatch.setenv("MBSE_LLM_URL", "http://llm.interne.exemple/v1")
        monkeypatch.setenv("MBSE_LLM_MODELE", "modele-interne")
        with pytest.raises(ValueError, match="HTTPS"):
            StudioService(tmp_path / "a")
        monkeypatch.setenv("MBSE_LLM_URL", "https://llm.interne.exemple/v1")
        monkeypatch.setenv("MBSE_LLM_MODELE", "modele-interne")
        sans_cle = StudioService(tmp_path / "b")
        try:
            assert sans_cle._provider_config("custom")["cle"] is None
        finally:
            sans_cle.close()
    finally:
        providers.CATALOGUE.clear()
        providers.CATALOGUE.update(initial)


def test_llm_impose_seul_propose_et_sans_cle_pret(monkeypatch, tmp_path):
    initial = {k: dict(v) for k, v in providers.CATALOGUE.items()}
    monkeypatch.setenv("MBSE_LLM_URL", "https://llm.interne.exemple/v1")
    monkeypatch.setenv("MBSE_LLM_MODELE", "modele-interne")
    instance = StudioService(tmp_path / "c")
    try:
        config = instance.config()
        assert [p["id"] for p in config["providers"]] == ["faux", "custom"]
        custom = config["providers"][1]
        assert custom["configured"] is True and custom["requires_key"] is False
        with pytest.raises(APIError) as refus:
            instance.create_session({"provider": "gemini-lite", "text": "Un drone d'inspection."})
        assert refus.value.code == "settings_locked"
    finally:
        instance.close()
        providers.CATALOGUE.clear()
        providers.CATALOGUE.update(initial)
