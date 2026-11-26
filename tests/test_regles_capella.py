"""Règles relevées par la validation Capella 7.0.1 sur un vrai run S1 (29/09) : allocation et échanges des
fonctions feuilles seulement, rapport de validation en encodage Windows."""
import pathlib
import pytest
from sf3.controles import controler
from sf3.etat import Echange, EtatSRD, Fonction

ETAT = EtatSRD(scenario="S1", fonctions=[
    Fonction(id="FCT-001", nom="Acquérir des données"),
    Fonction(id="FCT-002", nom="Mesurer", parent="FCT-001"),
    Fonction(id="FCT-003", nom="Traiter les données"),
    Fonction(id="FCT-004", nom="Consulter", allouee_a="Opérateur")],
    echanges=[Echange(id="EXC-001", nom="Mesures", source_fct="FCT-002", cible_fct="FCT-003"),
              Echange(id="EXC-002", nom="Données", source_fct="FCT-001", cible_fct="FCT-004")])


def test_echange_vers_fonction_mere_signale():
    anos = [a for a in controler(ETAT).anomalies if a.code == "ECHANGE_FONCTION_MERE"]
    assert [(a.element, a.niveau) for a in anos] == [("EXC-002", "tracabilite")] and "FCT-001" in anos[0].message
    # l'agent reçoit l'extrémité à changer et les feuilles candidates (15/10 : sans elles, jamais corrigé)
    assert "remplace source_fct par" in anos[0].message and "FCT-002 « Mesurer »" in anos[0].message


def test_seules_les_feuilles_sont_allouees(tmp_path):
    pytest.importorskip("capellambse")
    import capellambse
    from sf5.export_capella import exporter
    rap = exporter(ETAT, "cas/modeles/vide/empty.aird", tmp_path)
    m = capellambse.MelodyModel(rap.modele)
    systeme = {f.uuid for f in m.sa.root_component.allocated_functions}
    assert rap.uuids["FCT-001"] not in systeme
    assert {rap.uuids["FCT-002"], rap.uuids["FCT-003"]} <= systeme


def test_rapport_validation_en_cp1252(tmp_path):
    from sf5.import_capella import lire_validation
    rapport = tmp_path / "validation-results.html"
    rapport.write_bytes("<table><tr><td>Erreur sur Acquérir des données</td><td>Error</td><td>DWF_DC_09</td></tr>"
                        "</table>".encode("cp1252"))
    assert lire_validation(rapport)[0] == ["DWF_DC_09 : Erreur sur Acquérir des données"]


def test_echanges_homonymes_ports_distincts(tmp_path):
    """Règle Capella I_19 : deux échanges « Position » depuis la même fonction ne donnent pas deux ports homonymes."""
    pytest.importorskip("capellambse")
    import capellambse
    from sf5.export_capella import exporter
    etat = ETAT.model_copy(update={"echanges": [
        Echange(id="EXC-001", nom="Position", source_fct="FCT-002", cible_fct="FCT-003"),
        Echange(id="EXC-002", nom="Position", source_fct="FCT-002", cible_fct="FCT-004")]})
    rap = exporter(etat, "cas/modeles/vide/empty.aird", tmp_path)
    ports = [p.name for p in capellambse.MelodyModel(rap.modele).by_uuid(rap.uuids["FCT-002"]).outputs]
    assert ports == ["out Position", "out Position (EXC-002)"]


def test_elements_homonymes_suffixes_de_leur_identifiant(tmp_path):
    """Règle Capella I_19, recette du 22/11 (S3 sur IFE) : sept échanges homonymes (« Audio Signal » x3...) ajoutés
    sous la fonction racine. Un élément ajouté qui porte le nom d'un frère, nouveau ou déjà dans le modèle (S3), est
    suffixé de son identifiant : fonctions, échanges, capacités et chaînes."""
    pytest.importorskip("capellambse")
    import capellambse
    from sf3.etat import Capacite, Chaine
    from sf5.export_capella import exporter
    etat = ETAT.model_copy(update={
        "fonctions": [*ETAT.fonctions, Fonction(id="FCT-005", nom="Traiter les données")],
        "echanges": [Echange(id="EXC-001", nom="Mesures", source_fct="FCT-002", cible_fct="FCT-003"),
                     Echange(id="EXC-002", nom="Mesures", source_fct="FCT-003", cible_fct="FCT-004")],
        "capacites": [Capacite(id="CAP-001", nom="Surveiller", fonctions=["FCT-003"])],
        "chaines": [Chaine(id="CHN-001", nom="Mesurer et consulter", fonctions=["FCT-002", "FCT-003"],
                           echanges=["EXC-001"], capacite="CAP-001")]})
    rap = exporter(etat, "cas/modeles/vide/empty.aird", tmp_path / "1")
    m = capellambse.MelodyModel(rap.modele)
    assert m.by_uuid(rap.uuids["EXC-002"]).name == "Mesures (EXC-002)"
    assert m.by_uuid(rap.uuids["FCT-005"]).name == "Traiter les données (FCT-005)"
    # même état écrit une seconde fois dans cette copie : les éléments déjà présents comptent comme frères
    rap2 = exporter(etat, rap.modele, tmp_path / "2")
    m2 = capellambse.MelodyModel(rap2.modele)
    assert m2.by_uuid(rap2.uuids["EXC-001"]).name == "Mesures (EXC-001)"
    assert m2.by_uuid(rap2.uuids["CAP-001"]).name == "Surveiller (CAP-001)"
    assert m2.by_uuid(rap2.uuids["CHN-001"]).name == "Mesurer et consulter (CHN-001)"
    for freres in (m2.sa.root_function.exchanges, m2.sa.root_function.functions,
                   m2.sa.capability_pkg.capabilities, m2.sa.root_function.functional_chains):
        noms = [e.name for e in freres]
        assert len(noms) == len(set(noms)), noms
    assert rap.noms == {"EXC-002": "Mesures (EXC-002)", "FCT-005": "Traiter les données (FCT-005)"}
    assert any("I_19" in n and "EXC-002 « Mesures (EXC-002) »" in n for n in rap.notes)


def test_nom_suffixe_repris_dans_l_etat_et_la_specification(tmp_path):
    """Le nom écrit dans Capella (« Mesures (EXC-002) ») est aussi celui de etat_approuve.json et de la
    spécification, réécrite par l'agent documentaire : l'ingénieur retrouve l'élément par son nom."""
    pytest.importorskip("capellambse")
    import json
    from orchestration import noeuds
    from orchestration.faux_llm import FauxLLM
    from sf3.etat import Decision
    etat = ETAT.model_copy(update={
        "echanges": [Echange(id="EXC-001", nom="Mesures", source_fct="FCT-002", cible_fct="FCT-003"),
                     Echange(id="EXC-002", nom="Mesures", source_fct="FCT-003", cible_fct="FCT-004")],
        "decisions": [Decision(iteration=1, verdict="accord")]})
    graphe = {"etat": etat.model_dump(mode="json"), "anomalies": [], "journal": []}
    res = noeuds.export(graphe, tmp_path, modele=pathlib.Path("cas/modeles/vide/empty.aird"))
    assert res["statut"] == "exporte", res["journal"]
    approuve = json.loads((tmp_path / "etat_approuve.json").read_text(encoding="utf-8"))
    assert [x["nom"] for x in approuve["echanges"]] == ["Mesures", "Mesures (EXC-002)"]
    noeuds.agent_documentaire(graphe, FauxLLM(reponses={}), tmp_path)
    assert "Mesures (EXC-002)" in (tmp_path / "specification.md").read_text(encoding="utf-8")
    assert graphe["etat"]["echanges"][1]["nom"] == "Mesures"   # état du graphe (évaluation, benchmark) inchangé


def test_nom_projet_tire_de_la_demande():
    from sf5.export_capella import nom_projet
    assert nom_projet("Drone de surveillance autonome pour l'inspection de lignes électriques", "6122dfdb") \
        == "drone_surveillance_autonome_6122dfdb"
    assert nom_projet("", "abc") == "modele_abc"
    # demande dictée : tournures orales filtrées
    assert nom_projet("Je souhaite qu'on fasse un drone qui inspecte des lignes électriques", "r1") \
        == "drone_inspecte_lignes_r1"
    assert nom_projet("Alors on va faire un système de gestion de parking", "r2") == "gestion_parking_r2"


def test_sujet_projet_prefere_le_titre_de_l_agent_sa():
    from orchestration.noeuds import sujet_projet
    from sf3.etat import Capacite, EtatSRD
    e = EtatSRD(scenario="S1", besoin="Je souhaite qu'on fasse un truc", titre="Drone d'inspection de lignes")
    assert sujet_projet(e) == "Drone d'inspection de lignes"
    assert sujet_projet(EtatSRD(scenario="S3", capacites=[Capacite(id="CAP-001", nom="Inspecter une ligne")])) \
        == "Inspecter une ligne"


def test_copie_renommee_se_recharge(tmp_path):
    """Projet, fichiers et racine du modèle renommés ; le .aird pointe vers les fichiers renommés."""
    pytest.importorskip("capellambse")
    import capellambse
    from sf5.export_capella import exporter
    rap = exporter(ETAT, "cas/modeles/vide/empty.aird", tmp_path, nom="drone_inspection_1", titre="Drone inspection")
    copie = pathlib.Path(rap.modele)
    assert copie == tmp_path / "drone_inspection_1" / "drone_inspection_1.aird" and rap.ok, rap.erreurs
    assert not list(copie.parent.glob("empty.*"))
    aird = copie.read_text(encoding="utf-8")
    assert "empty." not in aird and "drone_inspection_1.capella" in aird and "drone_inspection_1.afm" in aird
    m = capellambse.MelodyModel(str(copie))
    assert m.project.name == m.project.model_root.name == "Drone inspection" and len(m.sa.all_functions) == 1 + 4
