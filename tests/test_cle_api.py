"""SF8 : clé API saisie dans l'interface (écriture de .env, appel de test simulé, encart sans clé). Aucun réseau."""
import os
import pathlib
import pytest
from interface import cle_api

CLE = "AbCdEfGh0123456789IjKlMnOpQrStUv"   # fausse clé, forme d'une clé Mistral
RACINE = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def sans_cle(monkeypatch):
    """Clés absentes au départ, et rétablies à la fin du test (enregistrer() les définit dans os.environ)."""
    for nom in ("MISTRAL_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY"):
        monkeypatch.setenv(nom, "")
        monkeypatch.delenv(nom)


def test_env_cree_depuis_exemple(tmp_path):
    exemple = tmp_path / ".env.exemple"
    exemple.write_text("# Copier en .env\n# Mistral : console\nMISTRAL_API_KEY=\nGROQ_API_KEY=\n# GROQ_MODELE=\n",
                       encoding="utf-8")
    env = tmp_path / ".env"
    cle_api.ecrire_env("MISTRAL_API_KEY", CLE, env, exemple)
    assert env.read_text(encoding="utf-8") == (f"# Copier en .env\n# Mistral : console\nMISTRAL_API_KEY={CLE}\n"
                                               "GROQ_API_KEY=\n# GROQ_MODELE=\n")
    assert exemple.read_text(encoding="utf-8").count("MISTRAL_API_KEY=\n") == 1   # modèle jamais modifié
    if os.name != "nt":
        assert env.stat().st_mode & 0o777 == 0o600


def test_env_cree_depuis_le_vrai_exemple(tmp_path):
    env = tmp_path / ".env"
    cle_api.ecrire_env("MISTRAL_API_KEY", CLE, env, RACINE / ".env.exemple")
    lignes = env.read_text(encoding="utf-8").splitlines()
    assert lignes.count(f"MISTRAL_API_KEY={CLE}") == 1 and "GROQ_API_KEY=" in lignes
    assert len(lignes) == len((RACINE / ".env.exemple").read_text(encoding="utf-8").splitlines())


def test_env_existant_preserve(tmp_path):
    env = tmp_path / ".env"
    env.write_text("# mes réglages\r\nGROQ_API_KEY=gsk_garde\r\nexport MISTRAL_API_KEY=ancienne  # commentaire\r\n"
                   "CAPELLA_HOME=C:\\Capella70\\capella\r\n\r\nMISTRAL_API_KEY=doublon\r\n", encoding="utf-8",
                   newline="")
    cle_api.ecrire_env("MISTRAL_API_KEY", CLE, env, tmp_path / "absent")
    texte = env.read_bytes().decode("utf-8")
    assert texte == (f"# mes réglages\r\nGROQ_API_KEY=gsk_garde\r\nMISTRAL_API_KEY={CLE}\r\n"
                     "CAPELLA_HOME=C:\\Capella70\\capella\r\n\r\n")   # fins de ligne Windows gardées, doublon retiré
    from dotenv import dotenv_values
    assert dotenv_values(env) == {"GROQ_API_KEY": "gsk_garde", "MISTRAL_API_KEY": CLE,
                                  "CAPELLA_HOME": "C:\\Capella70\\capella"}


def test_env_ligne_commentee_ou_absente(tmp_path):
    env = tmp_path / ".env"
    env.write_text("# GEMINI_API_KEY=   à remplir\nGROQ_API_KEY=x", encoding="utf-8")   # sans fin de ligne finale
    cle_api.ecrire_env("GEMINI_API_KEY", CLE, env)
    cle_api.ecrire_env("MISTRAL_API_KEY", CLE, env)
    assert env.read_text(encoding="utf-8") == f"GEMINI_API_KEY={CLE}\nGROQ_API_KEY=x\nMISTRAL_API_KEY={CLE}\n"
    with pytest.raises(ValueError):
        cle_api.ecrire_env("MISTRAL_API_KEY", "a\nGROQ_API_KEY=pirate", env)
    assert not list(tmp_path.glob("*.tmp"))


def test_env_cree_sans_exemple(tmp_path):
    env = tmp_path / ".env"
    cle_api.ecrire_env("MISTRAL_API_KEY", CLE, env, tmp_path / "absent")
    assert env.read_text(encoding="utf-8") == f"MISTRAL_API_KEY={CLE}\n"


@pytest.mark.parametrize("valeur", ["", "  ", "ma clé", '"AbCdEfGh0123456789"', "court"])
def test_forme_refusee_sans_appel(tmp_path, valeur):
    appels = []
    ok, message = cle_api.enregistrer(valeur, env=tmp_path / ".env", appel=lambda m: appels.append(m) or (True, ""))
    assert not ok and message and not appels and not (tmp_path / ".env").exists()


def test_enregistrer_apres_appel_reussi(tmp_path):
    vue = {}

    def appel(modele):
        vue["modele"], vue["cle"] = modele, os.environ.get("MISTRAL_API_KEY")
        return True, f"{modele} répond en 0.4 s"
    ok, message = cle_api.enregistrer(f"  {CLE}\n", env=tmp_path / ".env", appel=appel)
    assert ok and vue == {"modele": "codestral", "cle": CLE}   # appel fait avec la clé collée
    assert CLE not in message and "enregistrée" in message
    assert os.environ["MISTRAL_API_KEY"] == CLE and cle_api.configuree()
    assert f"MISTRAL_API_KEY={CLE}" in (tmp_path / ".env").read_text(encoding="utf-8").splitlines()


def test_cle_refusee_non_ecrite_et_masquee(tmp_path, monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "ancienne-cle-du-terminal")
    env = tmp_path / ".env"
    env.write_text("MISTRAL_API_KEY=ancienne\n", encoding="utf-8")

    def appel(modele):
        return False, f"codestral : AuthenticationError : Error code: 401 - clé {CLE} ... {CLE[-8:]} invalide"
    ok, message = cle_api.enregistrer(CLE, env=env, appel=appel)
    assert not ok and "401" in message and CLE not in message and CLE[-8:] not in message
    assert env.read_text(encoding="utf-8") == "MISTRAL_API_KEY=ancienne\n"
    assert os.environ["MISTRAL_API_KEY"] == "ancienne-cle-du-terminal"   # variable rétablie après le test


def test_appel_qui_plante(tmp_path):

    def appel(modele):
        raise ConnectionError(f"proxy refusé pour {CLE}")
    ok, message = cle_api.enregistrer(CLE, env=tmp_path / ".env", appel=appel)
    assert not ok and "injoignable" in message and CLE not in message
    assert "MISTRAL_API_KEY" not in os.environ


def test_appel_reutilise_le_diagnostic(monkeypatch):
    from sf8 import diagnostic
    monkeypatch.setattr(diagnostic, "appel_test", lambda nom: (True, f"{nom} simulé"))
    assert cle_api.tester(CLE) == (True, "codestral simulé")


def test_mistral_sans_facturation_explique():
    """11/2026 : l'offre gratuite « Experiment » de Mistral n'existe plus ; une clé sans facturation activée reçoit
    402 (« billing_no_api_budget_configured »). Le message le dit et propose Gemini ou Groq, sans JSON brut."""
    brut = ("codestral : APIStatusError : Error code: 402 - {'detail': {'type': 'billing_no_api_budget_configured', "
            "'message': 'You need a subscription to access this API'}}")
    ok, message = cle_api.tester(CLE, appel=lambda modele: (False, brut))
    assert not ok and "402" in message and "Experiment" in message and "Gemini ou Groq" in message
    assert "billing_no_api_budget_configured" not in message
    ok, message = cle_api.tester(CLE, "gemini", appel=lambda modele: (False, "429 RESOURCE_EXHAUSTED quota"))
    assert not ok and "journalier" in message


def test_cle_gemini_testee_et_enregistree(tmp_path):
    """Gemini (gratuit) : la clé est testée avec gemini-lite (gemini-3.8-flash muet le 29/11) et écrite sous
    GEMINI_API_KEY ; le LLM proposé par défaut devient gemini-lite tant qu'aucune clé Mistral n'est définie."""
    appels = []
    assert cle_api.llm_par_defaut() == "faux" and not cle_api.configuree()
    ok, message = cle_api.enregistrer(CLE, "gemini", env=tmp_path / ".env",
                                      appel=lambda m: appels.append(m) or (True, f"{m} répond"))
    assert ok and appels == ["gemini-lite"] and "gemini-lite répond" in message
    assert (tmp_path / ".env").read_text(encoding="utf-8").count(f"GEMINI_API_KEY={CLE}") == 1
    assert cle_api.configuree() and not cle_api.configuree("MISTRAL_API_KEY")
    assert cle_api.llm_par_defaut() == "gemini-lite"
    os.environ["MISTRAL_API_KEY"] = CLE   # Gemini prioritaire depuis le 29/11 (Mistral payant)
    assert cle_api.llm_par_defaut() == "gemini-lite"
    del os.environ["GEMINI_API_KEY"]
    assert cle_api.llm_par_defaut() == "codestral"


def _app_sans_cle(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    from interface import session
    monkeypatch.chdir(RACINE)
    monkeypatch.setattr(session, "SORTIE", tmp_path)
    monkeypatch.setattr(cle_api, "ENV", tmp_path / ".env")
    monkeypatch.setattr(cle_api, "EXEMPLE", RACINE / ".env.exemple")
    at = AppTest.from_file("../interface/app.py", default_timeout=60).run()
    assert not at.exception
    return at


def test_encart_sans_cle_puis_enregistrement(tmp_path, monkeypatch):
    at = _app_sans_cle(tmp_path, monkeypatch)
    assert any("Configurer l'accès au LLM" in m.value for m in at.markdown)
    from streamlit.proto.TextInput_pb2 import TextInput
    assert at.text_input(key="cle_api").proto.type == TextInput.PASSWORD   # jamais affichée en clair
    assert at.selectbox(key="llm").value == "faux"   # sans clé : faux LLM par défaut
    assert at.radio(key="acces").value == "gemini"   # 29/11 : Gemini proposé en premier (gratuit, recommandé)
    monkeypatch.setattr(cle_api, "_appel", lambda modele: (True, f"{modele} répond en 0.3 s"))
    at.text_input(key="cle_api").input(CLE).run()
    at.button(key="tester_cle").click().run()
    assert not at.exception
    assert (tmp_path / ".env").read_text(encoding="utf-8").count(f"GEMINI_API_KEY={CLE}") == 1
    assert not any("Configurer l'accès au LLM" in m.value for m in at.markdown)   # encart refermé
    assert any("enregistrée" in s.value for s in at.success)
    assert at.selectbox(key="llm").value == "gemini-lite"
    textes = [e.value for e in [*at.markdown, *at.success, *at.caption, *at.error] if isinstance(e.value, str)]
    assert not any(CLE in t for t in textes)   # la clé n'est jamais affichée
    at.button(key="changer_cle").click().run()   # « Changer de clé » depuis la barre latérale
    assert any("Configurer l'accès au LLM" in m.value for m in at.markdown)
    assert at.text_input(key="cle_api").value == ""
    at.button(key="sans_cle").click().run()   # « Annuler »
    assert not any("Configurer l'accès au LLM" in m.value for m in at.markdown)


def test_encart_fournisseur_gratuit(tmp_path, monkeypatch):
    """L'encart dit que l'offre gratuite de Mistral n'existe plus et accepte une clé d'un autre fournisseur."""
    at = _app_sans_cle(tmp_path, monkeypatch)
    assert any("Experiment" in m.value and "payant à l'usage" in m.value for m in at.markdown)
    at.radio(key="acces").set_value("groq").run()
    assert at.text_input(key="cle_api").label == "Clé API Groq"
    monkeypatch.setattr(cle_api, "_appel", lambda modele: (True, f"{modele} répond en 0.4 s"))
    at.text_input(key="cle_api").input(CLE).run()
    at.button(key="tester_cle").click().run()
    assert not at.exception
    assert (tmp_path / ".env").read_text(encoding="utf-8").count(f"GROQ_API_KEY={CLE}") == 1
    assert at.selectbox(key="llm").value == "groq-gptoss"
    assert not any("Configurer l'accès au LLM" in m.value for m in at.markdown)


def test_encart_cle_refusee_et_mode_faux(tmp_path, monkeypatch):
    at = _app_sans_cle(tmp_path, monkeypatch)
    monkeypatch.setattr(cle_api, "_appel", lambda modele: (False, "codestral : AuthenticationError : 401"))
    at.text_input(key="cle_api").input(CLE).run()
    at.button(key="tester_cle").click().run()
    assert any("Clé non enregistrée" in e.value and CLE not in e.value for e in at.error)
    assert not (tmp_path / ".env").exists()
    at.button(key="sans_cle").click().run()   # continuer sans clé : le faux LLM reste utilisable
    assert not any("Configurer l'accès au LLM" in m.value for m in at.markdown)
    at.chat_input[0].set_value("Drone de surveillance.\n- Le système doit suivre une trajectoire.").run()
    assert not at.exception and at.metric[0].label == "Capacités"
