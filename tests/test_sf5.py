import hashlib
import json
import pathlib
import pytest
from langgraph.types import Command
from orchestration.faux_llm import REPONSES, depuis_fichier
from orchestration.graphe import construire_graphe
from sf3.etat import EtatSRD, Fonction
from sf5.export_capella import copier_modele, exporter, relire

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


# Étape 3 : la copie exportée peut-elle se rouvrir dans Capella ? (sf5/verification.py)
def _copie_a_abimer(export_drone, tmp_path) -> pathlib.Path:
    import shutil
    rap, _ = export_drone
    src = pathlib.Path(rap.modele).parent
    shutil.copytree(src, tmp_path / "copie")
    return tmp_path / "copie" / pathlib.Path(rap.modele).name


def test_copie_exportee_verifiee(export_drone):
    from sf5.verification import verifier
    rap, _ = export_drone
    assert verifier(rap.modele, VIDE) == []


@pytest.mark.parametrize("abimer, attendu", [
    (lambda c: c.replace(' target="#', ' target="#inconnu #', 1), "élément inexistant #inconnu"),
    (lambda c: c.replace('xmlns:CapellaRequirements=', 'xmlns:AutrePrefixe=', 1), "préfixe « CapellaRequirements »"),
    (lambda c: c[:-40], "XML mal formé"),
])
def test_defauts_de_copie_detectes(export_drone, tmp_path, abimer, attendu):
    """Chaque défaut qui empêcherait Capella de rouvrir la copie est signalé."""
    from sf5.verification import verifier
    aird = _copie_a_abimer(export_drone, tmp_path)
    capella = aird.with_suffix(".capella")
    capella.write_text(abimer(capella.read_text(encoding="utf-8")), encoding="utf-8")
    assert any(attendu in p for p in verifier(aird)), verifier(aird)


def test_viewpoint_exigences_manquant_et_couche_la_ajoutee(export_drone, tmp_path):
    from sf5.verification import verifier
    aird = _copie_a_abimer(export_drone, tmp_path)
    afm = aird.with_suffix(".afm")
    afm.write_text(afm.read_text(encoding="utf-8").replace("org.polarsys.capella.vp.requirements", "autre"), encoding="utf-8")
    capella = aird.with_suffix(".capella")
    texte = capella.read_text(encoding="utf-8")
    capella.write_text(texte.replace('xsi:type="org.polarsys.capella.core.data.la:',
                                     'xsi:type="org.polarsys.capella.core.data.la:', 1).replace(
        "</ownedFunctions>", '<ownedFunctions xsi:type="org.polarsys.capella.core.data.la:LogicalFunction" '
        'id="ajout-la" name="Intrus"/></ownedFunctions>', 1), encoding="utf-8")
    problemes = verifier(aird, VIDE)
    assert any("viewpoint org.polarsys.capella.vp.requirements" in p for p in problemes)
    assert any("éléments LA ou PA" in p for p in problemes)


def test_copie_nom_de_projet_unique(export_drone):
    """Chaque copie porte un nom de projet distinct pour pouvoir être importée dans Capella à côté des autres."""
    rap, _ = export_drone
    projet = (pathlib.Path(rap.modele).parent / ".project").read_text(encoding="utf-8")
    assert "<name>empty</name>" not in projet and "<name>vide_" in projet
    assert "<name>empty</name>" in (VIDE.parent / ".project").read_text(encoding="utf-8")   # original intact


def test_projet_absent_detecte(export_drone, tmp_path):
    from sf5.verification import verifier
    aird = _copie_a_abimer(export_drone, tmp_path)
    (aird.parent / ".project").unlink()
    assert any("pas de fichier .project" in p for p in verifier(aird))


def test_vue_hors_capella_public_retiree(export_drone):
    """Le modèle vide référence le plugin Thales « Diagram Styler », absent du Capella public : Capella refuse
    alors d'ouvrir le modèle (« Some extensions are missing »). La copie ne doit plus le référencer."""
    from sf5.verification import verifier
    rap, _ = export_drone
    aird = pathlib.Path(rap.modele).read_text(encoding="utf-8")
    assert "diagramstyler" not in aird
    assert "_1ripwEhgEe2YzOKfCD79vw" not in aird   # uid de la vue retirée, aussi ôté de selectedViews
    assert "diagramstyler" in VIDE.read_text(encoding="utf-8")   # original intact
    assert any("com.thalesgroup.mde.capella.diagramstyler" in p for p in verifier(VIDE))


def test_vue_selectionnee_inexistante_detectee(export_drone, tmp_path):
    """Une vue listée dans selectedViews sans ownedViews correspondante fait échouer la migration Capella
    (IllegalValueException: Value 'null' is not legal)."""
    from sf5.verification import verifier
    aird = _copie_a_abimer(export_drone, tmp_path)
    texte = aird.read_text(encoding="utf-8")
    aird.write_text(texte.replace('selectedViews="', 'selectedViews="_vue_absente ', 1), encoding="utf-8")
    assert any("_vue_absente" in p for p in verifier(aird))
