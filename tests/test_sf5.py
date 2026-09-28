import hashlib
import json
import pathlib
import pytest
from langgraph.types import Command
from orchestration.faux_llm import REPONSES, depuis_fichier
from orchestration.graphe import construire_graphe
from sf3.etat import EtatSRD, Fonction
from sf5.export_capella import copier_modele, exporter, exporter_en_place, relire

pytest.importorskip("capellambse")
VIDE = pathlib.Path("cas/modeles/vide/empty.aird")
DRONE = json.loads((REPONSES / "drone_s2.json").read_text(encoding="utf-8"))


def etat_drone() -> EtatSRD:
    return EtatSRD.model_validate({"scenario": "S2", "besoin": "drone", **DRONE["SA"][0], **DRONE["EXIGENCES"][1]})


def empreinte(dossier: pathlib.Path) -> str:
    h = hashlib.md5()
    for f in sorted(dossier.iterdir()):
        h.update(f.name.encode()); h.update(f.read_bytes())
    return h.hexdigest()


@pytest.fixture(scope="module")
def export_drone(tmp_path_factory):
    avant = empreinte(VIDE.parent)
    rap = exporter(etat_drone(), VIDE, tmp_path_factory.mktemp("export"))
    return rap, avant


def test_export_relu_sans_erreur(export_drone):
    rap, _ = export_drone
    assert rap.ok, rap.erreurs
    assert rap.crees == 9 + 6 + 2 + 2 + 5 and rap.repris == 0


def test_original_intact(export_drone):
    _, avant = export_drone
    assert empreinte(VIDE.parent) == avant


def test_xml_valide_et_viewpoint_exigences(export_drone):
    rap, _ = export_drone
    copie = pathlib.Path(rap.modele)
    capella = copie.with_suffix(".capella").read_text(encoding="utf-8")
    assert '"ns0:' not in capella   # xsi:type invalide produit par capellambse sur certains append
    assert capella.count('xsi:type="org.polarsys.capella.core.data.ctx:SystemFunction"') == 1 + 9
    assert "org.polarsys.capella.vp.requirements" in copie.with_suffix(".afm").read_text(encoding="utf-8")


def test_relire_detecte_mauvaise_couche(export_drone):
    import capellambse
    rap, _ = export_drone
    m = capellambse.MelodyModel(rap.modele)
    fonction_la = m.la.root_function.uuid
    erreurs = relire(EtatSRD(scenario="S2"), pathlib.Path(rap.modele), {"FCT-001": fonction_la})
    assert erreurs and "au lieu de la SA" in erreurs[0]


def test_reprise_s3_sans_doublon(export_drone, tmp_path):
    rap, _ = export_drone
    srd = etat_drone()
    for e in [*srd.capacites, *srd.fonctions, *srd.echanges, *srd.chaines, *srd.exigences]:
        e.uuid_capella = rap.uuids[e.id]
    rap2 = exporter(srd, rap.modele, tmp_path)
    assert rap2.ok and rap2.crees == 0 and rap2.repris == rap.crees
    capella = pathlib.Path(rap2.modele).with_suffix(".capella").read_text(encoding="utf-8")
    assert capella.count("CapellaIncomingRelation") == len(srd.liens)


def test_reprise_complete_capacite_et_chaine(export_drone, tmp_path):
    rap, _ = export_drone
    srd = etat_drone()
    for e in [*srd.capacites, *srd.fonctions, *srd.echanges, *srd.chaines, *srd.exigences]:
        e.uuid_capella = rap.uuids[e.id]
    srd.fonctions.append(Fonction(id="FCT-010", nom="Enregistrer la mission"))
    srd.capacites[0].fonctions.append("FCT-010")
    srd.chaines[0].fonctions.append("FCT-010")
    rap2 = exporter(srd, rap.modele, tmp_path)
    assert rap2.ok, rap2.erreurs
    assert rap2.crees == 1


def test_copie_refusee_dans_l_original(tmp_path):
    projet = tmp_path / "projet"
    projet.mkdir()
    (projet / "m.aird").write_text("", encoding="utf-8")
    with pytest.raises(ValueError):
        copier_modele(projet / "m.aird", projet)


def test_graphe_avec_export_capella(tmp_path):
    g = construire_graphe(depuis_fichier(REPONSES / "drone_s2.json"), tmp_path / "sortie", modele=VIDE)
    config = {"configurable": {"thread_id": "t"}}
    g.invoke({"cas": {"scenario": "S2", "besoin": "drone", "exigences_fournies": ["x"]}}, config)
    res = g.invoke(Command(resume={"verdict": "accord"}), config)
    assert res["statut"] == "exporte"
    assert any(f.endswith("empty.aird") for f in res["fichiers"])
    etat = json.loads((tmp_path / "sortie" / "etat_approuve.json").read_text(encoding="utf-8"))
    assert all(f["uuid_capella"] for f in etat["fonctions"] + etat["exigences"])


def etat_avec_contraintes() -> EtatSRD:
    e = etat_drone()
    fct = next(f.id for f in e.fonctions if f.allouee_a == "Systeme")
    contraintes = [
        {"id": "CTR-001", "nom": "Fiabilité", "texte": "Taux de panne < 1e-5 par heure.", "origine": "REQ-001",
         "elements": ["Systeme"]},
        {"id": "CTR-002", "nom": "Délai", "texte": "Réponse en moins de 2 s.", "elements": [fct, e.capacites[0].id]}]
    return EtatSRD.model_validate({**e.model_dump(), "contraintes": contraintes})


def test_contraintes_ecrites_et_relues(tmp_path):
    import capellambse
    rap = exporter(etat_avec_contraintes(), VIDE, tmp_path)
    assert rap.ok, rap.erreurs
    m = capellambse.MelodyModel(rap.modele)
    ct = m.by_uuid(rap.uuids["CTR-001"])
    assert ct.name == "Fiabilité" and "1e-5" in ct.description
    assert [e.uuid for e in ct.constrained_elements] == [m.sa.root_component.uuid]
    assert len(m.by_uuid(rap.uuids["CTR-002"]).constrained_elements) == 2


def test_import_direct_sauvegarde_puis_ecrit(tmp_path):
    import shutil
    projet = tmp_path / "ingenieur" / "vide"
    shutil.copytree(VIDE.parent, projet)
    avant = empreinte(projet)
    rap = exporter_en_place(etat_avec_contraintes(), projet / VIDE.name, tmp_path / "sortie")
    assert rap.ok, rap.erreurs
    assert pathlib.Path(rap.modele) == (projet / VIDE.name).resolve()
    assert empreinte(projet) != avant and empreinte(pathlib.Path(rap.sauvegarde)) == avant


def test_import_direct_refuse_sur_modele_du_depot(tmp_path):
    with pytest.raises(ValueError, match="référence du dépôt"):
        exporter_en_place(etat_drone(), VIDE, tmp_path)


def test_graphe_import_direct(tmp_path):
    import shutil
    projet = tmp_path / "ingenieur" / "vide"
    shutil.copytree(VIDE.parent, projet)
    g = construire_graphe(depuis_fichier(REPONSES / "drone_s2.json"), tmp_path / "sortie",
                          modele=projet / VIDE.name, en_place=True)
    config = {"configurable": {"thread_id": "t"}}
    avant = empreinte(projet)
    g.invoke({"cas": {"scenario": "S2", "besoin": "drone", "exigences_fournies": ["x"]}}, config)
    assert empreinte(projet) == avant and not (tmp_path / "sortie").exists()   # rien sans accord
    res = g.invoke(Command(resume={"verdict": "accord"}), config)
    assert res["statut"] == "exporte"
    assert len(list((tmp_path / "sortie").glob("sauvegarde_vide_*"))) == 1
    assert any("import direct" in l for l in res["journal"])
