"""SF7 : limite d'utilisation de l'offre du LLM (orchestration.quota), sans réseau ni vraie clé."""
import datetime
import json
import pathlib
import httpx
import pytest
from langchain_core.messages import HumanMessage
from orchestration import quota
from orchestration.llm import creer_llm
from orchestration.noeuds import appeler

OCT = datetime.datetime(2026, 10, 25, 14, 3)


def _interprete(entetes: dict) -> set[tuple]:
    return {(x["type"], x["periode"], x["unite"], x["valeur"]) for x in quota.lire_entetes(entetes)["limites"]}


def test_lecteur_familles_mistral_bysize():
    lu = _interprete({"x-ratelimitbysize-limit-minute": "500000", "x-ratelimitbysize-remaining-minute": "499000",
                      "x-ratelimitbysize-limit-month": "1000000000", "X-RateLimitBySize-Remaining-Month": "12"})
    assert lu == {("limite", "minute", "tokens", 500000), ("restant", "minute", "tokens", 499000),
                  ("limite", "mois", "tokens", 1000000000), ("restant", "mois", "tokens", 12)}


def test_lecteur_familles_generiques():
    lu = _interprete({"x-ratelimit-limit-requests": "14400", "x-ratelimit-remaining-tokens": "5800",
                      "x-ratelimit-limit-tokens-day": "100000", "ratelimit-remaining": "7",
                      "x-rate-limit-limit": "60", "x-ratelimit-reset-requests": "30"})
    assert lu == {("limite", None, "requetes", 14400), ("restant", None, "tokens", 5800),
                  ("limite", "jour", "tokens", 100000), ("restant", None, None, 7), ("limite", None, None, 60),
                  ("reinit", None, "requetes", 30)}


def test_lecteur_entete_structure_ietf():
    assert _interprete({"RateLimit": "limit=100, remaining=50, reset=30", "RateLimit-Policy": "100;w=60"}) == {
        ("limite", None, None, 100), ("restant", None, None, 50), ("reinit", None, None, 30)}


@pytest.mark.parametrize("valeur", ["", "abc", "-5", "1e400", "nan", "12 tokens"])
def test_lecteur_valeurs_invalides_non_interpretees(valeur):
    lu = quota.lire_entetes({"x-ratelimit-remaining-month": valeur})
    assert lu["limites"] == []


def test_lecteur_ignore_tout_le_reste_et_les_secrets():
    lu = quota.lire_entetes({"authorization": "Bearer cle-secrete", "set-cookie": "s=1", "content-type": "json",
                             "x-ratelimit-authorization": "Bearer cle-secrete",
                             "x-ratelimit-limit-month": "x" * 200, "x-ratelimit-remaining-day": "<script>"})
    assert lu == {"entetes": {}, "limites": []}
    assert quota.lire_entetes(None) == {"entetes": {}, "limites": []}


def test_reinitialisation_reconnue_mais_hors_jauge():
    lu = quota.lire_entetes({"x-ratelimit-reset-tokens": "6m0s"})
    assert lu["entetes"] == {"x-ratelimit-reset-tokens": "6m0s"} and lu["limites"] == []


def test_cumul_mensuel_et_changement_de_mois(tmp_path):
    f = tmp_path / "quota.json"
    quota.ajouter_tokens("mistral", 1000, f, datetime.datetime(2026, 10, 31, 23, 59))
    quota.ajouter_tokens("mistral", 500, f, datetime.datetime(2026, 10, 31, 23, 59))
    quota.ajouter_tokens("groq", 7, f, datetime.datetime(2026, 10, 31, 23, 59))
    b = quota.bilan("mistral", f, datetime.datetime(2026, 10, 31, 23, 59))
    assert (b["tokens_mois"], b["appels_mois"]) == (1500, 2)
    nov = datetime.datetime(2026, 11, 1, 0, 1)
    assert quota.bilan("mistral", f, nov)["tokens_mois"] == 0   # nouveau mois : compteur à zéro
    quota.ajouter_tokens("mistral", 10, f, nov)
    assert quota.bilan("mistral", f, nov)["tokens_mois"] == 10
    assert set(quota.lire(f)["mistral"]["mois"]) == {"2026-10", "2026-11"}   # historique gardé


def test_compteur_sans_limite_par_defaut(tmp_path):
    f = tmp_path / "quota.json"
    quota.ajouter_tokens("mistral", 1234, f, OCT)
    b = quota.bilan("mistral", f, OCT)
    assert b["limite"] is None and b["taux"] is None and b["alerte"] is None
    textes = quota.lignes_lisibles(b)
    assert "1 234 tokens" in textes["compteur"] and textes["jauge"] is None
    assert "LIMITE_TOKENS_MOIS" in textes["source"] and "console Mistral" in textes["source"]


@pytest.mark.parametrize("taux, niveau", [(0.0, None), (0.79, None), (0.80, "attention"), (0.94, "attention"),
                                          (0.95, "critique"), (1.0, "critique"), (None, None)])
def test_seuils_d_alerte(taux, niveau):
    assert quota.niveau(taux) == niveau


@pytest.mark.parametrize("utilises, alerte", [(700, None), (850, "attention"), (960, "critique"),
                                              (2000, "critique")])
def test_limite_configuree(tmp_path, monkeypatch, utilises, alerte):
    f = tmp_path / "quota.json"
    monkeypatch.setenv("LIMITE_TOKENS_MOIS", "1 000")
    quota.ajouter_tokens("mistral", utilises, f, OCT)
    b = quota.bilan("mistral", f, OCT)
    assert b["source"] == "configuree" and b["limite"] == 1000
    assert b["restant"] == max(1000 - utilises, 0) and b["alerte"] == alerte
    textes = quota.lignes_lisibles(b)
    assert "limite configurée" in textes["source"]
    assert (textes["message_alerte"] is None) == (alerte is None)


@pytest.mark.parametrize("valeur", ["", "abc", "0", "-3"])
def test_limite_configuree_invalide_ignoree(monkeypatch, valeur):
    monkeypatch.setenv("LIMITE_TOKENS_MOIS", valeur)
    assert quota.limite_configuree() is None


def test_limite_donnee_par_le_fournisseur_prime(tmp_path, monkeypatch):
    f = tmp_path / "quota.json"
    monkeypatch.setenv("LIMITE_TOKENS_MOIS", "50")
    quota.ajouter_tokens("mistral", 3000, f, OCT)
    quota.enregistrer_entetes("mistral", {"x-ratelimitbysize-limit-month": "100000",
                                          "x-ratelimitbysize-remaining-month": "4000",
                                          "x-ratelimitbysize-limit-minute": "500000",
                                          "x-ratelimitbysize-remaining-minute": "490000"}, f, OCT)
    b = quota.bilan("mistral", f, OCT)
    assert (b["source"], b["limite"], b["restant"], b["periode"]) == ("fournisseur", 100000, 4000, "mois")
    assert b["alerte"] == "critique" and b["taux"] == pytest.approx(0.96)
    textes = quota.lignes_lisibles(b)
    assert textes["source"] == "donnée par Mistral à l'appel du 25/10 14:03"
    assert "restant 4 000" in textes["jauge"]
    assert textes["debits"] == ["Par minute : 500 000 tokens, restant 490 000"]


def test_limite_mensuelle_d_un_autre_mois_perimee(tmp_path):
    f = tmp_path / "quota.json"
    quota.enregistrer_entetes("mistral", {"x-ratelimitbysize-limit-month": "100000",
                                          "x-ratelimitbysize-remaining-month": "10"}, f,
                              datetime.datetime(2026, 9, 30, 12, 0))
    assert quota.bilan("mistral", f, OCT)["limite"] is None


def test_reponse_sans_entete_de_limite_ne_change_rien(tmp_path):
    f = tmp_path / "quota.json"
    assert quota.enregistrer_entetes("mistral", {"content-type": "application/json"}, f, OCT) is None
    assert not f.exists()


def _serveur(entetes: dict):
    def repondre(req):
        corps = json.loads(req.content)
        return httpx.Response(200, headers=entetes, json={
            "id": "x", "object": "chat.completion", "created": 0, "model": corps["model"],
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "{}"}}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 30, "total_tokens": 150}})
    return httpx.Client(transport=httpx.MockTransport(repondre))


def test_appel_reel_simule_capte_les_entetes_et_compte_les_tokens(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "cle-secrete-test")
    client = _serveur({"x-ratelimitbysize-limit-month": "1000000", "x-ratelimitbysize-remaining-month": "999850",
                       "x-request-id": "abc"})
    llm = creer_llm("codestral", http_client=client, rate_limiter=None)
    creer_llm("codestral", http_client=client, rate_limiter=None)   # même client : un seul hook
    assert client.event_hooks["response"].count(quota.capter) == 1
    texte, conso = appeler(llm, [HumanMessage("bonjour")], "SA")
    assert texte == "{}" and (conso["entree"], conso["sortie"]) == (120, 30)
    donnees = quota.lire()
    assert donnees["mistral"]["entetes"] == {"x-ratelimitbysize-limit-month": "1000000",
                                             "x-ratelimitbysize-remaining-month": "999850"}
    assert quota.bilan("mistral")["tokens_mois"] == 150 and quota.bilan("mistral")["restant"] == 999850
    brut = quota.FICHIER.read_text(encoding="utf-8").lower()
    assert "cle-secrete-test" not in brut and "authorization" not in brut and "bearer" not in brut
    assert "x-request-id" in quota.DERNIERES["mistral"]["noms"]   # noms seuls, pour le diagnostic


def test_faux_llm_et_local_non_comptes():
    from orchestration.faux_llm import FauxLLM
    appeler(FauxLLM(reponses={"SA": ["{}"]}), [HumanMessage("Agent SA")], "SA")
    assert not quota.FICHIER.exists()
    assert quota.plateforme("http://localhost:11434/v1") is None
    assert quota.plateforme("https://api.mistral.ai/v1") == "mistral"


def test_capter_ne_leve_jamais(monkeypatch):
    quota.capter(object())   # réponse inattendue
    monkeypatch.setattr(quota, "FICHIER", pathlib.Path("/dev/null/impossible/quota.json"))
    req = httpx.Request("POST", "https://api.mistral.ai/v1/chat/completions")
    quota.capter(httpx.Response(200, headers={"x-ratelimit-remaining-month": "5"}, request=req))


def test_diagnostic_affiche_les_entetes_sans_secret(monkeypatch):
    from sf8 import diagnostic
    monkeypatch.setenv("MISTRAL_API_KEY", "cle-secrete-test")
    assert diagnostic.entetes_de_limite("codestral") is None   # aucun appel encore
    llm = creer_llm("codestral", http_client=_serveur({"x-ratelimitbysize-remaining-minute": "42",
                                                       "x-trace": "t"}), rate_limiter=None)
    llm.invoke("bonjour")
    texte = diagnostic.entetes_de_limite("codestral")
    assert "x-ratelimitbysize-remaining-minute: 42" in texte and "restant, par minute, en tokens" in texte
    assert "x-trace" in texte and "cle-secrete-test" not in texte
    llm = creer_llm("codestral", http_client=_serveur({}), rate_limiter=None)
    llm.invoke("bonjour")
    assert "aucun en-tête de limite" in diagnostic.entetes_de_limite("codestral")


# Interface : encart « Utilisation du LLM » et ligne de consommation sous la bulle
def test_ligne_de_consommation_de_l_analyse():
    from interface import session
    vue = {"llm": "codestral", "consommation": [{"entree": 1000, "sortie": 234, "estime": False},
                                                {"entree": 10, "sortie": 0, "estime": False}]}
    assert session.ligne_consommation(vue) == "Cette analyse : 2 appels au LLM, 1 244 tokens"
    assert session.ligne_consommation({**vue, "llm": "faux"}) is None
    assert session.ligne_consommation({"consommation": vue["consommation"]}) is None   # vue d'avant le 25/10
    assert session.utilisation("faux") is None and session.utilisation("ollama-qwen") is None


def test_run_faux_sans_ligne_de_consommation(tmp_path):
    from interface import session
    run_id = session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path)
    vue = session.lire(run_id, tmp_path)
    assert vue["llm"] == "faux" and vue["consommation"] and session.ligne_consommation(vue) is None
    assert not quota.FICHIER.exists()


def _app(tmp_path, monkeypatch, llm: str):
    from streamlit.testing.v1 import AppTest
    from interface import session
    monkeypatch.chdir(pathlib.Path(__file__).resolve().parent.parent)
    monkeypatch.setattr(session, "SORTIE", tmp_path)
    monkeypatch.setenv("MISTRAL_API_KEY", "cle-secrete-test")
    at = AppTest.from_file("../interface/app.py", default_timeout=60).run()
    at.selectbox(key="llm").set_value(llm).run()
    assert not at.exception
    return at


def _encart(at) -> str:
    return " ".join(e.value for e in [*at.sidebar.markdown, *at.sidebar.caption]
                    if isinstance(getattr(e, "value", None), str))


def test_encart_absent_en_llm_faux(tmp_path, monkeypatch):
    quota.ajouter_tokens("mistral", 5000)
    at = _app(tmp_path, monkeypatch, "faux")
    assert "Utilisation du LLM" not in _encart(at)


def test_encart_sans_limite(tmp_path, monkeypatch):
    quota.ajouter_tokens("mistral", 5000)
    at = _app(tmp_path, monkeypatch, "codestral")
    texte = _encart(at)
    assert "Utilisation du LLM" in texte and "5 000 tokens" in texte and "LIMITE_TOKENS_MOIS" in texte
    assert not at.get("progress") and not at.warning and not at.error


def test_encart_avec_limite_configuree_et_alerte(tmp_path, monkeypatch):
    monkeypatch.setenv("LIMITE_TOKENS_MOIS", "10000")
    quota.ajouter_tokens("mistral", 8500)
    at = _app(tmp_path, monkeypatch, "codestral")
    assert "limite configurée" in _encart(at)
    assert len(at.get("progress")) == 1
    assert any("85 %" in w.value for w in at.warning) and not at.error


def test_encart_avec_limite_donnee_par_mistral_critique(tmp_path, monkeypatch):
    quota.enregistrer_entetes("mistral", {"x-ratelimitbysize-limit-month": "1000",
                                          "x-ratelimitbysize-remaining-month": "20"})
    at = _app(tmp_path, monkeypatch, "codestral")
    assert "donnée par Mistral à l'appel du" in _encart(at)
    assert any("98 %" in e.value for e in at.error)
    assert "cle-secrete-test" not in quota.FICHIER.read_text(encoding="utf-8")
