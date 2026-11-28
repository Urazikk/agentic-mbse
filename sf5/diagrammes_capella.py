"""SF5 : diagrammes Capella natifs dans la COPIE exportée : un « [SAB] » (System Architecture Blank : Système,
acteurs, fonctions feuilles allouées, ports et échanges) et un « [SDFB] » (System Data Flow Blank : fonctions et
échanges), disposés par sf5.disposition pour être lisibles dès l'ouverture dans Capella.

capellambse 0.8 lit et dessine les diagrammes d'un .aird mais ne sait pas en créer : on écrit nous-mêmes les
représentations Sirius (DRepresentationDescriptor dans la vue « System Analysis », DSemanticDiagram avec ses
éléments et leur notation GMF : positions, tailles, ports, trajets des échanges). La structure reprend à
l'identique celle des diagrammes [SAB] et [SDFB] enregistrés par Capella 7.0 dans le modèle de test de
py-capellambse (tests/data/models/test7_0, Apache-2.0), et les noms de mappings du fichier
context.odesign de Capella (voir docs/diagrammes_capella.md).

ESSAI, désactivé par défaut tant que l'ouverture dans le vrai Capella n'a pas été vérifiée (critère 1 : le
modèle doit se rouvrir sans erreur) : CAPELLA_DIAGRAMMES=1 dans .env pour l'activer. Toute erreur, ou tout
défaut relevé par controler() après écriture, rend au .aird son contenu d'avant : l'export n'est jamais perdu.
Jamais appelé sur le modèle d'origine ni en import direct (--en-place) : seulement sur la copie.
"""
from __future__ import annotations
import base64
import copy
import os
import pathlib
import re
import time
import uuid
from collections import Counter
from urllib.parse import unquote
from xml.sax.saxutils import quoteattr
from lxml import etree
from sf3.etat import EtatSRD
from sf5.disposition import TAILLE_PORT, Disposition, etiquettes, mi_trajet, vue_architecture

ACTIVATION = "CAPELLA_DIAGRAMMES"
NOM_SAB = "[SAB] Architecture SA (Agentic MBSE)"
NOM_SDFB = "[SDFB] Fonctions et échanges (Agentic MBSE)"
NOMS = (NOM_SAB, NOM_SDFB)
DECALAGE_COMPARTIMENT = 20   # hauteur approximative du nom d'un cadre Sirius, au-dessus de son contenu

XMI = "http://www.omg.org/XMI"
XSI = "http://www.w3.org/2001/XMLSchema-instance"
ESPACES = {   # préfixes des diagrammes enregistrés par Capella 7.0 (Sirius 7)
    "xmi": XMI, "xsi": XSI,
    "viewpoint": "http://www.eclipse.org/sirius/1.1.0",
    "description": "http://www.eclipse.org/sirius/description/1.1.0",
    "description_1": "http://www.eclipse.org/sirius/diagram/description/1.1.0",
    "diagram": "http://www.eclipse.org/sirius/diagram/1.1.0",
    "notation": "http://www.eclipse.org/gmf/runtime/1.0.3/notation",
    "style": "http://www.eclipse.org/sirius/diagram/description/style/1.1.0",
}
CAPELLA = ("org.polarsys.capella.core.data.ctx", "org.polarsys.capella.core.data.fa",
           "org.polarsys.capella.core.data.cs")
VERSION_PAR_DEFAUT = "7.0.0"

ODESIGN = "platform:/plugin/org.polarsys.capella.core.sirius.analysis/description/context.odesign#//" \
          "@ownedViewpoints[name='System%20Analysis']"
SAB = f"{ODESIGN}/@ownedRepresentations[name='System%20Architecture%20Blank']"
SDFB = f"{ODESIGN}/@ownedRepresentations[name='System%20Data%20Flow%20Blank']"
SAB_ACTEUR = f"{SAB}/@defaultLayer/@containerMappings[name='System%20Actors']"
SAB_SYSTEME = f"{SAB}/@defaultLayer/@containerMappings[name='System%20System']"
SAB_FONCTION = f"{SAB_ACTEUR}/@subNodeMappings[name='CA%20System%20Function']"   # réutilisé par le Système
SAB_PORT = f"{SAB_FONCTION}/@borderedNodeMappings[name='CA%20Flow%20Port%20on%20System%20Function']"
SAB_ECHANGE = f"{SAB}/@defaultLayer/@edgeMappings[name='CA%20DataFlow%20between%20Function']"
SDFB_FONCTION = f"{SDFB}/@defaultLayer/@containerMappings[name='SDFB_Function']"
SDFB_PORT = f"{SDFB_FONCTION}/@borderedNodeMappings[name='SDFB_Pin']"
SDFB_ECHANGE = f"{SDFB}/@defaultLayer/@edgeMappings[name='SDFB_Exchange']"
IMAGES = "/org.polarsys.capella.core.sirius.analysis/description/images/"
VERT, VERT_CLAIR = "9,92,46", "197,255,166"
# 28/11, recette du 21/11 (D4, D5) : libellés en vert foncé. Le vert de Capella (VERT) n'a que 3,7:1 sur le bas du
# dégradé du Système (150,177,218), sous le 4,5:1 demandé pour un texte de 8 pt ; 0,60,30 y a 5,8:1. Déclaré dans
# customFeatures, sinon un rafraîchissement Sirius remet la couleur du mapping. Traits et bords restent en VERT.
LIBELLE = "0,60,30"
PERSONNALISE = "<customFeatures>labelColor</customFeatures>"
POLICE = 'fontName="Segoe UI" fontHeight="8"'


def actif() -> bool:
    return os.getenv(ACTIVATION, "0").strip().lower() in ("1", "oui", "true", "yes")


def nouvel_id() -> str:
    """Identifiant au format EMF (EcoreUtil.generateUUID) : « _ » et 22 caractères base64url."""
    return "_" + base64.urlsafe_b64encode(uuid.uuid4().bytes).decode().rstrip("=")


def _a(v: object) -> str:
    return quoteattr(str(v))


class _Ecrivain:
    """Accumule le XML d'un DSemanticDiagram : éléments Sirius (sémantique graphique) et notation GMF."""

    def __init__(self, capella: str):
        self.capella = capella   # nom (encodé) du .capella, préfixe des href
        self.sirius: list[str] = []
        self.gmf: list[str] = []
        self.aretes: list[str] = []

    def ref(self, balise: str, xtype: str, uid: str) -> str:
        return f'<{balise} xmi:type="{xtype}" href={_a(f"{self.capella}#{uid}")}/>'


def _xtype_capella(classe: str) -> str:
    paquet = {"SystemFunction": "ctx", "SystemComponent": "ctx", "SystemComponentPkg": "ctx", "Part": "cs",
              "FunctionInputPort": "fa", "FunctionOutputPort": "fa", "FunctionalExchange": "fa"}[classe]
    return f"org.polarsys.capella.core.data.{paquet}:{classe}"


def _couleur_gmf(rvb: str) -> int:
    """Couleur GMF : entier rouge + vert * 256 + bleu * 65536 (3038217 pour 9,92,46)."""
    r, v, b = (int(c) for c in rvb.split(","))
    return r + (v << 8) + (b << 16)


def taille_etiquette(nom: str) -> tuple[float, float]:
    """Taille estimée du nom d'un échange dans Capella : icône (16 pixels et un espace) puis texte en Segoe UI
    8 pt, environ 5,6 pixels par caractère, sur une ligne."""
    return 20 + 5.6 * len(nom), 16


def decalage_etiquette(points: list[tuple[float, float]], centre: tuple[float, float]) -> tuple[int, int]:
    """Position GMF du nom d'un échange (Location x, y du nœud 6001) : écart entre le centre voulu et le point à
    mi-longueur du trajet, dans le repère du segment qui le porte (x le long du trait, y à sa perpendiculaire),
    comme GMF le place et capellambse le relit. Sans position, Capella posait le nom sur le trait (D4)."""
    (rx, ry), (ux, uy) = mi_trajet(points)
    dx, dy = centre[0] - rx, centre[1] - ry
    return round(dx * ux + dy * uy), round(dy * ux - dx * uy)


def _gmf_bornes(x: float, y: float, l: float | None = None, h: float | None = None) -> str:
    taille = f' width="{round(l)}" height="{round(h)}"' if l is not None else ""
    return (f'<layoutConstraint xmi:type="notation:Bounds" xmi:id="{nouvel_id()}" x="{round(x)}" '
            f'y="{round(y)}"{taille}/>')


def _bendpoints(points: list[tuple[float, float]]) -> str:
    """RelativeBendpoints GMF : chaque point en décalage depuis la source et depuis la cible."""
    (sx, sy), (cx, cy) = points[0], points[-1]
    return "$".join(f"[{round(x - sx)}, {round(y - sy)}, {round(x - cx)}, {round(y - cy)}]" for x, y in points)


def _port_sirius(e: _Ecrivain, port: dict, mapping: str, sortants: list[str], entrants: list[str]) -> str:
    sortie = port["classe"] == "FunctionOutputPort"
    style = f"{mapping}/@conditionnalStyles.0/@style" if sortie else f"{mapping}/@style"
    liens = (f' outgoingEdges="{" ".join(sortants)}"' if sortants else "") + \
            (f' incomingEdges="{" ".join(entrants)}"' if entrants else "")
    image = "FunctionOutputPort.svg" if sortie else "FunctionInputPort.svg"
    return (f'<ownedBorderedNodes xmi:type="diagram:DNode" uid="{port["dnode"]}" name={_a(port["nom"])}{liens} '
            f'width="1" height="1">'
            + e.ref("target", _xtype_capella(port["classe"]), port["uuid"])
            + e.ref("semanticElements", _xtype_capella(port["classe"]), port["uuid"])
            + f'<graphicalFilters xmi:type="diagram:HideLabelFilter" uid="{nouvel_id()}"/>'
            f'<ownedStyle xmi:type="diagram:WorkspaceImage" uid="{port["style"]}" showIcon="false" '
            f'hideLabelByDefault="true" workspacePath="{IMAGES}{image}">'
            f'<description xmi:type="style:WorkspaceImageDescription" href={_a(style)}/></ownedStyle>'
            f'<actualMapping xmi:type="description_1:NodeMapping" href={_a(mapping)}/></ownedBorderedNodes>')


def _port_gmf(port: dict, type_noeud: str, type_etiquette: str, x: float, y: float) -> str:
    return (f'<children xmi:type="notation:Node" xmi:id="{port["gmf"]}" type="{type_noeud}" element="{port["dnode"]}">'
            f'<children xmi:type="notation:Node" xmi:id="{nouvel_id()}" visible="false" type="{type_etiquette}">'
            f'<layoutConstraint xmi:type="notation:Location" xmi:id="{nouvel_id()}" x="11"/></children>'
            f'<children xmi:type="notation:Node" xmi:id="{nouvel_id()}" type="3005" element="{port["style"]}">'
            f'<styles xmi:type="notation:ShapeStyle" xmi:id="{nouvel_id()}" fontName="Segoe UI"/>'
            f'<layoutConstraint xmi:type="notation:Bounds" xmi:id="{nouvel_id()}"/></children>'
            f'<styles xmi:type="notation:ShapeStyle" xmi:id="{nouvel_id()}" {POLICE}/>'
            + _gmf_bornes(x, y, TAILLE_PORT, TAILLE_PORT) + "</children>")


def _arete(e: _Ecrivain, x: dict, mapping: str, points: list[tuple[float, float]],
           centre: tuple[float, float] | None) -> tuple[str, str]:
    sirius = (f'<ownedDiagramElements xmi:type="diagram:DEdge" uid="{x["dedge"]}" name={_a(x["nom"])} '
              f'sourceNode="{x["source"]["dnode"]}" targetNode="{x["cible"]["dnode"]}">'
              + e.ref("target", _xtype_capella("FunctionalExchange"), x["uuid"])
              + e.ref("semanticElements", _xtype_capella("FunctionalExchange"), x["uuid"])
              + f'<ownedStyle xmi:type="diagram:EdgeStyle" uid="{nouvel_id()}" targetArrow="NoDecoration" '
              f'centered="Both" strokeColor="{VERT}">'
              f'<description xmi:type="style:EdgeStyleDescription" href={_a(mapping + "/@style")}/>'
              f'<centerLabelStyle xmi:type="diagram:CenterLabelStyle" uid="{nouvel_id()}" labelColor="{LIBELLE}">'
              f'{PERSONNALISE}</centerLabelStyle>'
              f'</ownedStyle><actualMapping xmi:type="description_1:EdgeMapping" href={_a(mapping)}/>'
              '</ownedDiagramElements>')
    lx, ly = decalage_etiquette(points, centre) if centre and points else (0, 0)
    position = {"6001": (f' x="{lx}"' if lx else "") + (f' y="{ly}"' if ly else "")}   # 6001 : nom au centre
    noms = "".join(f'<children xmi:type="notation:Node" xmi:id="{nouvel_id()}" type="{t}">'
                   f'<layoutConstraint xmi:type="notation:Bounds" xmi:id="{nouvel_id()}"{position.get(t, "")}/>'
                   '</children>' for t in ("6001", "6002", "6003"))
    gmf = (f'<edges xmi:type="notation:Edge" xmi:id="{nouvel_id()}" type="4001" element="{x["dedge"]}" '
           f'source="{x["source"]["gmf"]}" target="{x["cible"]["gmf"]}">{noms}'
           f'<styles xmi:type="notation:ConnectorStyle" xmi:id="{nouvel_id()}" jumpLinkStatus="Above" '
           f'jumpLinkType="Tunnel"/>'
           f'<styles xmi:type="notation:FontStyle" xmi:id="{nouvel_id()}" fontColor="{_couleur_gmf(LIBELLE)}" '
           f'{POLICE}/>'
           f'<bendpoints xmi:type="notation:RelativeBendpoints" xmi:id="{nouvel_id()}" '
           f'points="{_bendpoints(points)}"/>'
           f'<sourceAnchor xmi:type="notation:IdentityAnchor" xmi:id="{nouvel_id()}" id="(0.5,0.5)"/>'
           f'<targetAnchor xmi:type="notation:IdentityAnchor" xmi:id="{nouvel_id()}" id="(0.5,0.5)"/></edges>')
    return sirius, gmf


def _diagramme(uid: str, e: _Ecrivain, representation: str, cible: tuple[str, str], gmf_racine: str) -> str:
    return (f'<diagram:DSemanticDiagram uid="{uid}">'
            f'<ownedAnnotationEntries xmi:type="description:AnnotationEntry" uid="{nouvel_id()}" '
            f'source="GMF_DIAGRAMS"><data xmi:type="notation:Diagram" xmi:id="{gmf_racine}" type="Sirius" '
            f'element="{uid}" measurementUnit="Pixel">' + "".join(e.gmf)
            + f'<styles xmi:type="notation:DiagramStyle" xmi:id="{nouvel_id()}"/>' + "".join(e.aretes)
            + "</data></ownedAnnotationEntries>" + "".join(e.sirius)
            + f'<description xmi:type="description_1:DiagramDescription" href={_a(representation)}/>'
            f'<filterVariableHistory xmi:type="diagram:FilterVariableHistory" uid="{nouvel_id()}"/>'
            f'<activatedLayers xmi:type="description_1:Layer" href={_a(representation + "/@defaultLayer")}/>'
            + e.ref("target", _xtype_capella(cible[0]), cible[1]) + "</diagram:DSemanticDiagram>")


def _descripteur(uid: str, nom: str, diagramme: str, representation: str, cible: tuple[str, str],
                 capella: str) -> str:
    return (f'<ownedRepresentationDescriptors xmi:type="viewpoint:DRepresentationDescriptor" uid="{uid}" '
            f'name={_a(nom)} repPath="#{diagramme}" changeId="{int(time.time() * 1000)}">'
            f'<description xmi:type="description_1:DiagramDescription" href={_a(representation)}/>'
            f'<target xmi:type="{_xtype_capella(cible[0])}" href={_a(f"{capella}#{cible[1]}")}/>'
            "</ownedRepresentationDescriptors>")


def contenu(srd: EtatSRD, m, uuids: dict[str, str]) -> dict:
    """Ce qui sera dessiné, résolu dans la copie relue par capellambse : cadres (Part et composant de chaque
    cadre), fonctions, ports réels de chaque échange. Un élément introuvable dans le modèle (ou un échange dont
    une extrémité n'est pas dessinée) est simplement omis."""
    d = vue_architecture(srd)
    composants = {"Système": m.sa.root_component}
    composants |= {c.name: c for c in m.sa.all_components if c.is_actor}
    cadres = []
    for c in d.cadres:
        comp = composants.get(c.nom)
        parts = list(comp.representing_parts) if comp is not None else []
        if not parts:
            continue
        alloues = {f.uuid for f in comp.allocated_functions}
        fonctions = [f for f in c.fonctions if uuids.get(f) in alloues]
        cadres.append({"cadre": c, "composant": comp.uuid, "part": parts[0].uuid, "nom": comp.name,
                       "systeme": c.systeme, "fonctions": fonctions})
    dessinees = {f for c in cadres for f in c["fonctions"]}
    echanges = []
    for x in d.liens:
        if x.id not in uuids or x.source not in dessinees or x.cible not in dessinees:
            continue
        e = m.by_uuid(uuids[x.id])
        if (e.source.parent.uuid, e.target.parent.uuid) != (uuids[x.source], uuids[x.cible]):
            continue
        echanges.append({"lien": x, "uuid": e.uuid, "nom": e.name,
                         "source": {"uuid": e.source.uuid, "nom": e.source.name, "classe": "FunctionOutputPort",
                                    "fonction": x.source},
                         "cible": {"uuid": e.target.uuid, "nom": e.target.name, "classe": "FunctionInputPort",
                                   "fonction": x.cible}})
    noms = {x["lien"].id: x["nom"] for x in echanges}   # nom du modèle (suffixé de l'ID s'il a un homonyme)
    return {"disposition": d, "cadres": cadres, "echanges": echanges,
            "paquet": m.sa.component_pkg.uuid, "racine": m.sa.root_function.uuid,
            "noms": {f.id: f.nom for f in srd.fonctions},
            "etiquettes": etiquettes(d, lambda x: taille_etiquette(noms.get(x.id, x.nom)), sur_le_trait=False)}


def _ports(c: dict) -> dict[tuple[str, str], dict]:
    """Un DNode par port Capella (un port peut porter plusieurs échanges, modèle S3) ; position du premier."""
    ports: dict[tuple[str, str], dict] = {}
    for x in c["echanges"]:
        for cote, sens in (("source", "out"), ("cible", "in")):
            p = x[cote]
            cle = (p["fonction"], p["uuid"])
            if cle not in ports:
                ports[cle] = {**p, "position": c["disposition"].ports[(x["lien"].id, sens)], "sortants": [],
                              "entrants": []}
            x[cote] = ports[cle]
    return ports


def sab(c: dict, capella: str) -> tuple[str, str]:
    """[SAB] : (DSemanticDiagram, uid)."""
    e, d = _Ecrivain(capella), c["disposition"]
    uid = nouvel_id()
    for x in c["echanges"]:
        x["dedge"] = nouvel_id()
    ports = _ports(c)
    for x in c["echanges"]:
        x["source"]["sortants"].append(x["dedge"])
        x["cible"]["entrants"].append(x["dedge"])
    for p in ports.values():
        p |= {"dnode": nouvel_id(), "style": nouvel_id(), "gmf": nouvel_id()}
    for cad in c["cadres"]:
        g = cad["cadre"]
        dnode, mapping = nouvel_id(), SAB_SYSTEME if cad["systeme"] else SAB_ACTEUR
        fond, avant = ("195,230,255", "150,177,218") if cad["systeme"] else ("218,253,255", "198,230,255")
        fonctions_sirius, fonctions_gmf = [], []
        for fid in cad["fonctions"]:
            b = d.boites[fid]
            fn, style = nouvel_id(), nouvel_id()
            mes_ports = [p for (f, _), p in ports.items() if f == fid]
            fonctions_sirius.append(
                f'<ownedDiagramElements xmi:type="diagram:DNode" uid="{fn}" name={_a(c["noms"][fid])} width="5" '
                f'height="5" resizeKind="NSEW">'
                + e.ref("target", _xtype_capella("SystemFunction"), c["uuids"][fid])
                + e.ref("semanticElements", _xtype_capella("SystemFunction"), c["uuids"][fid])
                + "".join(_port_sirius(e, p, SAB_PORT, p["sortants"], p["entrants"]) for p in mes_ports)
                + f'<ownedStyle xmi:type="diagram:Square" uid="{style}" labelColor="{LIBELLE}" borderSize="1" '
                f'borderSizeComputationExpression="1" borderColor="{VERT}" labelPosition="node" width="-1" '
                f'height="-1" color="{VERT_CLAIR}">{PERSONNALISE}'
                f'<description xmi:type="style:SquareDescription" href={_a(SAB_FONCTION + "/@style")}/></ownedStyle>'
                f'<actualMapping xmi:type="description_1:NodeMapping" href={_a(SAB_FONCTION)}/>'
                "</ownedDiagramElements>")
            fonctions_gmf.append(
                f'<children xmi:type="notation:Node" xmi:id="{nouvel_id()}" type="3007" element="{fn}">'
                f'<children xmi:type="notation:Node" xmi:id="{nouvel_id()}" type="5003">'
                f'<layoutConstraint xmi:type="notation:Location" xmi:id="{nouvel_id()}" y="5"/></children>'
                f'<children xmi:type="notation:Node" xmi:id="{nouvel_id()}" type="3003" element="{style}">'
                f'<styles xmi:type="notation:ShapeStyle" xmi:id="{nouvel_id()}" fontName="Segoe UI"/>'
                f'<layoutConstraint xmi:type="notation:Bounds" xmi:id="{nouvel_id()}"/></children>'
                + "".join(_port_gmf(p, "3001", "5001", p["position"].x - b.x, p["position"].y - b.y)
                          for p in mes_ports)
                + f'<styles xmi:type="notation:ShapeStyle" xmi:id="{nouvel_id()}" '
                f'fontColor="{_couleur_gmf(LIBELLE)}" {POLICE}/>'
                + _gmf_bornes(b.x - g.x, b.y - g.y - DECALAGE_COMPARTIMENT, b.l, b.h) + "</children>")
        e.sirius.append(
            f'<ownedDiagramElements xmi:type="diagram:DNodeContainer" uid="{dnode}" name={_a(cad["nom"])}>'
            + e.ref("target", _xtype_capella("Part"), cad["part"])
            + e.ref("semanticElements", _xtype_capella("Part"), cad["part"])
            + e.ref("semanticElements", _xtype_capella("SystemComponent"), cad["composant"])
            + f'<ownedStyle xmi:type="diagram:FlatContainerStyle" uid="{nouvel_id()}" borderSize="1" '
            f'borderSizeComputationExpression="1" borderColor="74,74,151" backgroundStyle="GradientTopToBottom" '
            f'backgroundColor="{fond}" foregroundColor="{avant}">'
            f'<description xmi:type="style:FlatContainerStyleDescription" href={_a(mapping + "/@style")}/>'
            f'</ownedStyle><actualMapping xmi:type="description_1:ContainerMapping" href={_a(mapping)}/>'
            + "".join(fonctions_sirius) + "</ownedDiagramElements>")
        e.gmf.append(
            f'<children xmi:type="notation:Node" xmi:id="{nouvel_id()}" type="2002" element="{dnode}">'
            f'<children xmi:type="notation:Node" xmi:id="{nouvel_id()}" type="5006"/>'
            f'<children xmi:type="notation:Node" xmi:id="{nouvel_id()}" type="7001">' + "".join(fonctions_gmf)
            + f'<styles xmi:type="notation:SortingStyle" xmi:id="{nouvel_id()}"/>'
            f'<styles xmi:type="notation:FilteringStyle" xmi:id="{nouvel_id()}"/></children>'
            f'<styles xmi:type="notation:ShapeStyle" xmi:id="{nouvel_id()}" {POLICE}/>'
            + _gmf_bornes(g.x, g.y, g.l, g.h) + "</children>")
    _aretes(e, c, SAB_ECHANGE)
    return _diagramme(uid, e, SAB, ("SystemComponentPkg", c["paquet"]), nouvel_id()), uid


def sdfb(c: dict, capella: str) -> tuple[str, str]:
    """[SDFB] : mêmes positions de fonctions que le [SAB], sans les cadres (le SDFB ne montre pas les
    composants)."""
    e, d = _Ecrivain(capella), c["disposition"]
    uid = nouvel_id()
    for x in c["echanges"]:
        x["dedge"] = nouvel_id()
    ports = _ports(c)
    for p in ports.values():
        p |= {"dnode": nouvel_id(), "style": nouvel_id(), "gmf": nouvel_id(), "sortants": [], "entrants": []}
    for x in c["echanges"]:
        x["source"]["sortants"].append(x["dedge"])
        x["cible"]["entrants"].append(x["dedge"])
    for fid in (f for cad in c["cadres"] for f in cad["fonctions"]):
        b = d.boites[fid]
        fn = nouvel_id()
        mes_ports = [p for (f, _), p in ports.items() if f == fid]
        e.sirius.append(
            f'<ownedDiagramElements xmi:type="diagram:DNodeContainer" uid="{fn}" name={_a(c["noms"][fid])}>'
            + e.ref("target", _xtype_capella("SystemFunction"), c["uuids"][fid])
            + e.ref("semanticElements", _xtype_capella("SystemFunction"), c["uuids"][fid])
            + "".join(_port_sirius(e, p, SDFB_PORT, p["sortants"], p["entrants"]) for p in mes_ports)
            + f'<ownedStyle xmi:type="diagram:FlatContainerStyle" uid="{nouvel_id()}" borderSize="1" '
            f'borderSizeComputationExpression="1" borderColor="77,137,20" backgroundStyle="GradientTopToBottom" '
            f'backgroundColor="244,255,224" foregroundColor="{VERT_CLAIR}" labelColor="{LIBELLE}">{PERSONNALISE}'
            f'<description xmi:type="style:FlatContainerStyleDescription" href={_a(SDFB_FONCTION + "/@style")}/>'
            f'</ownedStyle><actualMapping xmi:type="description_1:ContainerMapping" href={_a(SDFB_FONCTION)}/>'
            "</ownedDiagramElements>")
        e.gmf.append(
            f'<children xmi:type="notation:Node" xmi:id="{nouvel_id()}" type="2002" element="{fn}">'
            + "".join(_port_gmf(p, "3012", "5010", p["position"].x - b.x, p["position"].y - b.y) for p in mes_ports)
            + f'<children xmi:type="notation:Node" xmi:id="{nouvel_id()}" type="5006"/>'
            f'<children xmi:type="notation:Node" xmi:id="{nouvel_id()}" type="7001">'
            f'<styles xmi:type="notation:SortingStyle" xmi:id="{nouvel_id()}"/>'
            f'<styles xmi:type="notation:FilteringStyle" xmi:id="{nouvel_id()}"/></children>'
            f'<styles xmi:type="notation:ShapeStyle" xmi:id="{nouvel_id()}" fontColor="{_couleur_gmf(LIBELLE)}" '
            f'{POLICE}/>' + _gmf_bornes(b.x, b.y, b.l, b.h) + "</children>")
    _aretes(e, c, SDFB_ECHANGE)
    return _diagramme(uid, e, SDFB, ("SystemFunction", c["racine"]), nouvel_id()), uid


def _aretes(e: _Ecrivain, c: dict, mapping: str) -> None:
    d: Disposition = c["disposition"]
    for x in c["echanges"]:
        sirius, gmf = _arete(e, x, mapping, d.trajets.get(x["lien"].id) or [], c["etiquettes"].get(x["lien"].id))
        e.sirius.append(sirius)
        e.aretes.append(gmf)


def _espaces_capella(capella: pathlib.Path) -> dict[str, str]:
    texte = capella.read_text(encoding="utf-8")[:20000]
    espaces = {}
    for prefixe in CAPELLA:
        trouve = re.search(rf'xmlns:{re.escape(prefixe)}="([^"]+)"', texte)
        paquet = prefixe.rsplit(".", 1)[-1]
        espaces[prefixe] = trouve.group(1) if trouve else \
            f"http://www.polarsys.org/capella/core/{paquet}/{VERSION_PAR_DEFAUT}"
    return espaces


def ecrire(aird: pathlib.Path, diagrammes: list[tuple[str, str, str, str, tuple[str, str]]],
           capella_ns: dict[str, str], capella: str) -> None:
    """Ajoute au .aird les diagrammes (nom, xml du DSemanticDiagram, uid, représentation, cible) : descripteurs
    dans la vue « System Analysis », diagrammes en racines du fichier (xmi:XMI). Les diagrammes de même nom
    (export précédent du même modèle) sont remplacés."""
    arbre = etree.parse(str(aird))
    racine = arbre.getroot()
    xmi_xmi = f"{{{XMI}}}XMI"
    enfants = list(racine) if racine.tag == xmi_xmi else [racine]
    espaces = {**(racine.nsmap if racine.tag == xmi_xmi else {})}
    for el in enfants:
        espaces |= {k: v for k, v in el.nsmap.items() if k}
    for p, uri in {**ESPACES, **capella_ns}.items():
        if espaces.get(p, uri) != uri:
            raise ValueError(f"préfixe {p} déjà lié à {espaces[p]} dans {aird.name}")
        espaces[p] = uri
    nouvelle = etree.Element(xmi_xmi, nsmap=espaces)
    nouvelle.set(f"{{{XMI}}}version", "2.0")
    schema = racine.get(f"{{{XSI}}}schemaLocation")
    for el in enfants:
        el.attrib.pop(f"{{{XMI}}}version", None)
        schema = schema or el.attrib.get(f"{{{XSI}}}schemaLocation")
        el.attrib.pop(f"{{{XSI}}}schemaLocation", None)
        nouvelle.append(el)
    if schema:
        nouvelle.set(f"{{{XSI}}}schemaLocation", schema)
    analyse = next(el for el in nouvelle if el.tag == f"{{{ESPACES['viewpoint']}}}DAnalysis")
    vue = next((v for v in analyse.iter("ownedViews")
                if any("name='System%20Analysis'" in (vp.get("href") or "") for vp in v.iter("viewpoint"))), None)
    if vue is None:
        raise ValueError(f"vue « System Analysis » absente de {aird.name}")
    for ancien in [d for d in vue.iter("ownedRepresentationDescriptors") if d.get("name") in NOMS]:
        rep = (ancien.get("repPath") or "").lstrip("#")
        for diag in [el for el in nouvelle if el.get("uid") == rep]:
            nouvelle.remove(diag)
        vue.remove(ancien)
    declarations = " ".join(f'xmlns:{p}="{u}"' for p, u in espaces.items())
    for nom, xml, uid, representation, cible in diagrammes:
        enveloppe = etree.fromstring(f"<enveloppe {declarations}>{xml}"
                                     f"{_descripteur(nouvel_id(), nom, uid, representation, cible, capella)}"
                                     "</enveloppe>")
        diag, descr = list(enveloppe)
        nouvelle.append(diag)
        vue.append(descr)
    etree.cleanup_namespaces(nouvelle, top_nsmap=espaces, keep_ns_prefixes=list(espaces))
    texte = etree.tostring(nouvelle, encoding="unicode")
    aird.write_text('<?xml version="1.0" encoding="UTF-8"?>\n' + texte + "\n", encoding="utf-8")


def ajouter(srd: EtatSRD, aird: pathlib.Path, uuids: dict[str, str]) -> list[str]:
    """Écrit le [SAB] et le [SDFB] dans le .aird de la copie. Renvoie les noms des diagrammes écrits. En cas
    d'erreur ou si controler() relève un défaut, le .aird est rendu tel qu'avant et l'erreur propagée."""
    import capellambse
    aird = pathlib.Path(aird)
    avant = aird.read_bytes()
    try:
        m = capellambse.MelodyModel(str(aird))
        c = contenu(srd, m, uuids)
        c["uuids"] = uuids
        capella = next((r for r in re.findall(r"<semanticResources>([^<]+)</semanticResources>",
                                              aird.read_text(encoding="utf-8")) if r.endswith(".capella")),
                       aird.with_suffix(".capella").name)
        xml_sab, uid_sab = sab(copy.deepcopy(c), capella)   # chaque vue a ses propres DNode de ports
        xml_sdfb, uid_sdfb = sdfb(copy.deepcopy(c), capella)
        ecrire(aird, [(NOM_SAB, xml_sab, uid_sab, SAB, ("SystemComponentPkg", c["paquet"])),
                      (NOM_SDFB, xml_sdfb, uid_sdfb, SDFB, ("SystemFunction", c["racine"]))],
               _espaces_capella(aird.with_suffix(".capella")) if aird.with_suffix(".capella").is_file()
               else {p: f"http://www.polarsys.org/capella/core/{p.rsplit('.', 1)[-1]}/{VERSION_PAR_DEFAUT}"
                     for p in CAPELLA}, capella)
        defauts = controler(aird)
        if defauts:
            raise ValueError("; ".join(defauts))
    except Exception:
        aird.write_bytes(avant)
        raise
    return list(NOMS)




def controler(aird: str | pathlib.Path) -> list[str]:
    """Cohérence des diagrammes écrits par Agentic MBSE dans un .aird, sans Capella (les autres représentations
    du modèle ne sont pas examinées) : chaque descripteur pointe vers un diagramme racine du fichier ; chaque
    identifiant est unique ; chaque notation GMF, arête et lien d'arête vise un élément existant ; chaque cible
    sémantique (href vers le .capella) existe ; capellambse relit et dessine ces diagrammes. Vide sans diagramme
    d'Agentic MBSE."""
    aird = pathlib.Path(aird)
    racine = etree.fromstring(aird.read_bytes())
    descripteurs = [d for d in racine.iter("ownedRepresentationDescriptors") if d.get("name") in NOMS]
    if not descripteurs:
        return []
    problemes: list[str] = []
    racines = {el.get("uid"): el for el in racine if el.tag.endswith("}DSemanticDiagram")}
    nos = []
    for d in descripteurs:
        rep = (d.get("repPath") or "").lstrip("#")
        if rep in racines:
            nos.append(racines[rep])
        else:
            problemes.append(f"{aird.name} : le diagramme « {d.get('name')} » ({rep}) est introuvable")
    tous = [el for d in [*descripteurs, *nos] for el in d.iter()]
    uids = [el.get("uid") for el in tous if el.get("uid")]
    gmf = [el.get(f"{{{XMI}}}id") for el in tous if el.get(f"{{{XMI}}}id")]
    problemes += [f"{aird.name} : identifiant {u} en double" for u, n in Counter(uids + gmf).items() if n > 1]
    connus, notations = set(uids), set(gmf)
    for el in tous:
        ref = el.get("element")
        if el.tag in ("children", "edges", "data") and ref and ref not in connus:
            problemes.append(f"{aird.name} : notation GMF {el.get(f'{{{XMI}}}id')} vers un élément absent {ref}")
        if el.tag == "edges":
            problemes += [f"{aird.name} : arête GMF {el.get(f'{{{XMI}}}id')} vers une notation absente {el.get(c)}"
                          for c in ("source", "target") if el.get(c) not in notations]
        for attribut in ("sourceNode", "targetNode", "outgoingEdges", "incomingEdges"):
            problemes += [f"{aird.name} : {attribut} {u} absent" for u in (el.get(attribut) or "").split()
                          if u not in connus]
    capella = aird.with_suffix(".capella")
    if capella.is_file():
        ids = set(re.findall(r'\bid="([^"]+)"', capella.read_text(encoding="utf-8")))
        cibles = {h.split("#", 1)[1] for el in tous if (h := el.get("href"))
                  and not h.startswith(("platform:", "environment:")) and "#" in h
                  and unquote(h.split("#", 1)[0]) == unquote(capella.name)}
        problemes += [f"{aird.name} : élément {c} du .capella référencé par un diagramme mais absent"
                      for c in sorted(cibles - ids)]
    if not problemes:
        try:
            import capellambse
            m = capellambse.MelodyModel(str(aird))
            lus = [d for d in m.diagrams if d.name in NOMS]
            if len(lus) != len(descripteurs):
                problemes.append(f"capellambse lit {len(lus)} diagramme(s) d'Agentic MBSE sur {len(descripteurs)}")
            for d in lus:
                d.render(None)   # lève une erreur si capellambse ne sait pas lire le diagramme
        except Exception as e:
            problemes.append(f"capellambse ne relit pas les diagrammes : {type(e).__name__}: {e}")
    return problemes
