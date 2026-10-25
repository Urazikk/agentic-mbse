"""SF5 : vues SA disposées par le code : images de la spécification (sf5.images) et diagrammes natifs [SAB] et
[SDFB] écrits dans la copie Capella (sf5.diagrammes_capella, essai). Sans réseau, sur le modèle vide."""
import hashlib
import itertools
import json
import pathlib
import xml.etree.ElementTree as ET
import pytest
from langgraph.types import Command
from orchestration.faux_llm import REPONSES, depuis_fichier
from orchestration.graphe import construire_graphe
from sf3.etat import EtatSRD
from sf5 import diagrammes_capella, documentaire, images
from sf5.disposition import Lien, _coupe, couches, disposer, vue_architecture, vue_chaine
from sf5.export_capella import exporter
from sf5.verification import verifier

VIDE = pathlib.Path("cas/modeles/vide/empty.aird")
CAS = json.loads(pathlib.Path("cas/definitions/drone_s2_provisoire.json").read_text(encoding="utf-8"))
DRONE = json.loads((REPONSES / "drone_s2.json").read_text(encoding="utf-8"))


def etat_drone() -> EtatSRD:
    return EtatSRD.model_validate({"scenario": "S2", "besoin": CAS["besoin"], "titre": "Drone d'inspection",
                                   **DRONE["SA"][0], **DRONE["EXIGENCES"][-1]})


def etat_decompose() -> EtatSRD:
    """Deux niveaux, deux acteurs, une fonction mère : seules les feuilles sont dessinées."""
    srd = etat_drone()
    d = srd.model_dump()
    d["fonctions"].append({"id": "FCT-010", "nom": "Superviser", "allouee_a": "Systeme"})
    for f in d["fonctions"]:
        if f["id"] in ("FCT-007", "FCT-008"):
            f["parent"] = "FCT-010"
    d["fonctions"].append({"id": "FCT-011", "nom": "Recevoir l'alerte", "allouee_a": "Centre de maintenance"})
    d["echanges"].append({"id": "EXC-008", "nom": "Alerte batterie", "source_fct": "FCT-007",
                          "cible_fct": "FCT-011"})
    return EtatSRD.model_validate(d)


def empreinte(dossier: pathlib.Path) -> str:
    h = hashlib.md5()
    for f in sorted(dossier.iterdir()):
        h.update(f.name.encode()); h.update(f.read_bytes())
    return h.hexdigest()


# --- disposition ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("fabrique", [etat_drone, etat_decompose])
def test_disposition_lisible(fabrique):
    """Chaque fonction feuille dans le cadre de son Système ou acteur, aucun chevauchement, ports sur les bords,
    trajets qui ne traversent aucune autre fonction, tout dans la vue."""
    srd = fabrique()
    d = vue_architecture(srd)
    meres = {f.parent for f in srd.fonctions if f.parent}
    assert set(d.boites) == {f.id for f in srd.fonctions if f.id not in meres}
    for c in d.cadres:
        for f in c.fonctions:
            b = d.boites[f]
            assert c.x < b.x and b.x + b.l < c.x + c.l and c.y < b.y and b.y + b.h < c.y + c.h
    for a, b in itertools.combinations([*d.boites.values()], 2):
        assert a.x + a.l <= b.x or b.x + b.l <= a.x or a.y + a.h <= b.y or b.y + b.h <= a.y, (a.id, b.id)
    for a, b in itertools.combinations(d.cadres, 2):
        assert a.x + a.l <= b.x or b.x + b.l <= a.x or a.y + a.h <= b.y or b.y + b.h <= a.y, (a.nom, b.nom)
    for (lien, _), p in d.ports.items():
        b = d.boites[p.fonction]
        cx, cy = p.centre
        assert min(abs(cx - b.x), abs(cx - b.x - b.l), abs(cy - b.y), abs(cy - b.y - b.h)) <= 4, lien
    for x in d.liens:
        trajet = d.trajets[x.id]
        assert trajet[0] == d.ports[(x.id, "out")].centre and trajet[-1] == d.ports[(x.id, "in")].centre
        for p, q in itertools.pairwise(trajet):
            assert not _coupe(d, p, q, (x.source, x.cible)), x.id
        assert all(0 <= px <= d.largeur and 0 <= py <= d.hauteur for px, py in trajet)


def test_acteur_qui_alimente_le_systeme_a_gauche():
    srd = etat_decompose()
    d = vue_architecture(srd)
    cadres = {c.nom: c for c in d.cadres}
    assert cadres["Centre de maintenance"].x > cadres["Système"].x   # ne fait que recevoir : à droite
    assert len(d.cadres) == 3 and cadres["Système"].systeme


def test_couches_avec_cycle():
    liens = [Lien("EXC-001", "a", "F1", "F2"), Lien("EXC-002", "b", "F2", "F3"), Lien("EXC-003", "c", "F3", "F1")]
    assert couches(["F1", "F2", "F3"], liens) == {"F1": 0, "F2": 1, "F3": 2}
    d = disposer([("Système", True, [("F1", "Un"), ("F2", "Deux"), ("F3", "Trois")])], liens)
    assert d.boites["F1"].x < d.boites["F2"].x < d.boites["F3"].x and len(d.trajets) == 3


def test_vue_chaine_limitee_a_la_chaine():
    srd = etat_drone()
    ch = srd.chaines[0]
    d = vue_chaine(srd, ch)
    assert set(d.boites) == set(ch.fonctions) and [x.id for x in d.liens] == ch.echanges


def test_vue_vide_sans_erreur():
    d = vue_architecture(EtatSRD(scenario="S1"))
    assert d.boites == {} and d.largeur > 0 and len(d.cadres) == 1


# --- images de la spécification ------------------------------------------------------------------------------

def test_images_svg_et_png(tmp_path):
    from PIL import Image
    srd = etat_drone()
    vues = images.produire(srd, tmp_path)
    assert [s.name for s, _, _ in vues] == ["architecture_sa.svg", "chaine_CHN-001.svg", "chaine_CHN-002.svg"]
    svg = vues[0][0].read_text(encoding="utf-8")
    textes = [" ".join("".join(t.itertext()).split()) for t in ET.fromstring(svg).iter("{http://www.w3.org/2000/svg}text")]
    noms = {" ".join(t.split()) for t in textes}
    for nom in [f.nom for f in srd.fonctions] + ["Acteur : Opérateur", "Système", "Plan de mission"]:
        assert nom in noms or nom.replace(" ", "") in {n.replace(" ", "") for n in noms}, nom
    for _, png, _ in vues:
        with Image.open(png) as img:
            assert img.format == "PNG" and img.width > 300
    assert images.existantes(srd, tmp_path) == vues


def test_specification_avec_vues(tmp_path):
    from docx import Document
    srd = etat_drone()
    vues = [(s.relative_to(tmp_path).as_posix(), p, legende) for s, p, legende in images.produire(srd, tmp_path)]
    contenu = documentaire.blocs(srd, [], None, "", vues)
    md = documentaire.markdown(contenu)
    assert "### 4.3 Vues de l'architecture" in md and "](diagrammes/architecture_sa.svg)" in md
    documentaire.word(contenu, tmp_path / "spec.docx", titre=contenu[0][2])
    doc = Document(str(tmp_path / "spec.docx"))
    assert len(doc.inline_shapes) == 3
    assert "Chaîne fonctionnelle CHN-001 Inspection" in [p.text for p in doc.paragraphs]
    assert "4.3" not in documentaire.markdown(documentaire.blocs(srd, []))   # sans vues : section absente


def test_export_produit_les_vues_et_le_word_les_montre(tmp_path):
    from docx import Document
    g = construire_graphe(depuis_fichier(REPONSES / "drone_s2.json"), tmp_path)
    config = {"configurable": {"thread_id": "t"}}
    g.invoke({"cas": CAS}, config)
    res = g.invoke(Command(resume={"verdict": "accord", "commentaire": ""}), config)
    assert (tmp_path / "diagrammes" / "architecture_sa.png").is_file()
    assert str(tmp_path / "diagrammes" / "architecture_sa.png") in res["fichiers"]
    assert any("vue(s) en image" in ligne for ligne in res["journal"])
    assert len(Document(str(tmp_path / "specification.docx")).inline_shapes) == 1 + len(etat_drone().chaines)


# --- diagrammes natifs dans la copie Capella ------------------------------------------------------------------

pytest.importorskip("capellambse")


@pytest.fixture(scope="module")
def copie_avec_diagrammes(tmp_path_factory):
    avant = empreinte(VIDE.parent)
    srd = etat_decompose()
    rap = exporter(srd, VIDE, tmp_path_factory.mktemp("diag"), nom="drone_diag", diagrammes=True)
    return srd, rap, avant


def test_desactive_par_defaut(tmp_path, monkeypatch):
    monkeypatch.delenv(diagrammes_capella.ACTIVATION, raising=False)
    rap = exporter(etat_drone(), VIDE, tmp_path)
    assert rap.ok and rap.diagrammes == [] and rap.notes == []
    assert "DSemanticDiagram" not in pathlib.Path(rap.modele).read_text(encoding="utf-8")
    monkeypatch.setenv(diagrammes_capella.ACTIVATION, "1")
    assert diagrammes_capella.actif()


def test_diagrammes_ecrits_dans_la_copie(copie_avec_diagrammes):
    _, rap, avant = copie_avec_diagrammes
    assert rap.ok and rap.diagrammes == list(diagrammes_capella.NOMS), rap.notes
    assert empreinte(VIDE.parent) == avant   # modèle d'origine intact
    aird = pathlib.Path(rap.modele)
    assert verifier(aird, VIDE) == []
    texte = aird.read_text(encoding="utf-8")
    assert texte.startswith('<?xml version="1.0" encoding="UTF-8"?>\n<xmi:XMI ')
    assert texte.count("<diagram:DSemanticDiagram ") == 2
    assert "System%20Architecture%20Blank" in texte and "System%20Data%20Flow%20Blank" in texte


def test_capellambse_relit_et_dessine(copie_avec_diagrammes):
    """Le [SAB] contient le Système, les acteurs, chaque fonction feuille à sa place et chaque échange."""
    import capellambse
    srd, rap, _ = copie_avec_diagrammes
    m = capellambse.MelodyModel(rap.modele)
    sab, sdfb = (next(d for d in m.diagrams if d.name == n) for n in diagrammes_capella.NOMS)
    meres = {f.parent for f in srd.fonctions if f.parent}
    feuilles = {rap.uuids[f.id] for f in srd.fonctions if f.id not in meres}
    echanges = {rap.uuids[x.id] for x in srd.echanges}
    for d in (sab, sdfb):
        uuids = {e.uuid for e in d.nodes}   # éléments sémantiques montrés
        assert feuilles <= uuids and echanges <= uuids, d.name
        assert rap.uuids["FCT-010"] not in uuids   # fonction mère : pas dessinée (non allouée)
        assert "Surveiller la batterie" in d.render("svg")
    cadres = {e.uuid for e in sab.nodes}
    assert m.sa.root_component.representing_parts[0].uuid in cadres
    assert all(a.representing_parts[0].uuid in cadres for a in m.sa.all_components if a.is_actor)
    # la position calculée est reprise : la fonction de l'acteur alimentant le Système est à sa gauche
    boites = {getattr(e, "label", None): e for e in sab.render(None)}
    assert boites["Planifier la mission"].pos.x < boites["Déterminer la position"].pos.x < \
        boites["Recevoir l'alerte"].pos.x


def test_nouvel_export_remplace_les_diagrammes(copie_avec_diagrammes, tmp_path):
    """S3 depuis une copie qui a déjà nos diagrammes : remplacés, pas dupliqués."""
    srd, rap, _ = copie_avec_diagrammes
    for e in [*srd.capacites, *srd.fonctions, *srd.echanges, *srd.chaines, *srd.exigences]:
        e.uuid_capella = rap.uuids[e.id]
    rap2 = exporter(srd, rap.modele, tmp_path, diagrammes=True)
    assert rap2.ok and rap2.diagrammes, rap2.notes
    texte = pathlib.Path(rap2.modele).read_text(encoding="utf-8")
    assert texte.count("<diagram:DSemanticDiagram ") == 2 and texte.count(diagrammes_capella.NOM_SAB) == 1
    assert verifier(rap2.modele) == []


def test_defaut_detecte_aird_rendu_intact(tmp_path, monkeypatch):
    """Un défaut relevé après écriture : le .aird reprend son contenu d'avant, l'export reste valable."""
    monkeypatch.setattr(diagrammes_capella, "controler", lambda aird: ["défaut simulé"])
    srd = etat_drone()
    rap0 = exporter(srd, VIDE, tmp_path / "a", diagrammes=False)
    avant = pathlib.Path(rap0.modele).read_bytes()
    with pytest.raises(ValueError, match="défaut simulé"):
        diagrammes_capella.ajouter(srd, pathlib.Path(rap0.modele), rap0.uuids)
    assert pathlib.Path(rap0.modele).read_bytes() == avant
    rap = exporter(srd, VIDE, tmp_path / "b", diagrammes=True)
    assert rap.ok and rap.diagrammes == [] and "défaut simulé" in rap.notes[0]


def test_controle_detecte_reference_cassee(copie_avec_diagrammes, tmp_path):
    import shutil
    _, rap, _ = copie_avec_diagrammes
    copie = tmp_path / "c"
    shutil.copytree(pathlib.Path(rap.modele).parent, copie)
    aird = copie / pathlib.Path(rap.modele).name
    texte = aird.read_text(encoding="utf-8")
    cible = rap.uuids["FCT-001"]
    aird.write_text(texte.replace(f"#{cible}", "#00000000-0000-0000-0000-000000000000"), encoding="utf-8")
    assert any("absent" in p for p in diagrammes_capella.controler(aird))
