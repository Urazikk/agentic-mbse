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
from sf5.disposition import (ECART_X, ECART_X_MAX, Lien, _coupe, couches, disposer, largeur_nom, mi_trajet,
                              vue_architecture, vue_chaine)
from sf5.export_capella import exporter
from sf5.verification import verifier

VIDE = pathlib.Path("cas/modeles/vide/empty.aird")
CAS = json.loads(pathlib.Path("cas/definitions/drone_s2_provisoire.json").read_text(encoding="utf-8"))
DRONE = json.loads((REPONSES / "drone_s2.json").read_text(encoding="utf-8"))
IFE = json.loads(pathlib.Path("cas/references/ife_sa.json").read_text(encoding="utf-8"))
XMI_TYPE = "{http://www.omg.org/XMI}type"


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


def etat_ife() -> EtatSRD:
    """Modèle IFE officiel (cas public dense : 41 échanges entre 32 fonctions feuilles), sans ses uuid : exporté
    comme un état généré."""
    def sans_uuid(o):
        if isinstance(o, dict):
            return {k: sans_uuid(v) for k, v in o.items() if k != "uuid_capella"}
        return [sans_uuid(v) for v in o] if isinstance(o, list) else o
    return EtatSRD.model_validate(sans_uuid(IFE))


def boite(centre, l: float, h: float) -> tuple[float, float, float, float]:
    return centre[0] - l / 2, centre[1] - h / 2, centre[0] + l / 2, centre[1] + h / 2


def se_recouvrent(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def contraste(a: str, b: str) -> float:
    """Rapport de contraste WCAG 2 entre deux couleurs « r,v,b » (luminance relative)."""
    def luminance(c: str) -> float:
        r, v, b = (x / 255 / 12.92 if x / 255 <= 0.04045 else ((x / 255 + 0.055) / 1.055) ** 2.4
                   for x in map(int, c.split(",")))
        return 0.2126 * r + 0.7152 * v + 0.0722 * b
    clair, sombre = sorted((luminance(a), luminance(b)), reverse=True)
    return (clair + 0.05) / (sombre + 0.05)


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


def test_ecart_des_colonnes_selon_le_nom_le_plus_long():
    """28/11 : 110 pixels entre deux colonnes ne laissaient la place qu'à un nom de 14 caractères."""
    def ecart(nom: str) -> float:
        d = disposer([("Système", True, [("F1", "Un"), ("F2", "Deux")])], [Lien("EXC-001", nom, "F1", "F2")])
        return d.boites["F2"].x - d.boites["F1"].x - d.boites["F1"].l
    assert ecart("Position") == ECART_X
    assert ecart("Point d'inspection atteint") >= largeur_nom("Point d'inspection atteint")
    assert ecart("Données de divertissement à la demande des passagers") == ECART_X_MAX


@pytest.mark.parametrize("fabrique", [etat_drone, etat_decompose, etat_ife])
def test_noms_des_images_ni_superposes_ni_sur_une_fonction(fabrique):
    """28/11 : le nom d'un échange retombait sur le premier candidat, posé sur une fonction (drone : 3 noms, IFE : 11
    et 4 paires de noms superposés). Chaque nom est maintenant posé là où il recouvre le moins."""
    d = vue_architecture(fabrique())
    places = images._etiquettes(d)
    noms = {x.id: boite(places[x.id], largeur_nom(images._nom_echange(x.nom)), 16) for x in d.liens}
    fonctions = [(b.x, b.y, b.x + b.l, b.y + b.h) for b in d.boites.values()]
    assert [(a, b) for a, b in itertools.combinations(noms, 2) if se_recouvrent(noms[a], noms[b])] == []
    assert [i for i, r in noms.items() if any(se_recouvrent(r, f) for f in fonctions)] == []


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


@pytest.fixture(scope="module")
def copie_ife(tmp_path_factory):
    srd = etat_ife()
    return srd, exporter(srd, VIDE, tmp_path_factory.mktemp("ife"), nom="ife_diag", diagrammes=True)


def noms_relus(aird) -> dict[str, tuple[list, list]]:
    """Pour chaque diagramme d'Agentic MBSE relu par capellambse : (boîte du nom de chaque échange, centre relu
    dans sa position GMF et taille estimée comme à l'écriture ; point de référence du nom, à mi-longueur du trajet)
    et boîtes des fonctions."""
    import capellambse
    from capellambse import diagram as cd
    vues = {}
    for diag in capellambse.MelodyModel(str(aird)).diagrams:
        if diag.name in diagrammes_capella.NOMS:
            rendu = diag.render(None)
            noms = [(boite(e.labels[0].center, *diagrammes_capella.taille_etiquette(e.labels[0].label)),
                     mi_trajet(list(e.points))[0]) for e in rendu if isinstance(e, cd.Edge) and e.labels]
            fonctions = [(b.pos.x, b.pos.y, b.pos.x + b.size.x, b.pos.y + b.size.y) for b in rendu
                         if isinstance(b, cd.Box) and b.styleclass == "SystemFunction"]
            vues[diag.name] = (noms, fonctions)
    return vues


@pytest.mark.parametrize("copie", ["copie_avec_diagrammes", "copie_ife"])
def test_noms_des_echanges_lisibles_dans_capella(copie, request):
    """D4 (recette du 21/11) : sans position GMF, Capella posait chaque nom au milieu de son trait (drone : une paire
    de noms superposés, IFE : 19 paires et 8 noms sur une fonction). Relu par capellambse : aucun nom sur un autre ni
    sur une fonction, aucun sur son trait."""
    srd, rap = request.getfixturevalue(copie)[:2]
    vues = noms_relus(rap.modele)
    assert set(vues) == set(diagrammes_capella.NOMS)
    for nom, (noms, fonctions) in vues.items():
        assert len(noms) == len(vue_architecture(srd).liens) and fonctions, nom
        assert [(a, b) for (a, _), (b, _) in itertools.combinations(noms, 2) if se_recouvrent(a, b)] == [], nom
        assert [r for r, _ in noms if any(se_recouvrent(r, f) for f in fonctions)] == [], nom
        assert [r for r, (x, y) in noms if r[0] <= x <= r[2] and r[1] <= y <= r[3]] == [], nom   # décollé du trait


def test_libelles_contrastes_et_gardes_par_sirius(copie_avec_diagrammes):
    """D5 (recette du 21/11) : chaque libellé a au moins 4,5:1 (WCAG, texte de 8 pt) sur les fonds où il peut se
    trouver : un nom d'échange sur tout fond du diagramme (Système, acteur, fonction, blanc), un nom de cadre ou de
    fonction sur son propre fond (noir par défaut). Avant : vert de Capella, 3,7:1 sur le bas du Système. Chaque
    couleur de libellé est déclarée dans customFeatures, sinon un rafraîchissement Sirius remet celle du mapping."""
    _, rap, _ = copie_avec_diagrammes
    diagrammes = [el for el in ET.parse(rap.modele).getroot() if el.tag.endswith("}DSemanticDiagram")]
    assert len(diagrammes) == 2
    styles = [el for diag in diagrammes for el in diag.iter()]
    fonds = {"255,255,255"} | {el.get(a) for el in styles for a in ("backgroundColor", "foregroundColor", "color")
                               if el.get(a) and el.get(XMI_TYPE) in ("diagram:FlatContainerStyle", "diagram:Square")}
    noms_echanges = [el.get("labelColor") for el in styles if el.get(XMI_TYPE) == "diagram:CenterLabelStyle"]
    assert noms_echanges and len(fonds) >= 5
    assert [(c, f) for c in set(noms_echanges) for f in fonds if contraste(c, f) < 4.5] == []
    for el in styles:
        if el.get(XMI_TYPE) in ("diagram:FlatContainerStyle", "diagram:Square"):
            propre = [el.get(a) for a in ("backgroundColor", "foregroundColor", "color") if el.get(a)]
            assert all(contraste(el.get("labelColor", "0,0,0"), f) >= 4.5 for f in propre), el.attrib
        if el.get("labelColor"):
            assert "labelColor" in [c.text for c in el if c.tag == "customFeatures"], el.attrib
