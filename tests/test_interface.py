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
                                             ("Ok, c'est bon.", True), ("Oui, je valide.", True),
                                             ("C\u2019est validé.", True), ("Valider.", True),
                                             ("ok mais ajoute une fonction", False), ("non", False),
                                             ("pas ok", False), ("Ce n'est pas bon.", False), ("merci", False),
                                             ("", False)])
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


def test_import_direct_dit_ce_qui_a_ete_modifie_et_quoi_faire(tmp_path, monkeypatch):
    """Recette du 22/11 : après un import direct, la bulle disait « Copie Capella : dossier ... (déjà ouverte dans
    Capella) », faux deux fois (ce n'est pas une copie, et Capella ne l'a pas rechargée), et ne donnait ni la
    sauvegarde ni la marche à suivre. Avant l'accord, une consigne demande de fermer le projet dans Capella."""
    import shutil
    from streamlit.testing.v1 import AppTest
    racine = pathlib.Path(__file__).resolve().parent.parent
    projet = tmp_path / "ingenieur" / "vide"
    shutil.copytree(racine / "cas" / "modeles" / "vide", projet)
    monkeypatch.chdir(racine)
    monkeypatch.setattr(session, "SORTIE", tmp_path / "sorties")
    at = AppTest.from_file("../interface/app.py", default_timeout=60).run()
    at.selectbox(key="llm").set_value("faux").run()
    at.text_input(key="projet").set_value(str(projet / "empty.aird")).run()
    at.checkbox(key="en_place").check().run()
    assert any("enregistrez et fermez ce projet dans Capella" in c.value for c in at.caption)
    at.selectbox(key="cas_pret").set_value("drone_s2_provisoire").run()
    at.button(key="lancer_cas").click().run()
    run_id = at.session_state["run_id"]
    at.button(key=_cles(at, "valider-")[0]).click().run()
    assert not at.exception and session.lire(run_id)["statut"] == "exporte"
    assert any("écrit directement dans votre projet" in s.value for s in at.success)
    infos = " ".join(i.value for i in at.info)
    assert "sauvegarde du projet avant import direct" in infos and "F5" in infos
    textes = " ".join(m.value for m in at.markdown)
    assert "Votre projet modifié : dossier **vide**" in textes and "Copie Capella" not in textes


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



def test_suivi_des_etapes(tmp_path):
    """Chaque étape du graphe est signalée dès qu'elle se termine (affichage en direct dans l'interface)."""
    lignes: list[str] = []
    run_id = session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path, suivi=lignes.append)
    assert lignes[0] == "Entrées qualifiées"
    assert any(l.startswith("Agent SA") for l in lignes) and any(l.startswith("Agent Exigences") for l in lignes)
    assert lignes[-1].startswith("Contrôles SF3")
    fin: list[str] = []
    session.decider(run_id, "accord", sortie=tmp_path, suivi=fin.append)
    assert fin[0] == "Accord de l'ingénieur" and fin[-2].startswith("Export : ") and "specification.md" in fin[-2]
    assert fin[-1].startswith("Agent documentaire : Spécification Système rédigée")


def test_schema_de_la_sa():
    etat = {"fonctions": [{"id": "FCT-001", "nom": "Se localiser", "allouee_a": "Systeme"},
                          {"id": "FCT-002", "nom": "Calculer la \"position\"", "parent": "FCT-001",
                           "allouee_a": "Systeme"},
                          {"id": "FCT-003", "nom": "Piloter", "allouee_a": "Opérateur"}],
            "echanges": [{"id": "EXC-001", "nom": "Consigne", "source_fct": "FCT-003", "cible_fct": "FCT-001"},
                         {"id": "EXC-002", "nom": "Fantôme", "source_fct": "FCT-009", "cible_fct": "FCT-001"}],
            "chaines": [{"id": "CHN-001", "nom": "Guider", "fonctions": ["FCT-003", "FCT-001"]}]}
    dot = session.schema_dot(etat)
    assert 'label="Système"' in dot and 'label="Acteur : Opérateur"' in dot
    assert 'subgraph "cluster_FCT-001"' in dot and '\\"position\\"' in dot   # décomposition, guillemets échappés
    assert '"FCT-003" -> "FCT-002" [label="Consigne", lhead="cluster_FCT-001"]' in dot   # vers le cadre du parent
    assert "Fantôme" not in dot and "penwidth=2.2" not in dot
    assert 'lhead="cluster_FCT-001", color="#0B5394"' in session.schema_dot(etat, "CHN-001")   # chaîne en évidence


def test_onglet_schema_affiche(tmp_path, monkeypatch):
    at, _ = _app_cas_pret(tmp_path, monkeypatch)
    assert not at.exception
    assert at.tabs[0].label == "Schéma"
    assert any(e.label.startswith("Déroulé") for e in at.expander)


def test_schema_replie_sur_les_fonctions_principales():
    etat = {"fonctions": [{"id": "FCT-001", "nom": "Naviguer", "allouee_a": "Systeme"},
                          {"id": "FCT-002", "nom": "Se localiser", "parent": "FCT-001", "allouee_a": "Systeme"},
                          {"id": "FCT-003", "nom": "Calculer", "parent": "FCT-002", "allouee_a": "Systeme"},
                          {"id": "FCT-004", "nom": "Filmer", "allouee_a": "Systeme"}],
            "echanges": [{"id": "EXC-001", "nom": "Position", "source_fct": "FCT-003", "cible_fct": "FCT-004"},
                         {"id": "EXC-002", "nom": "Cap", "source_fct": "FCT-002", "cible_fct": "FCT-004"},
                         {"id": "EXC-003", "nom": "Interne", "source_fct": "FCT-003", "cible_fct": "FCT-001"}],
            "chaines": [{"id": "CHN-001", "nom": "Suivre", "fonctions": ["FCT-002", "FCT-003", "FCT-004"]}]}
    r = session.replier(etat)
    assert [f["id"] for f in r["fonctions"]] == ["FCT-001", "FCT-004"]
    assert r["fonctions"][0]["nom"] == "Naviguer (+2 sous-fonctions)"
    echanges = [(x["source_fct"], x["cible_fct"], x["nom"]) for x in r["echanges"]]
    assert echanges == [("FCT-001", "FCT-004", "2 échanges")]
    assert r["chaines"][0]["fonctions"] == ["FCT-001", "FCT-004"]
    dot = session.schema_dot(etat, "CHN-001", detail=False)
    assert "cluster_FCT" not in dot and "Interne" not in dot and "penwidth=2.2" in dot


def test_accord_formule_librement_dans_le_chat(tmp_path, monkeypatch):
    """Réponse dictée ou tapée librement (« Ok, c'est bon. ») : vaut accord, comme le bouton Valider et exporter ;
    le message de l'ingénieur apparaît dans la conversation."""
    at, run_id = _app_cas_pret(tmp_path, monkeypatch)
    at.chat_input[0].set_value("Ok, c'est bon.").run()
    assert not at.exception
    assert session.lire(run_id)["statut"] == "exporte"
    assert any(m.markdown and m.markdown[0].value == "Ok, c'est bon." for m in at.chat_message)


@pytest.mark.parametrize("message, accord", [("oui ?", False), ("C'est bon ?", False), ("ok ?", False),
                                             ("oui ？", False), ("¿ ok", False),
                                             ("Super !", True), ("Très bien.", True), ("pas bien", False)])
def test_une_question_n_est_jamais_un_accord(message, accord):
    """« oui ？ » (point d'interrogation pleine chasse) valait accord avant le 25/11."""
    assert session.est_accord(message) is accord


def test_question_pendant_la_pause_ne_relance_rien(tmp_path, monkeypatch):
    """Recette du 24/11 : « oui ? » pendant une pause relançait les deux agents et comptait un refus (au troisième,
    le run s'arrêtait). La question n'est ni un accord ni un refus : la décision est redemandée, rien n'est relancé.
    Une question qui demande un changement reste un refus commenté."""
    assert session.question_d_accord("oui ?") and session.question_d_accord("C'est bon ?")
    assert not session.question_d_accord("ok") and not session.question_d_accord("tu peux ajouter une alerte ?")
    at, run_id = _app_cas_pret(tmp_path, monkeypatch)
    avant = session.lire(run_id)
    at.chat_input[0].set_value("oui ?").run()
    assert not at.exception
    apres = session.lire(run_id)
    assert apres["en_pause"] and apres["refus"] == avant["refus"] == 0
    assert apres["consommation"] == avant["consommation"]   # aucun agent rappelé
    assert any("Rien n'a été relancé" in m.markdown[0].value for m in at.chat_message if m.markdown)
    assert _cles(at, "valider-")   # les boutons de décision restent sous la proposition


def test_politesse_et_heuristique_du_premier_message():
    assert session.est_politesse("Merci beaucoup !") and session.est_politesse("ok")
    assert not session.est_politesse("Un drone qui inspecte les ponts")
    # une phrase unique avec « doit » est une consigne ; « -40 °C » ou « **Contexte** » ne sont pas des puces
    assert session.cas_depuis_message("Je veux un drone qui doit inspecter des ponts.")["scenario"] == "S1"
    cas = session.cas_depuis_message("**Contexte**\n- Le système doit voler.\n-40 °C à +60 °C en opération")
    assert cas["exigences_fournies"] == ["Le système doit voler."]
    assert "-40 °C" in cas["besoin"] and "**Contexte**" in cas["besoin"]


@pytest.mark.parametrize("texte", [
    "Je veux un drone de livraison de colis.\nIl doit transporter 2 kg sur 10 km.\nIl doit éviter les obstacles.",
    "Je souhaite un drone de livraison.\nIl devra voler par vent fort.\nOn doit pouvoir le piloter à distance.",
    "Je veux un drone de livraison de colis en ville. Il doit transporter 2 kg. Il doit éviter les obstacles."])
def test_besoin_redige_sur_plusieurs_lignes_reste_une_consigne(texte):
    """Recette du 24/11 : trois phrases de besoin, une par ligne (tapées ou dictées : la dictée met une phrase par
    ligne), donnaient S2 à cause de « Il doit ». Une ligne qui commence par un pronom reprend la phrase précédente."""
    assert session.cas_depuis_message(texte) == {"scenario": "S1", "besoin": " ".join(texte.split("\n"))}


def test_exigences_sans_puces_restent_des_exigences():
    """« doit », « devra », « shall », « must » (même liste que pour un document déposé) ; sujet nommé : exigence."""
    cas = session.cas_depuis_message("Le drone doit voler 30 min.\nLe drone devra résister à la pluie.")
    assert cas["scenario"] == "S2" and len(cas["exigences_fournies"]) == 2


@pytest.mark.parametrize("texte, n", [
    ("Le drone doit voler 30 min.\nIl doit résister à la pluie.\nIl doit porter 2 kg.", 3),
    ("- Le drone doit voler 30 min.\nIl doit résister à la pluie.", 2),
    ("On-board software shall log faults.\nThe drone shall fly 30 min.", 2)])
def test_pronom_apres_une_exigence_reste_une_exigence(texte, n):
    """Après une exigence, « Il doit... » en est une autre (sinon elle échappait aux contrôles des exigences
    fournies) ; « On-board » ne commence pas par le pronom « on »."""
    cas = session.cas_depuis_message(texte)
    assert cas["scenario"] == "S2" and len(cas["exigences_fournies"]) == n and not cas["besoin"]


def test_pronom_anglais_apres_un_besoin():
    assert session.cas_depuis_message("I want a delivery drone.\nIt must fly 30 min.")["scenario"] == "S1"


def test_run_interrompu_puis_poursuivi_et_lecture_sans_cle(tmp_path, monkeypatch):
    """Page rechargée ou message envoyé pendant le travail des agents : le run s'arrête entre deux étapes, puis
    est poursuivi là où il s'était arrêté. lire() et etat_run() n'appellent aucun agent : pas de clé nécessaire."""
    class Coupure(Exception):
        pass

    def couper(ligne):
        if ligne.startswith("Agent SA"):
            raise Coupure
    runs = []
    with pytest.raises(Coupure):
        session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path, suivi=couper, au_depart=runs.append)
    run_id = runs[0]
    assert session.etat_run(run_id, tmp_path) == "interrompu"
    session.poursuivre(run_id, tmp_path)
    assert session.etat_run(run_id, tmp_path) == "en_pause"
    meta = tmp_path / "reprise" / f"{run_id}.json"
    meta.write_text(meta.read_text(encoding="utf-8").replace('"faux"', '"codestral"'), encoding="utf-8")
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    assert session.lire(run_id, tmp_path)["en_pause"]   # lecture sans clé API
    assert session.etat_run("inexistant", tmp_path) == "inconnu"


def test_rechargement_pendant_le_travail_des_agents_une_seule_execution(tmp_path, monkeypatch):
    """Audit du 25/11 (recette, point 9) : page rechargée pendant un appel au LLM. L'ancienne exécution va au bout de
    son étape, puis Streamlit l'arrête (StopException, une BaseException) ; la nouvelle page voyait le run
    « interrompu » et le poursuivait aussitôt : deux exécutions du même run. Tant qu'un déroulé tourne, le run est
    « en_cours », tout second déroulé est refusé, et la page attend sans rappeler les agents."""
    class ArretStreamlit(BaseException):   # comme StopException
        pass

    runs, vu_pendant = [], []

    def couper(ligne):
        vu_pendant.append(session.etat_run(runs[0], tmp_path))
        with pytest.raises(session.RunEnCours):   # nouvelle page, autre onglet : pas de second déroulé
            session.poursuivre(runs[0], tmp_path)
        raise ArretStreamlit
    with pytest.raises(ArretStreamlit):
        session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path, suivi=couper, au_depart=runs.append)
    run_id = runs[0]
    assert vu_pendant == ["en_cours"]
    assert session.etat_run(run_id, tmp_path) == "interrompu"   # libéré même après l'arrêt de Streamlit
    session.poursuivre(run_id, tmp_path)
    assert session.etat_run(run_id, tmp_path) == "en_pause"

    # page rouverte pendant que les agents travaillent encore ailleurs : attente, aucun agent rappelé
    from streamlit.testing.v1 import AppTest
    monkeypatch.chdir(pathlib.Path(__file__).resolve().parent.parent)
    monkeypatch.setattr(session, "SORTIE", tmp_path)
    poursuites = []
    monkeypatch.setattr(session, "poursuivre", lambda *a, **kw: poursuites.append(a))
    session._ACTIFS.add(run_id)
    try:
        at = AppTest.from_file("../interface/app.py", default_timeout=60)
        at.query_params["run"] = run_id
        at.run()
        assert not at.exception and not poursuites
        assert any("Les agents terminent leur étape en cours" in i.value for i in at.info)
        assert not _cles(at, "valider-")   # aucune décision possible pendant ce temps
    finally:
        session._ACTIFS.discard(run_id)


def test_archive_de_la_copie_capella(tmp_path):
    pytest.importorskip("capellambse")
    import io
    import zipfile
    run_id = session.lancer("drone_s2_provisoire", "faux", modele=session.MODELES["modèle Capella vide"],
                            sortie=tmp_path)
    session.decider(run_id, "accord", sortie=tmp_path)
    aird = next(f for f in session.lire(run_id, tmp_path)["fichiers"] if f.endswith(".aird"))
    noms = zipfile.ZipFile(io.BytesIO(session.archive_copie(aird))).namelist()
    assert {pathlib.Path(n).suffix for n in noms} >= {".aird", ".capella", ".afm"}


def _app(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.chdir(pathlib.Path(__file__).resolve().parent.parent)
    monkeypatch.setattr(session, "SORTIE", tmp_path)
    at = AppTest.from_file("../interface/app.py", default_timeout=60).run()
    at.selectbox(key="llm").set_value("faux").run()
    return at


def test_merci_apres_export_ne_relance_rien_et_deux_exports(tmp_path, monkeypatch):
    """Après un export, « merci » ne lance pas de nouvelle analyse (appel LLM) ; deux exports dans la même
    conversation ne provoquent pas de clé de widget en double (StreamlitDuplicateElementKey)."""
    at = _app(tmp_path, monkeypatch)
    for _ in range(2):
        at.chat_input[0].set_value("Drone.\n- Le système doit voler.\n- Le système doit filmer.").run()
        at.chat_input[0].set_value("ok").run()
        assert not at.exception
    runs = list((tmp_path / "reprise").glob("????????.json"))
    at.chat_input[0].set_value("merci").run()
    assert not at.exception
    assert list((tmp_path / "reprise").glob("????????.json")) == runs
    assert "Ce run est terminé" in at.chat_message[-1].markdown[0].value


def test_rechargement_de_la_page_retrouve_la_proposition(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    at = _app(tmp_path, monkeypatch)
    at.chat_input[0].set_value("Drone.\n- Le système doit voler.\n- Le système doit filmer.").run()
    run_id = at.session_state["run_id"]
    assert at.query_params["run"] == [run_id]
    recharge = AppTest.from_file("../interface/app.py", default_timeout=60)
    recharge.query_params["run"] = run_id
    recharge.run()
    assert not recharge.exception
    assert recharge.session_state["run_id"] == run_id
    assert any(b.key and b.key.startswith("valider-") for b in recharge.button)


def test_cles_du_terminal_non_effacees_par_un_env_vide(tmp_path, monkeypatch):
    """Le .env créé depuis .env.exemple contient « MISTRAL_API_KEY= » : une clé exportée dans le terminal reste."""
    import dotenv
    monkeypatch.setenv("MISTRAL_API_KEY", "cle-du-terminal")
    monkeypatch.setattr(dotenv, "dotenv_values", lambda *a, **k: {"MISTRAL_API_KEY": "", "AUTRE_CLE": "x"})
    _app(tmp_path, monkeypatch)
    import os
    assert os.environ["MISTRAL_API_KEY"] == "cle-du-terminal" and os.environ["AUTRE_CLE"] == "x"
    monkeypatch.delenv("AUTRE_CLE")


def test_import_capella_rate_puis_reessaye_sans_rappeler_les_agents(tmp_path, monkeypatch):
    """Export fait mais import dans Capella en échec (workspace verrouillé) : l'interface le dit, propose les
    téléchargements et « Réessayer l'import dans Capella », qui relance l'import seul (aucun appel au LLM)."""
    pytest.importorskip("capellambse")
    from orchestration import noeuds
    tentatives = []

    def importer(copie, origine=None):
        tentatives.append(copie)
        if len(tentatives) == 1:
            return ["SF5 : import Capella : workspace utilisé par un autre Capella"], False
        return ["SF5 : importé dans Capella (ws/p), validation Capella : 0 erreur, 3 avertissement(s)"], True
    monkeypatch.setattr(noeuds, "importer_dans_capella", importer)
    at = _app(tmp_path, monkeypatch)
    at.selectbox(key="modele").set_value("modèle Capella vide").run()
    at.chat_input[0].set_value("Drone.\n- Le système doit voler.\n- Le système doit filmer.").run()
    run_id = at.session_state["run_id"]
    at.chat_input[0].set_value("ok").run()
    assert not at.exception
    assert any("une étape de l'export n'a pas abouti" in w.value for w in at.warning)
    appels_llm = len(session._LLMS[run_id].appels)   # agents et agent documentaire, jusqu'à l'export
    reessayer = [b.key for b in at.button if b.key and b.key.startswith("reimport-")]
    assert len(reessayer) == 1 and at.get("download_button")   # état approuvé, spécification, copie en zip
    at.button(key=reessayer[0]).click().run()
    assert not at.exception
    assert len(tentatives) == 2 and tentatives[0] == tentatives[1]   # même copie, rien n'est réécrit
    assert "Importé dans Capella." in at.chat_message[-1].markdown[0].value
    assert len(session._LLMS[run_id].appels) == appels_llm


def test_dictee_remise_dans_la_zone_de_saisie_puis_envoyee_apres_relecture(tmp_path, monkeypatch):
    """Fin d'une dictée : rien n'est envoyé ni lancé, la transcription est dans la zone de saisie ; l'ingénieur la
    complète puis l'envoie, et c'est la version relue qui part (mention « dicté au micro, relu avant l'envoi »)."""
    from interface import voix
    transcription = "Le système doit détecter un mouvement.\nLe système doit alerter l'opérateur."
    vrai = voix.depouiller
    monkeypatch.setattr(voix, "depouiller",
                        lambda s, *a: (None, transcription, None) if getattr(s, "text", s) == "<dictée>"
                        else vrai(s, *a))
    at = _app(tmp_path, monkeypatch)
    at.chat_input[0].set_value("<dictée>").run()
    assert not at.exception
    assert at.chat_input[0].value == transcription   # dans la zone de saisie, pas envoyé
    assert any("relisez ou complétez" in toast.value for toast in at.toast)
    assert not (tmp_path / "reprise").exists() and not any(m.name == "user" for m in at.chat_message)
    at.chat_input[0].set_value(transcription + "\nLe système doit enregistrer les alertes.").run()
    assert not at.exception
    envoye = next(m for m in at.chat_message if m.name == "user")
    assert "enregistrer les alertes" in envoye.markdown[0].value
    assert any("relu avant l'envoi" in c.value for c in envoye.caption)
    assert "J'ai compris : 3 exigences, scénario S2." in at.chat_message[-1].markdown[0].value


def test_document_depose_lance_l_analyse_aussitot(tmp_path, monkeypatch):
    """Un document déposé (trombone de la barre de saisie) lance l'analyse sans autre clic : la bulle de l'ingénieur
    nomme le fichier et montre le texte extrait, la réponse dit ce qui a été compris ; même pendant une pause,
    c'est une nouvelle analyse et non une décision."""
    from types import SimpleNamespace
    from interface import document
    cdc = ("Parking intelligent de 200 places.\n"
           "- Le système doit détecter l'occupation de chaque place.\n"
           "- Le système doit guider le conducteur vers une place libre.\n").encode()

    class Fichier:
        name = "cdc.txt"

        def getvalue(self):
            return cdc

    vrai = document.lire
    monkeypatch.setattr(document, "lire", lambda s, *a: vrai(SimpleNamespace(text="", files=[Fichier()]), *a)
                        if getattr(s, "text", s) == "<fichier>" else vrai(s, *a))
    at = _app(tmp_path, monkeypatch)
    at.chat_input[0].set_value("<fichier>").run()
    assert not at.exception
    envoye = next(m for m in at.chat_message if m.name == "user")
    assert any("cdc.txt" in c.value for c in envoye.caption)
    assert "Texte extrait" in envoye.expander[0].label
    assert "J'ai lu cdc.txt : 2 exigences, scénario S2" in at.chat_message[-1].markdown[0].value
    premier = at.session_state["run_id"]
    assert session.etat_run(premier, tmp_path) == "en_pause"
    at.chat_input[0].set_value("<fichier>").run()   # proposition en attente : nouvelle analyse, pas un refus
    assert not at.exception
    assert at.session_state["run_id"] != premier and session.lire(premier, tmp_path)["refus"] == 0


def test_document_illisible_rien_n_est_lance(tmp_path, monkeypatch):
    """Document illisible (PDF scanné) : message clair, aucun run ; le texte tapé avec lui revient dans la zone."""
    from interface import document
    vrai = document.lire
    monkeypatch.setattr(document, "lire", lambda s, *a: (None, "ce PDF ne contient pas de texte")
                        if getattr(s, "text", s) == "Voici le CDC" else vrai(s, *a))
    at = _app(tmp_path, monkeypatch)
    at.chat_input[0].set_value("Voici le CDC").run()
    assert not at.exception
    assert any("Document non lu : ce PDF ne contient pas de texte" in e.value for e in at.error)
    assert at.chat_input[0].value == "Voici le CDC"
    assert not (tmp_path / "reprise").exists() and not any(m.name == "user" for m in at.chat_message)


def test_anomalies_regroupees_avec_les_elements_concernes(tmp_path, monkeypatch):
    """Un même défaut sur plusieurs éléments est lu une fois : code, message complet, éléments concernés avec leur
    nom. Après l'accord, l'interface dit que les anomalies acceptées sont dans la spécification."""
    etat = {"echanges": [{"id": "EXC-001", "nom": "Piste"}, {"id": "EXC-002", "nom": "Alerte"}]}
    msg = "FCT-001 est décomposée : relie l'échange à une sous-fonction"
    groupes = session.anomalies_groupees(
        [{"code": "ECHANGE_FONCTION_MERE", "element": "EXC-001", "message": msg},
         {"code": "ECHANGE_FONCTION_MERE", "element": "EXC-002", "message": msg},
         {"code": "SA_VIDE", "element": "Systeme", "message": "aucune fonction", "preexistante": True}], etat)
    assert [(g["code"], g["elements"], g["preexistante"]) for g in groupes] == [
        ("ECHANGE_FONCTION_MERE", ["EXC-001 Piste", "EXC-002 Alerte"], False), ("SA_VIDE", ["Systeme"], True)]
    at = _app(tmp_path, monkeypatch)   # exigences tapées : le faux LLM répond sur d'autres textes (anomalies)
    at.chat_input[0].set_value("Drone de surveillance.\n- Le système doit suivre une trajectoire.").run()
    assert not at.exception
    assert any("EXIGENCE_FOURNIE_MODIFIEE" in m.value for m in at.markdown)
    assert any(c.value.startswith("Élément concerné : REQ-001") for c in at.caption)
    at.chat_input[0].set_value("ok").run()
    assert not at.exception
    assert any("acceptée à la validation" in i.value for i in at.info)


def _runs_de_chaque_statut(tmp_path) -> dict[str, str]:
    """Un run par statut de l'historique, avec le faux LLM, du plus ancien au plus récent."""
    class Coupure(Exception):
        pass

    def couper(ligne):
        if ligne.startswith("Agent SA"):
            raise Coupure
    runs = {"en_pause": session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path)}
    runs["exporte"] = session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path)
    session.decider(runs["exporte"], "accord", sortie=tmp_path)
    runs["refuse"] = session.lancer({"scenario": "S2", "besoin": "Drone d'inspection de ponts. Il vole de jour.",
                                     "exigences_fournies": ["Le système doit voler."]},
                                    "faux", max_corrections=0, sortie=tmp_path)
    session.decider(runs["refuse"], "refus", "Non.", sortie=tmp_path)
    departs = []
    with pytest.raises(Coupure):
        session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path, suivi=couper, au_depart=departs.append)
    runs["interrompu"] = departs[0]
    runs["echec"] = session.lancer({"scenario": "S2", "besoin": "Sans exigence", "exigences_fournies": []},
                                   "faux", sortie=tmp_path)
    return runs


def test_historique_trie_avec_titres_et_statuts(tmp_path):
    runs = _runs_de_chaque_statut(tmp_path)
    liste = session.lister_runs(tmp_path)
    assert [r["id"] for r in liste] == list(reversed(runs.values()))   # du plus récent au plus ancien
    assert {r["id"]: r["statut"] for r in liste} == {v: k for k, v in runs.items()}
    par_id = {r["id"]: r for r in liste}
    assert par_id[runs["refuse"]]["titre"] == "Drone d'inspection de ponts"   # début du besoin : 1re phrase
    assert par_id[runs["refuse"]]["libelle"] == "refusé" and par_id[runs["refuse"]]["scenario"] == "S2"
    titre = par_id[runs["en_pause"]]["titre"]
    assert titre.startswith("Drone de surveillance") and len(titre) <= 63
    session.renommer(runs["en_pause"], "  Drone   lignes HT ", tmp_path)
    assert {r["id"]: r["titre"] for r in session.lister_runs(tmp_path)}[runs["en_pause"]] == "Drone lignes HT"
    assert [r["id"] for r in session.lister_runs(tmp_path, limite=2)] == [runs["echec"], runs["interrompu"]]
    assert session.lister_runs(tmp_path / "vide") == [] and not (tmp_path / "vide").exists()


def test_historique_ignore_les_fichiers_corrompus(tmp_path):
    bon = session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path)
    reprise = tmp_path / "reprise"
    (reprise / "tronque.json").write_text('{"cas": ', encoding="utf-8")
    (reprise / "liste.json").write_text("[1, 2]", encoding="utf-8")
    (reprise / "sanscas.json").write_text('{"cas": "introuvable.json", "llm": "faux", "modele": null}',
                                          encoding="utf-8")
    (reprise / f"{bon}_conversation.json").write_text("{pas du json", encoding="utf-8")
    assert [r["id"] for r in session.lister_runs(tmp_path)] == [bon]
    # conversation illisible : reconstituée depuis le cas et l'état, sans appel au LLM
    bulles = session.conversation(bon, tmp_path)
    assert bulles[0]["texte"] == "Cas prêt : drone_s2_provisoire"
    assert bulles[-1]["vue"]["en_pause"] and bulles[-1]["run_id"] == bon


def test_conversation_enregistree_et_avancee_ailleurs(tmp_path):
    run_id = session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path)
    vue = session.lire(run_id, tmp_path)
    session.enregistrer_conversation(run_id, [{"role": "user", "texte": "Cas prêt : drone_s2_provisoire"},
                                              {"role": "assistant", "texte": "", "run_id": run_id, "vue": vue}],
                                     tmp_path)
    assert len(session.conversation(run_id, tmp_path)) == 2   # à jour : relue telle quelle
    session.decider(run_id, "accord", sortie=tmp_path)   # décision en ligne de commande, hors de l'interface
    bulles = session.conversation(run_id, tmp_path)
    assert len(bulles) == 3 and bulles[-1]["vue"]["statut"] == "exporte"
    assert "hors de cette conversation" in bulles[-1]["texte"]


def test_supprimer_une_analyse(tmp_path):
    garde = session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path)
    run_id = session.lancer({"scenario": "S2", "besoin": "Drone", "exigences_fournies": ["Le système doit voler."]},
                            "faux", sortie=tmp_path)
    session.decider(run_id, "accord", sortie=tmp_path)
    assert any((tmp_path / run_id).iterdir())   # fichiers de l'export
    (tmp_path / run_id / "sauvegarde_projet_20261016").mkdir()   # sauvegarde d'un import direct : gardée
    gardes = session.supprimer(run_id, tmp_path)
    assert gardes == [str(tmp_path / run_id / "sauvegarde_projet_20261016")]
    assert [p.name for p in (tmp_path / run_id).iterdir()] == ["sauvegarde_projet_20261016"]
    assert sorted(p.name for p in (tmp_path / "reprise").iterdir()) == [f"{garde}.json"]
    assert session.etat_run(run_id, tmp_path) == "inconnu"
    assert [r["id"] for r in session.lister_runs(tmp_path)] == [garde]
    assert session.etat_run(garde, tmp_path) == "en_pause"
    with pytest.raises(ValueError):
        session.supprimer("../reprise", tmp_path)


def test_jour_lisible():
    import datetime
    jour = datetime.date(2026, 10, 16)
    assert session.jour_lisible(datetime.datetime(2026, 10, 16, 9, 0), jour) == "Aujourd'hui"
    assert session.jour_lisible(datetime.datetime(2026, 10, 15, 23, 0), jour) == "Hier"
    assert session.jour_lisible(datetime.datetime(2026, 10, 2, 8, 0), jour) == "02/10/2026"


def test_ouvrir_une_analyse_depuis_l_historique(tmp_path, monkeypatch):
    """Clic dans l'historique : la conversation, la proposition et ses boutons reviennent sans rappeler les
    agents ; la proposition en pause reste décidable ; une analyse se supprime après confirmation."""
    from streamlit.testing.v1 import AppTest
    at = _app(tmp_path, monkeypatch)
    at.chat_input[0].set_value("Drone.\n- Le système doit voler.\n- Le système doit filmer.").run()
    en_pause = at.session_state["run_id"]
    at.button(key="nouvelle").click().run()
    at.chat_input[0].set_value("Drone de nuit.\n- Le système doit voler.").run()
    at.chat_input[0].set_value("ok").run()
    exporte = at.session_state["run_id"]
    assert exporte != en_pause and (tmp_path / "reprise" / f"{exporte}_conversation.json").is_file()

    llm = session._llm

    def interdit(*a, **k):
        raise AssertionError("aucun agent ne doit être rappelé en ouvrant une analyse")
    monkeypatch.setattr(session, "_llm", interdit)
    autre = AppTest.from_file("../interface/app.py", default_timeout=60).run()   # autre onglet, session neuve
    assert not autre.exception
    assert _cles(autre, "historique-") == [f"historique-{exporte}", f"historique-{en_pause}"]
    assert any(c.value == "Aujourd'hui" for c in autre.sidebar.caption)
    autre.button(key=f"historique-{en_pause}").click().run()
    assert not autre.exception
    assert autre.session_state["run_id"] == en_pause and autre.query_params["run"] == [en_pause]
    textes = [m.markdown[0].value for m in autre.chat_message if m.markdown]
    assert any("Le système doit filmer." in t for t in textes) and any("scénario S2" in t for t in textes)
    assert _cles(autre, "valider-")   # proposition toujours décidable
    autre.button(key=f"historique-{exporte}").click().run()
    assert not autre.exception
    assert any("exporté" in s.value for s in autre.success) and not _cles(autre, "valider-")
    assert any(b.key.startswith("dl-") for b in autre.get("download_button"))   # fichiers produits

    monkeypatch.setattr(session, "_llm", llm)
    autre.button(key=f"historique-{en_pause}").click().run()
    autre.button(key=_cles(autre, "valider-")[0]).click().run()
    assert not autre.exception and session.lire(en_pause)["statut"] == "exporte"

    autre.button(key=f"supprimer-{en_pause}").click().run()
    assert session.etat_run(en_pause) == "termine"   # rien d'effacé avant la confirmation
    autre.button(key=f"confirmer-{en_pause}").click().run()
    assert not autre.exception
    assert session.etat_run(en_pause) == "inconnu" and "run_id" not in autre.session_state
    assert _cles(autre, "historique-") == [f"historique-{exporte}"]

    # corbeille de la liste : suppression sans ouvrir l'analyse, toujours après confirmation
    autre.button(key=f"corbeille-{exporte}").click().run()
    assert session.etat_run(exporte) == "termine"
    autre.button(key=f"annuler-{exporte}").click().run()
    assert session.etat_run(exporte) == "termine"
    assert not session.preference("suppression_sans_confirmation")
    autre.button(key=f"corbeille-{exporte}").click().run()
    autre.checkbox(key=f"plus-afficher-{exporte}").check().run()
    autre.button(key=f"confirmer-{exporte}").click().run()
    assert not autre.exception and session.etat_run(exporte) == "inconnu"
    assert not _cles(autre, "historique-")
    assert session.preference("suppression_sans_confirmation")   # « Ne plus afficher ce message » retenu


def test_corbeille_sans_confirmation_apres_ne_plus_afficher(tmp_path, monkeypatch):
    """Préférence « Ne plus afficher ce message » : un clic sur la corbeille supprime directement."""
    at = _app(tmp_path, monkeypatch)
    at.chat_input[0].set_value("Drone.\n- Le système doit voler.").run()
    run_id = at.session_state["run_id"]
    session.regler_preference("suppression_sans_confirmation", True)
    at.button(key=f"corbeille-{run_id}").click().run()
    assert not at.exception and session.etat_run(run_id) == "inconnu" and "run_id" not in at.session_state


# Finitions relevées au tournage des vidéos (25/10) : rien d'anglais ni de bizarre pour un ingénieur système


def test_historique_analyse_ouverte_en_evidence_sans_info_bulle(tmp_path, monkeypatch):
    """L'analyse ouverte est le seul bouton primary (mis en évidence par style.css), avec une icône ; aucune
    info-bulle (elle restait affichée après le clic) : le détail est dans « Cette analyse ». Statut insécable."""
    at = _app(tmp_path, monkeypatch)
    at.chat_input[0].set_value("Drone.\n- Le système doit voler.").run()
    premier = at.session_state["run_id"]
    at.button(key="nouvelle").click().run()
    at.chat_input[0].set_value("Drone de nuit.\n- Le système doit voler.").run()
    courant = at.session_state["run_id"]
    boutons = {b.key: b for b in at.button if b.key and b.key.startswith("historique-")}
    assert boutons[f"historique-{courant}"].proto.type == "primary" and boutons[f"historique-{courant}"].proto.icon
    assert boutons[f"historique-{premier}"].proto.type == "secondary"
    assert not any(b.proto.help for b in boutons.values())
    assert boutons[f"historique-{courant}"].label == "Drone de nuit · en pause"
    assert any(c.value.startswith("Scénario S2 · en pause · ") for c in at.sidebar.caption)
    css = (session.RACINE / "interface" / "style.css").read_text(encoding="utf-8")
    assert '[data-testid="InputInstructions"] { display: none; }' in css   # « Press Enter to apply » masqué


def test_textes_anglais_de_la_saisie_traduits_et_etapes_insecables(tmp_path, monkeypatch):
    """Info-bulle du trombone et libellés de la zone de saisie traduits par le script de la page ; étapes de la clé
    API sans guillemet seul en début de ligne."""
    monkeypatch.setattr("interface.cle_api.configuree", lambda nom="MISTRAL_API_KEY": False)
    at = _app(tmp_path, monkeypatch)
    scripts = [h.proto.body for h in at.get("html") if h.proto.unsafe_allow_javascript]
    assert any("Upload or drag and drop files" in s and "Joindre un document" in s for s in scripts)
    etapes = next(m.value for m in at.markdown if "Create API key" in m.value)   # Gemini, proposé en premier
    assert "« Create API key »" in etapes and " »" not in etapes


def test_accords_insecables_et_prompts_recolles():
    assert [session.accord(n, "exigence") for n in (0, 1, 5)] == ["0 exigence", "1 exigence", "5 exigences"]
    assert session.resumer({"scenario": "S2", "exigences_fournies": ["a"]}) == "1 exigence, scénario S2"
    assert session.insecables("« API Keys » : ok") == "« API Keys » : ok"
    from orchestration import prompts
    affiche = session.recoller(prompts.CONSIGNE_NIVEAUX)
    assert "une exigence non fonctionnelle (qualité" in affiche   # « exigence » n'est plus seul en fin de ligne
    assert "\n- des sous-fonctions" in affiche and "\nRègle ARCADIA" in affiche   # listes et phrases gardées
    assert "une exigence\nnon fonctionnelle" in prompts.CONSIGNE_NIVEAUX   # texte envoyé au LLM inchangé
    assert '{\n  "titre": str,' in session.recoller(prompts.SYSTEME_SA)   # schéma JSON intact


def test_avis_mode_demonstration_quand_le_faux_llm_rejoue_un_autre_sujet(tmp_path):
    from orchestration.run import REPONSES, avis_demonstration
    definitions = session.DEFINITIONS
    assert avis_demonstration(definitions / "ife_s1.json", REPONSES / "ife_s1.json") is None
    assert avis_demonstration(definitions / "drone_s2_provisoire.json", REPONSES / "drone_s2.json") is None
    assert avis_demonstration("cas.json", REPONSES / "scenarios" / "s2_valide.json") is None   # --reponses
    avis = avis_demonstration(definitions / "drone_s1_tuteur.json", REPONSES / "ife_s1.json")
    assert avis.startswith("Mode démonstration") and "ife_s1" in avis
    run_id = session.lancer("drone_s1_tuteur", "faux", sortie=tmp_path)   # munition téléopérée, réponses IFE
    assert session.avis_demonstration(run_id, tmp_path) == avis
    assert session.avis_demonstration(session.lancer("ife_s1", "faux", sortie=tmp_path), tmp_path) is None


def test_limite_du_fournisseur_expliquee(tmp_path, monkeypatch):
    """Une erreur 429 de Mistral s'affiche avec le message clair de erreur_api, pas le JSON brut."""
    from streamlit.testing.v1 import AppTest

    class Limite(Exception):
        status_code = 429

    def lancer(*a, **k):
        raise Limite("Error code: 429 - {'message': 'Rate limit exceeded'}")
    monkeypatch.chdir(pathlib.Path(__file__).resolve().parent.parent)
    monkeypatch.setattr(session, "SORTIE", tmp_path)
    monkeypatch.setattr(session, "lancer", lancer)
    at = AppTest.from_file("../interface/app.py", default_timeout=60).run()
    at.selectbox(key="llm").set_value("faux").run()
    at.chat_input[0].set_value("Un drone qui inspecte les ponts").run()
    textes = " ".join(m.markdown[0].value for m in at.chat_message if m.markdown)
    assert "limite de débit ou quota du fournisseur atteint (429)" in textes and "Rate limit" not in textes


def _boutons_export(tmp_path, journal):
    """Boutons de téléchargement d'un export : visibles, et rangés dans « Autres fichiers »."""
    from streamlit.testing.v1 import AppTest
    copie = tmp_path / "projet_1"
    copie.mkdir(parents=True)
    fichiers = [tmp_path / n for n in ("etat_approuve.json", "specification.md", "specification.docx",
                                       "architecture_sa.png")] + [copie / "projet_1.aird"]
    for f in fichiers:
        f.write_bytes(b"x")

    def page(fichiers, journal):
        import sys
        sys.path.insert(0, ".")
        from interface import app
        app.afficher_telechargements({"fichiers": fichiers, "journal": journal}, "b")

    at = AppTest.from_function(page, args=([str(f) for f in fichiers], journal), default_timeout=60).run()
    assert not at.exception
    tous = [b.label for b in at.get("download_button")]
    ranges = [b.label for b in at.expander[0].get("download_button")]
    return [b for b in tous if b not in ranges], ranges


def test_telechargements_hierarchises(tmp_path, monkeypatch):
    monkeypatch.chdir(pathlib.Path(__file__).resolve().parent.parent)
    journal = ["SF5 : importé dans Capella (projet_1), validation Capella : 0 erreur"]
    visibles, ranges = _boutons_export(tmp_path, journal)
    assert visibles == ["Télécharger la spécification (Word)"]
    assert "Télécharger la copie Capella (.zip)" in ranges and "Télécharger etat_approuve.json" in ranges
    visibles, _ = _boutons_export(tmp_path / "sans_import", [])
    assert visibles == ["Télécharger la copie Capella (.zip)", "Télécharger la spécification (Word)"]


def test_interface_joignable_depuis_ce_poste_seulement():
    """Audit du 08/11 : Streamlit écoute par défaut sur toutes les interfaces réseau ; un autre poste aurait pu
    utiliser la clé API, lire ou supprimer les analyses. Configuration et lanceurs limitent l'écoute au poste."""
    import tomllib
    racine = pathlib.Path(__file__).resolve().parent.parent
    config = tomllib.loads((racine / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert config["server"]["address"] == "localhost"
    for lanceur in ("Lancer Agentic MBSE.bat", "Lancer Agentic MBSE.command"):
        assert "--server.address localhost" in (racine / lanceur).read_text(encoding="utf-8")


def test_identifiant_de_l_adresse_jamais_un_chemin(tmp_path):
    """?run= vient de l'adresse : un identifiant qui sortirait de sorties/reprise est ignoré."""
    (tmp_path / "secret.json").write_text("{}", encoding="utf-8")
    (tmp_path / "reprise").mkdir()
    assert session.etat_run("../secret", tmp_path) == "inconnu"
    with pytest.raises(ValueError):
        session.lire("../secret", tmp_path)


def test_preferences_abimees_et_confirmation_reactivable(tmp_path, monkeypatch):
    """Un fichier de préférences abîmé ne bloque rien ; « Ne plus afficher ce message » se défait dans les réglages."""
    from streamlit.testing.v1 import AppTest
    (tmp_path / "preferences_interface.json").write_text("[1, 2]", encoding="utf-8")
    assert not session.preference("suppression_sans_confirmation", tmp_path)
    session.regler_preference("suppression_sans_confirmation", True, tmp_path)
    assert session.preference("suppression_sans_confirmation", tmp_path)
    monkeypatch.chdir(pathlib.Path(__file__).resolve().parent.parent)
    monkeypatch.setattr(session, "SORTIE", tmp_path)
    at = AppTest.from_file("../interface/app.py", default_timeout=60).run()
    at.sidebar.button(key="reactiver_confirmation").click().run()
    assert not at.exception and not session.preference("suppression_sans_confirmation", tmp_path)
    assert not any(b.key == "reactiver_confirmation" for b in at.sidebar.button)


def test_corrections_automatiques_comptees_comme_des_relances():
    """Audit du 08/11 : « 9 tours de correction » s'affichait pour 6 relances automatiques et 1 refus. Seuls les
    contrôles suivis d'une relance d'agent comptent ; le dernier contrôle d'un cycle et les refus non."""
    cycle_epuise = ["SF3 : 2 anomalie(s)", "SF2 : agent SA", "SF2 : agent Exigences",
                    "SF3 : 1 anomalie(s)", "SF3 : réparé automatiquement : x", "SF2 : agent Exigences",
                    "SF3 : 1 anomalie(s)", "SF2 : agent Exigences", "SF3 : 1 anomalie(s)"]
    journal = ["SF1 : scénario S2, 3 exigences", "SF2 : agent SA", "SF2 : agent Exigences", *cycle_epuise,
               "SF4 : refus Ajoute X", "SF2 : agent SA", "SF2 : agent Exigences", *cycle_epuise]
    assert session.corrections_automatiques(journal) == 6
    assert session.corrections_automatiques(["SF2 : agent SA", "SF3 : 0 anomalie(s), 2 préexistante(s)",
                                             "SF4 : accord"]) == 0
    assert session.corrections_automatiques(["SF3 : 1 anomalie(s)", "SF4 : accord"]) == 0
