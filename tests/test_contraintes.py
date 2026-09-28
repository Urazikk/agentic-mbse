"""Exigences non fonctionnelles écrites comme Constraints Capella (réponse du tuteur Thales, 28/09)."""
import json
import pathlib
import pytest
from cas.comparateur import comparer
from orchestration.noeuds import specification_markdown
from sf3.controles import charger, controler
from sf3.etat import Contrainte, EtatSRD, Exigence, Fonction, Lien
from sf3.reparation import reparer

VIDE = pathlib.Path("cas/modeles/vide/empty.aird")
BASE = {
    "scenario": "S2",
    "capacites": [{"id": "CAP-001", "nom": "Inspecter", "fonctions": ["FCT-001", "FCT-002"]}],
    "fonctions": [{"id": "FCT-001", "nom": "Déterminer la position"}, {"id": "FCT-002", "nom": "Transmettre la vidéo"}],
    "chaines": [{"id": "CHN-001", "nom": "Inspection", "fonctions": ["FCT-001", "FCT-002"], "capacite": "CAP-001"}],
    "exigences": [
        {"id": "REQ-001", "nom": "Précision", "texte": "Le système doit se localiser à moins de 2 m."},
        {"id": "REQ-002", "nom": "Taux de panne", "texte": "Le taux de panne doit être < 1e-5 par heure de vol.",
         "nature": "non_fonctionnelle"},
        {"id": "REQ-003", "nom": "Disponibilité vidéo", "texte": "La vidéo doit être disponible 99 % du temps & plus.",
         "nature": "non_fonctionnelle"}],
    "liens": [{"exigence": "REQ-001", "fonction": "FCT-001"}],
    "contraintes": [{"exigence": "REQ-002", "element": "Systeme"}, {"exigence": "REQ-003", "element": "FCT-002"},
                    {"exigence": "REQ-003", "element": "CHN-001"}],
}


def etat(**modifs) -> EtatSRD:
    d = json.loads(json.dumps(BASE)) | modifs
    e, r = charger(json.dumps(d))
    assert e, r.pour_agent()
    return e


def codes(e: EtatSRD) -> set[str]:
    return {a.code for a in controler(e).anomalies}


def test_contraintes_valides_sans_anomalie():
    assert controler(etat()).ok


def test_exigence_non_fonctionnelle_non_allouee():
    e = etat(contraintes=[{"exigence": "REQ-002", "element": "Systeme"}])
    r = controler(e)
    assert codes(e) == {"CONTRAINTE_NON_ALLOUEE"} and r.anomalies[0].element == "REQ-003"
    assert "EXIGENCE_ORPHELINE" not in codes(e)   # pas de fonction source attendue pour une contrainte


def test_element_contraint_inconnu_bloquant():
    e = etat(contraintes=BASE["contraintes"] + [{"exigence": "REQ-002", "element": "CAP-009"}])
    assert "REF_INCONNUE" in codes(e) and controler(e).bloquant


def test_contrainte_sur_exigence_fonctionnelle():
    e = etat(contraintes=BASE["contraintes"] + [{"exigence": "REQ-001", "element": "Systeme"}])
    assert codes(e) == {"CONTRAINTE_SUR_FONCTIONNELLE"}


def test_reparation_nature_et_systeme():
    d = json.loads(json.dumps(BASE))
    d["exigences"][1]["nature"] = "Non-fonctionnelle"
    del d["exigences"][2]["nature"]            # déduite : allouée comme contrainte, sans lien
    d["contraintes"][0]["element"] = "Système"
    d["contraintes"][1]["element"] = "FCT-2"
    d["contraintes"][2]["exigence"] = "REQ-3"
    notes = reparer(d)
    assert EtatSRD.model_validate(d) == etat() and len(notes) == 4, notes


def test_contrainte_sur_fonction_compte_comme_lien():
    ref = EtatSRD(scenario="S2", fonctions=[Fonction(id="FCT-001", nom="Transmettre la vidéo")],
                  exigences=[Exigence(id="REQ-003", nom="x", texte="x")],
                  liens=[Lien(exigence="REQ-003", fonction="FCT-001")])
    assert comparer(ref, etat())["liens"]["f1"] == 1.0


def test_specification_separe_les_contraintes():
    spec = specification_markdown(etat())
    fonctionnelles, contraintes = spec.split("## Contraintes (exigences non fonctionnelles)")
    assert "REQ-001" in fonctionnelles and "REQ-002" not in fonctionnelles
    assert "Allouée à : Système" in contraintes and "FCT-002 Transmettre la vidéo, CHN-001 Inspection" in contraintes


@pytest.fixture(scope="module")
def export(tmp_path_factory):
    pytest.importorskip("capellambse")
    from sf5.export_capella import exporter
    return exporter(etat(), VIDE, tmp_path_factory.mktemp("contraintes"))


def test_export_ecrit_des_constraints(export):
    import capellambse
    from capellambse.metamodel import capellacore
    from sf5.export_capella import texte_contrainte
    assert export.ok, export.erreurs
    m = capellambse.MelodyModel(export.modele)
    c2, c3 = m.by_uuid(export.uuids["REQ-002"]), m.by_uuid(export.uuids["REQ-003"])
    assert isinstance(c2, capellacore.Constraint) and c2.name == "REQ-002 Taux de panne"
    assert [e.uuid for e in c2.constrained_elements] == [m.sa.root_component.uuid]
    assert {e.uuid for e in c3.constrained_elements} == {export.uuids["FCT-002"], export.uuids["CHN-001"]}
    assert texte_contrainte(c3) == BASE["exigences"][2]["texte"]
    assert [r.identifier for r in m.search("Requirement")] == ["REQ-001"]   # seules les fonctionnelles
    # règle Capella REQ_Relation_01 : chaque lien exigence -> fonction a un type
    assert [rel.type.long_name for rel in m.search("Requirement")[0].owned_relations] == ["Fonction source"]


def test_extracteur_relit_les_contraintes(export):
    from cas.extracteur import extraire
    relu = extraire(export.modele)
    nf = {r.nom: r for r in relu.exigences if r.nature == "non_fonctionnelle"}
    assert set(nf) == {"Taux de panne", "Disponibilité vidéo"}
    assert nf["Taux de panne"].texte == BASE["exigences"][1]["texte"]
    assert Contrainte(exigence=nf["Taux de panne"].id, element="Systeme") in relu.contraintes
    assert len([c for c in relu.contraintes if c.exigence == nf["Disponibilité vidéo"].id]) == 2


def test_s3_reprise_sans_doublon(export, tmp_path):
    """Réexport d'un état relu (uuid Capella) vers la copie : contraintes reprises, pas recréées."""
    import capellambse
    from cas.extracteur import extraire
    from sf5.export_capella import exporter
    relu = extraire(export.modele)
    rap = exporter(relu, export.modele, tmp_path)
    assert rap.ok, rap.erreurs
    assert rap.crees == 0
    assert len(capellambse.MelodyModel(rap.modele).sa.constraints) == 2
