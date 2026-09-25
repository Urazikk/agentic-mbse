"""SF4 : interface de validation en conversation (logique et application Streamlit, avec le faux LLM)."""
import pathlib
import pytest
from interface import session


def test_cas_depuis_message():
    s2 = session.cas_depuis_message("Drone d'inspection de ponts.\n- Le système doit voler 30 min.\n"
                                    "2) Le système doit filmer en 4K.")
    assert s2 == {"scenario": "S2", "besoin": "Drone d'inspection de ponts.",
                  "exigences_fournies": ["Le système doit voler 30 min.", "Le système doit filmer en 4K."]}
    assert session.cas_depuis_message("Un drone qui inspecte les ponts") == {
        "scenario": "S1", "besoin": "Un drone qui inspecte les ponts"}


@pytest.mark.parametrize("message, accord", [("ok", True), ("OK !", True), ("je valide", True),
                                             ("ok mais ajoute une fonction", False), ("non", False)])
def test_est_accord(message, accord):
    assert session.est_accord(message) is accord


def test_lancer_valider_exporter(tmp_path):
    run_id = session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path)
    r = session.lire(run_id, tmp_path)
    assert r["en_pause"] and r["statut"] == "en_cours"
    exigences = session.tableaux(r["pause"]["etat"])["Exigences"]
    assert exigences and all(e["fonctions sources"] != "AUCUNE" for e in exigences)
    assert not (tmp_path / run_id).exists()   # rien d'écrit avant l'accord
    session.decider(run_id, "accord", sortie=tmp_path)
    r = session.lire(run_id, tmp_path)
    assert r["statut"] == "exporte" and all(pathlib.Path(f).is_file() for f in r["fichiers"])


def test_cas_du_chat_repris_depuis_le_disque(tmp_path):
    """Un cas écrit dans le chat est enregistré avec le run : reprise possible (interface ou run.py)."""
    run_id = session.lancer({"scenario": "S2", "besoin": "Drone", "exigences_fournies": ["Le système doit voler."]},
                            "faux", sortie=tmp_path)
    assert (tmp_path / "reprise" / f"{run_id}_cas.json").is_file()
    session.decider(run_id, "refus", "Ajouter une fonction de retour au point de départ.", sortie=tmp_path)
    assert session.lire(run_id, tmp_path)["en_pause"]


def test_application_conversation(tmp_path, monkeypatch):
    """Parcours complet dans l'application : besoin et exigences, proposition, « ok », export."""
    from streamlit.testing.v1 import AppTest
    monkeypatch.chdir(pathlib.Path(__file__).resolve().parent.parent)
    monkeypatch.setattr(session, "SORTIE", tmp_path)
    at = AppTest.from_file("../interface/app.py", default_timeout=60).run()
    assert not at.exception
    at.selectbox(key="llm").set_value("faux").run()
    at.chat_input[0].set_value("Drone de surveillance.\n- Le système doit suivre une trajectoire.").run()
    assert not at.exception
    assert any("scénario S2" in m.markdown[0].value for m in at.chat_message if m.markdown)
    assert at.metric[0].label == "Capacités"
    at.chat_input[0].set_value("ok").run()
    assert not at.exception
    assert any("exporté" in s.value for s in at.success)


def _app_cas_pret(tmp_path, monkeypatch):
    """Application lancée sur le cas prêt drone_s2_provisoire avec le faux LLM, arrêtée à la proposition."""
    from streamlit.testing.v1 import AppTest
    monkeypatch.chdir(pathlib.Path(__file__).resolve().parent.parent)
    monkeypatch.setattr(session, "SORTIE", tmp_path)
    at = AppTest.from_file("../interface/app.py", default_timeout=60).run()
    at.selectbox(key="llm").set_value("faux").run()
    at.selectbox(key="cas_pret").set_value("drone_s2_provisoire").run()
    at.button(key="lancer_cas").click().run()
    assert not at.exception
    run_id = at.session_state["run_id"]
    assert session.lire(run_id)["en_pause"]
    return at, run_id


def _cles(at, prefixe: str) -> list[str]:
    return [b.key for b in at.button if b.key and b.key.startswith(prefixe)]


def test_bouton_valider_et_exporter(tmp_path, monkeypatch):
    at, run_id = _app_cas_pret(tmp_path, monkeypatch)
    assert any("Rien n'est écrit dans le modèle" in c.value for c in at.caption)
    valider = _cles(at, "valider-")
    assert len(valider) == 1   # un seul jeu de boutons : sous la dernière proposition
    at.button(key=valider[0]).click().run()
    assert not at.exception
    assert session.lire(run_id)["statut"] == "exporte"
    assert any("exporté" in s.value for s in at.success)
    assert not _cles(at, "valider-")   # plus rien à valider


def test_bouton_demander_une_correction(tmp_path, monkeypatch):
    at, run_id = _app_cas_pret(tmp_path, monkeypatch)
    avant = _cles(at, "valider-")
    at.button(key=_cles(at, "corriger-")[0]).click().run()
    envoyer = _cles(at, "envoyer-")
    assert len(envoyer) == 1
    at.button(key=envoyer[0]).click().run()   # commentaire vide : refusé, le run reste à la même pause
    assert any("Décrivez la correction" in w.value for w in at.warning)
    assert not any("Correction prise en compte" in m.markdown[0].value for m in at.chat_message if m.markdown)
    at.text_area(key=envoyer[0].replace("envoyer-", "commentaire-")).input("Ajouter une fonction de retour.").run()
    at.button(key=envoyer[0]).click().run()
    assert not at.exception
    r = session.lire(run_id)
    assert r["en_pause"]
    assert any("Ajouter une fonction de retour." in l for l in r["journal"])   # refus commenté transmis
    assert any("Correction prise en compte" in m.markdown[0].value for m in at.chat_message if m.markdown)
    apres = _cles(at, "valider-")
    assert len(apres) == 1 and apres != avant   # boutons sous la nouvelle bulle seulement

