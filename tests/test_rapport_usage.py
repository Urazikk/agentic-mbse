"""Rapport d'usage (livraison au tuteur) : mesures seulement, aucun contenu du système étudié."""
import json
import pathlib

from interface import session
from sf8 import rapport_usage

BESOIN = "Drone secret de test pour vérifier que rien ne fuit"
EXIGENCE = "Le système doit transmettre la position chiffrée."


def _deux_analyses(tmp_path):
    cas = {"scenario": "S2", "besoin": BESOIN, "exigences_fournies": [EXIGENCE]}
    accordee = session.lancer(cas, "faux", sortie=tmp_path)
    session.decider(accordee, "accord", sortie=tmp_path)
    refusee = session.lancer(cas, "faux", sortie=tmp_path)
    session.decider(refusee, "refus", "Ajouter une fonction de retour au point de départ.", sortie=tmp_path)
    session.decider(refusee, "accord", sortie=tmp_path)
    return accordee, refusee


def test_mesures_sans_contenu(tmp_path):
    accordee, refusee = _deux_analyses(tmp_path)
    r = rapport_usage.rapport(tmp_path)
    texte = json.dumps(r, ensure_ascii=False)
    assert BESOIN not in texte and EXIGENCE not in texte and "retour au point de départ" not in texte
    par_id = {a["id"]: a for a in r["analyses"]}
    assert set(par_id) == {accordee, refusee}
    a, b = par_id[accordee], par_id[refusee]
    assert a["statut"] == "exporte" and a["decisions"] == ["accord"] and a["refus"] == 0
    assert b["decisions"] == ["refus", "accord"] and b["refus"] == 1
    assert a["duree_agents_s"] >= 0 and a["duree_relecture_s"] >= 0
    assert a["taille"]["exigences_fournies"] == 1 and a["taille"]["fonctions"] > 0
    assert a["anomalies_par_controle"] and a["validation_capella"] == "non lancée"
    # le LLM « faux » ne compte pas dans la synthèse
    assert r["synthese"]["analyses"] == 2 and r["synthese"]["analyses_llm_reel"] == 0


def test_commentaires_sur_demande(tmp_path):
    _, refusee = _deux_analyses(tmp_path)
    r = rapport_usage.rapport(tmp_path, commentaires=True)
    b = next(a for a in r["analyses"] if a["id"] == refusee)
    assert b["commentaires_refus"] == ["Ajouter une fonction de retour au point de départ."]


def test_synthese_llm_reel():
    analyse = {"llm": "codestral", "scenario": "S2", "statut": "exporte", "duree_agents_s": 100.0,
               "duree_relecture_s": 300.0, "corrections_auto": 1, "refus": 0, "appels_llm": 4, "tokens": 9000,
               "validation_capella": "0 erreur", "anomalies_restantes": {"FONCTION_ECHANGE": 1}}
    s = rapport_usage.synthese([analyse, analyse | {"duree_agents_s": 140.0, "refus": 1}, analyse | {"llm": "faux"}])
    assert s["analyses_llm_reel"] == 2 and s["exportees"] == 2
    assert s["mediane_duree_agents_s"] == 120.0 and s["mediane_duree_relecture_s"] == 300.0
    assert s["analyses_avec_refus"] == 1 and s["anomalies_restantes_frequentes"] == {"FONCTION_ECHANGE": 2}


def test_ecrire(tmp_path):
    _deux_analyses(tmp_path)
    chemin_json, chemin_md = rapport_usage.ecrire(tmp_path)
    assert json.loads(chemin_json.read_text(encoding="utf-8"))["version"] == rapport_usage.VERSION
    assert "| S2 | faux | exporte |" in chemin_md.read_text(encoding="utf-8")


def test_dossier_vide(tmp_path):
    r = rapport_usage.rapport(tmp_path)
    assert r["analyses"] == [] and r["synthese"]["mediane_duree_agents_s"] is None
    assert "Analyses : 0" in rapport_usage.en_markdown(r)


def test_encart_interface(tmp_path, monkeypatch):
    """Barre latérale : le rapport se prépare à la demande puis se télécharge, sans contenu des analyses."""
    from streamlit.testing.v1 import AppTest
    _deux_analyses(tmp_path)
    monkeypatch.chdir(pathlib.Path(__file__).parent)
    monkeypatch.setattr(session, "SORTIE", tmp_path)
    at = AppTest.from_file("../interface/app.py", default_timeout=60).run()
    at.sidebar.button(key="rapport_preparer").click().run()
    assert not at.exception
    envoye = at.session_state["rapport_usage"]
    assert '"analyses_llm_reel": 0' in envoye and BESOIN not in envoye
    assert at.session_state["rapport_usage_resume"].startswith("# Rapport d'usage Agentic MBSE")
    # recette du 24/11 (téléchargement non confirmé) : clic sans réexécution de la page, nom daté, JSON lisible
    bouton = at.sidebar.get("download_button")[0].proto
    assert bouton.label == "Télécharger le rapport (JSON)" and bouton.ignore_rerun
    assert json.loads(envoye)["synthese"]["analyses"] == 2
    assert any("Préparé le" in c.value for c in at.sidebar.caption)


def test_analyse_en_pause_dite_en_pause(tmp_path):
    """Le graphe dit « en_cours » tant qu'une analyse n'est pas finie : le rapport disait « en_cours » pour une
    analyse qui attend la décision de l'ingénieur."""
    cas = {"scenario": "S2", "besoin": BESOIN, "exigences_fournies": [EXIGENCE]}
    en_pause = session.lancer(cas, "faux", sortie=tmp_path)
    assert rapport_usage.rapport(tmp_path)["analyses"][0]["statut"] == "en_pause"
    session.decider(en_pause, "accord", sortie=tmp_path)
    assert rapport_usage.rapport(tmp_path)["analyses"][0]["statut"] == "exporte"


def test_avertissement_donnees_sortantes(tmp_path, monkeypatch):
    """Livraison chez Thales : avec un LLM distant, l'interface dit que les textes sortent du poste ; rien avec le
    LLM « faux » ni avec Ollama (local)."""
    from streamlit.testing.v1 import AppTest
    monkeypatch.chdir(pathlib.Path(__file__).parent)
    monkeypatch.setattr(session, "SORTIE", tmp_path)
    at = AppTest.from_file("../interface/app.py", default_timeout=60).run()
    avis = lambda: any("aucune donnée confidentielle" in c.value for c in at.sidebar.caption)   # noqa: E731
    at.sidebar.selectbox(key="llm").set_value("faux").run()
    assert not avis()
    at.sidebar.selectbox(key="llm").set_value("codestral").run()
    assert avis()
    at.sidebar.selectbox(key="llm").set_value("ollama-qwen").run()
    assert not avis() and not at.exception


def test_dictee_signalee_avec_un_llm_local(tmp_path, monkeypatch):
    """Recette du 28/11 (point 12) : avec `ollama-qwen`, la note disait « rien ne sort du poste », mais la dictée part
    chez Mistral (Voxtral) quel que soit le LLM. L'interface le dit quand la dictée est disponible ; avec un LLM
    Mistral, l'avis général sur les données sortantes suffit."""
    from streamlit.testing.v1 import AppTest
    monkeypatch.chdir(pathlib.Path(__file__).parent)
    monkeypatch.setattr(session, "SORTIE", tmp_path)
    monkeypatch.setenv("MISTRAL_API_KEY", "cle-de-test")
    at = AppTest.from_file("../interface/app.py", default_timeout=60).run()
    dictee = lambda: any("La dictée est transcrite par Mistral" in c.value for c in at.sidebar.caption)   # noqa: E731
    at.sidebar.selectbox(key="llm").set_value("ollama-qwen").run()
    assert dictee() and not at.exception
    at.sidebar.selectbox(key="llm").set_value("faux").run()
    assert dictee()
    at.sidebar.selectbox(key="llm").set_value("codestral").run()
    assert not dictee()


def test_dictee_absente_expliquee_avec_gemini_seul(tmp_path, monkeypatch):
    """Recette du 30/11 : avec une clé Gemini seule (LLM par défaut), le micro n'apparaît pas, sans explication. La
    barre latérale dit pourquoi ; rien avec le LLM « faux »."""
    from streamlit.testing.v1 import AppTest
    monkeypatch.chdir(pathlib.Path(__file__).parent)
    monkeypatch.setattr(session, "SORTIE", tmp_path)
    from interface import cle_api
    monkeypatch.setattr(cle_api, "ENV", tmp_path / ".env")   # le .env d'un poste de développement est ignoré
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "cle-de-test")
    at = AppTest.from_file("../interface/app.py", default_timeout=60).run()
    sans_micro = lambda: any("Pas de micro" in c.value for c in at.sidebar.caption)   # noqa: E731
    assert at.sidebar.selectbox(key="llm").value == "gemini-lite" and sans_micro() and not at.exception
    at.sidebar.selectbox(key="llm").set_value("faux").run()
    assert not sans_micro()
