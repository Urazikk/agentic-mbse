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
    # bloquant (15/10) : en traçabilité, l'ingénieur pouvait valider et Capella rejetait la copie (DCOM_20)
    assert [(a.element, a.niveau) for a in anos] == [("EXC-002", "structure")] and "FCT-001" in anos[0].message
    assert "FCT-002 Mesurer" in anos[0].message   # sous-fonction candidate proposée à l'agent


def test_echange_rebranche_sur_unique_sous_fonction():
    from sf3.reparation import reparer
    d = ETAT.model_dump(mode="json")
    notes = reparer(d)
    assert d["echanges"][1]["source_fct"] == "FCT-002" and any("rebranchée" in n for n in notes)
    assert not [a for a in controler(EtatSRD.model_validate(d)).anomalies if a.code == "ECHANGE_FONCTION_MERE"]


def test_echange_sur_mere_a_plusieurs_feuilles_laisse_a_l_agent():
    from sf3.reparation import reparer
    d = ETAT.model_dump(mode="json")
    d["fonctions"].append({"id": "FCT-005", "nom": "Horodater", "parent": "FCT-001"})
    reparer(d)
    assert d["echanges"][1]["source_fct"] == "FCT-001"   # ambigu : pas de choix à la place de l'agent
    anos = [a for a in controler(EtatSRD.model_validate(d)).anomalies if a.code == "ECHANGE_FONCTION_MERE"]
    assert "FCT-002 Mesurer, FCT-005 Horodater" in anos[0].message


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


def test_echange_importe_sur_mere_reste_en_tracabilite():
    """S3 : l'agent a décomposé l'extrémité d'un échange importé ; pas d'échec du run pour autant (IFE S3)."""
    etat = ETAT.model_copy(deep=True)
    etat.echanges[1].source = "import"
    anos = [a for a in controler(etat).anomalies if a.code == "ECHANGE_FONCTION_MERE"]
    assert [(a.element, a.niveau) for a in anos] == [("EXC-002", "tracabilite")]
