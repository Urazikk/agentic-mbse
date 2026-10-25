"""SF4 : commandes « / » du chat (/aide, /sa, /exigences, /documentaire) et consignes personnalisées des agents."""
import json
import pathlib
import pytest
from interface import session
from orchestration import prompts


@pytest.mark.parametrize("message, commande", [("/aide", True), ("  /sa", True), ("/sa ajoute : x", True),
                                               ("sa", False), ("Le système doit voler.", False), ("ok", False)])
def test_reconnaissance_des_commandes(message, commande):
    assert session.est_commande(message) is commande


def test_une_commande_n_est_ni_accord_ni_politesse_ni_analyse(tmp_path):
    for message in ("/ok", "/valider", "/sa", "/merci"):
        assert not session.est_accord(message)
        assert not session.est_politesse(message)
    aide = session.commande("/aide", sortie=tmp_path)["texte"]
    for c in ("/sa", "/exigences", "/documentaire", "ajoute :", "reinitialiser"):
        assert c in aide
    assert "Commande inconnue" in session.commande("/inconnue", sortie=tmp_path)["texte"]
    assert "Je n'ai pas compris" in session.commande("/sa supprime tout", sortie=tmp_path)["texte"]
    assert not (tmp_path / "reprise").exists()   # aucun run lancé


def test_contenu_de_sa(tmp_path):
    r = session.commande("/sa", llm="codestral", max_corrections=2, sortie=tmp_path)
    assert "Agent SA" in r["texte"] and "codestral-latest" in r["texte"]
    assert "Tours de correction automatique : 2" in r["texte"]
    assert session.NON_MESURE in r["texte"]   # avertissement : consigne personnalisée non mesurée
    assert "Aucune : consignes par défaut" in r["texte"]
    contenus = [c for _, c in r["depliants"]]
    # affichage : retours à la ligne codés en dur recollés, prompt envoyé au LLM inchangé
    assert session.recoller(prompts.SYSTEME_SA) in contenus
    assert session.recoller(prompts.CONSIGNE_NIVEAUX) in contenus
    exigences = session.commande("/exigences", sortie=tmp_path)
    assert session.recoller(prompts.SYSTEME_EXIGENCES) in [c for _, c in exigences["depliants"]]
    assert session.NON_MESURE in exigences["texte"] and "faux" in exigences["texte"]
    documentaire = session.commande("/documentaire", sortie=tmp_path)
    assert session.recoller(prompts.SYSTEME_DOCUMENTAIRE) in [c for _, c in documentaire["depliants"]]


def test_ajout_puis_reinitialisation_d_une_consigne(tmp_path):
    fichier = tmp_path / prompts.FICHIER_CONSIGNES
    r = session.commande("/sa ajoute : Nomme les acteurs au singulier.", sortie=tmp_path)
    assert "Consigne ajoutée à l'agent SA" in r["texte"] and session.NON_MESURE in r["texte"]
    session.commande("/sa ajoute Limite-toi à 6 fonctions principales.", sortie=tmp_path)
    session.commande("/exigences ajoute : Une seule fonction source par exigence.", sortie=tmp_path)
    assert json.loads(fichier.read_text(encoding="utf-8")) == {
        "sa": ["Nomme les acteurs au singulier.", "Limite-toi à 6 fonctions principales."],
        "exigences": ["Une seule fonction source par exigence."]}
    vue = session.commande("/sa", sortie=tmp_path)
    assert "1. Nomme les acteurs au singulier." in vue["texte"]
    assert "Limite-toi à 6 fonctions principales." in vue["depliants"][0][1]   # prompt effectif montré
    retrait = session.commande("/sa réinitialiser", sortie=tmp_path)["texte"]
    assert "2 consignes personnalisées retirées" in retrait
    assert prompts.lire_consignes(fichier) == {"exigences": ["Une seule fonction source par exigence."]}
    session.commande("/exigences reinitialiser", sortie=tmp_path)
    assert not fichier.exists()   # plus aucune consigne : fichier retiré
    assert "aucune consigne" in session.commande("/sa reinitialiser", sortie=tmp_path)["texte"]
    assert "Consigne vide" in session.commande("/sa ajoute :", sortie=tmp_path)["texte"]


def test_prompt_systeme_enrichi_seulement_avec_une_consigne(tmp_path):
    assert prompts.lire_consignes(tmp_path / "absent.json") == {}
    for agent, defaut in prompts.SYSTEMES.items():
        assert prompts.systeme(agent) == defaut
        assert prompts.systeme(agent, {}) == defaut
    enrichi = prompts.systeme("sa", {"sa": ["Nomme les acteurs au singulier."]})
    assert enrichi.startswith(prompts.SYSTEME_SA) and enrichi.endswith("- Nomme les acteurs au singulier.")
    assert prompts.systeme("exigences", {"sa": ["x"]}) == prompts.SYSTEME_EXIGENCES   # agent non concerné
    (tmp_path / prompts.FICHIER_CONSIGNES).write_text("pas du JSON", encoding="utf-8")
    assert prompts.lire_consignes(tmp_path / prompts.FICHIER_CONSIGNES) == {}   # illisible : par défaut


def _systemes(run_id: str) -> dict[str, str]:
    return {a["agent"]: a["messages"][0].content for a in session._LLMS[run_id].appels}


def test_run_de_l_interface_avec_et_sans_consigne(tmp_path):
    sans = session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path)
    assert _systemes(sans) == {"SA": prompts.SYSTEME_SA, "EXIGENCES": prompts.SYSTEME_EXIGENCES}
    session.commande("/sa ajoute : Nomme les acteurs au singulier.", sortie=tmp_path)
    avec = session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path)
    systemes = _systemes(avec)
    assert systemes["SA"].endswith("- Nomme les acteurs au singulier.")
    assert systemes["EXIGENCES"] == prompts.SYSTEME_EXIGENCES
    assert any("consigne(s) personnalisée(s)" in l for l in session.lire(avec, tmp_path)["journal"])
    assert not any("consigne(s) personnalisée(s)" in l for l in session.lire(sans, tmp_path)["journal"])


def test_commande_pendant_une_pause_n_est_pas_une_decision(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.chdir(pathlib.Path(__file__).resolve().parent.parent)
    monkeypatch.setattr(session, "SORTIE", tmp_path)
    at = AppTest.from_file("../interface/app.py", default_timeout=60).run()
    at.selectbox(key="llm").set_value("faux").run()
    at.selectbox(key="cas_pret").set_value("drone_s2_provisoire").run()
    at.button(key="lancer_cas").click().run()
    run_id = at.session_state["run_id"]
    avant = session.lire(run_id)
    assert avant["en_pause"]
    at.chat_input[0].set_value("/sa").run()
    assert not at.exception
    apres = session.lire(run_id)
    assert apres["en_pause"] and apres["refus"] == avant["refus"] == 0 and apres["journal"] == avant["journal"]
    assert at.session_state["run_id"] == run_id   # aucun nouveau run
    assert any(m.markdown and "**Agent SA**" in m.markdown[0].value for m in at.chat_message)
    assert any(e.label.startswith("Prompt système") for e in at.expander)
    assert len([b for b in at.button if b.key and b.key.startswith("valider-")]) == 1   # la pause attend toujours
    at.chat_input[0].set_value("/sa ajoute : Nomme les acteurs au singulier.").run()
    assert not at.exception and session.lire(run_id)["en_pause"]
    assert (tmp_path / prompts.FICHIER_CONSIGNES).is_file()
