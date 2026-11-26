"""SF5 : écrire l'état approuvé dans une COPIE du modèle Capella via capellambse, puis relire la copie.

Par défaut le modèle d'origine n'est jamais modifié. Import automatique (cadrage tuteur du 28/09) :
exporter_en_place() écrit directement dans le projet de l'ingénieur, après son accord et après une
sauvegarde complète du projet ; l'ingénieur rafraîchit (F5) ou rouvre le projet dans Capella puis l'adapte.
Les contraintes (exigences non fonctionnelles) deviennent des « Constraints » Capella de la SA.
Les éléments qui ont déjà un uuid_capella (S3) sont repris tels quels (une capacité ou une chaîne reprise reçoit
les nouvelles fonctions qui lui sont ajoutées ; les liens existants d'une chaîne reprise ne sont pas modifiés) ;
les autres sont créés dans la couche SA. Limite connue : le .aird n'est pas mis à jour, les éléments créés
n'apparaissent dans aucun diagramme existant ; à titre d'essai (CAPELLA_DIAGRAMMES=1), la copie reçoit un [SAB] et
un [SDFB] disposés par le code (sf5.diagrammes_capella), jamais le modèle de l'ingénieur.
Toujours passer le type à create() : sans lui, capellambse 0.8 crée par exemple une LogicalFunction (LA)
sous la fonction racine SA. relire() vérifie que chaque élément écrit appartient bien à la couche SA.
Usage : python -m sf5.export_capella etat_approuve.json "modele.aird" dossier_sortie [--en-place]
"""
from __future__ import annotations
import os
import pathlib
import re
import shutil
import sys
import unicodedata
import uuid
import warnings
from datetime import datetime
from xml.sax.saxutils import escape
from urllib.parse import quote
from itertools import pairwise
from xml.etree import ElementTree
from dataclasses import dataclass, field
import capellambse
from sf3.etat import SYSTEME, EtatSRD

warnings.filterwarnings("ignore")

# viewpoint Exigences requis par Capella pour ouvrir un modèle qui contient des exigences
VIEWPOINTS_EXIGENCES = {"org.polarsys.kitalpha.vp.requirements": "0.14.0",
                        "org.polarsys.capella.vp.requirements": "0.14.0"}
NOM_MODULE = "Exigences système (Agentic MBSE)"
# type des liens exigence -> fonction : la validation Capella (règle REQ_Relation_01, Requirements Viewpoint)
# refuse une relation sans type
NOM_TYPES = "Types (Agentic MBSE)"
NOM_RELATION = "Fonction source"
COUCHES_INTERDITES = ("oa", "la", "pa")   # modules capellambse.metamodel.* hors périmètre SA
# plugins fournis par Capella public : toute vue du .aird qui en référence un autre bloque l'ouverture
PLUGINS_PUBLICS = ("org.polarsys.", "org.eclipse.")
_VUE = re.compile(r"[ \t]*<ownedViews\b(?:(?!</ownedViews>).)*?</ownedViews>\n?", re.S)
_PLUGIN = re.compile(r'href="platform:/plugin/([^/"]+)/')


@dataclass
class RapportExport:
    modele: str                                          # .aird de la copie écrite
    uuids: dict[str, str] = field(default_factory=dict)  # ID EtatSRD -> uuid Capella
    crees: int = 0
    repris: int = 0
    erreurs: list[str] = field(default_factory=list)     # relecture de la copie
    sauvegarde: str | None = None                        # import direct : copie du projet avant écriture
    diagrammes: list[str] = field(default_factory=list)  # diagrammes natifs écrits dans la copie (essai)
    notes: list[str] = field(default_factory=list)       # informations sans effet sur la relecture
    noms: dict[str, str] = field(default_factory=dict)   # ID EtatSRD -> nom écrit, s'il a dû être suffixé (I_19)

    @property
    def ok(self) -> bool:
        return not self.erreurs


MOTS_VIDES = {"le", "la", "les", "de", "des", "du", "d", "l", "un", "une", "et", "pour", "a", "au", "aux", "en",
              "sur", "par", "avec", "qui", "que", "dans", "systeme", "doit", "doivent", "etre", "the", "of", "for",
              # tournures d'une demande parlée (dictée) : « Je souhaite qu'on fasse... », « On va faire... »
              "je", "j", "on", "nous", "vous", "il", "qu", "ce", "cet", "cette", "ca", "c", "y", "s", "n", "ne",
              "pas", "est", "sont", "souhaite", "souhaiterais", "souhaitons", "voudrais", "voudrait", "voulons",
              "veux", "veut", "aimerais", "aimerions", "vais", "va", "allons", "vont", "faire", "fasse", "fassions",
              "fait", "concevoir", "creer", "developper", "realiser", "modeliser", "construire", "imaginer",
              "avoir", "ai", "avons", "besoin", "faut", "projet", "idee", "objectif", "but", "notre", "nos", "mon",
              "ma", "mes", "bonjour", "salut", "alors", "donc", "euh", "bon", "ben", "voila", "ok", "disons",
              "genre", "juste", "simplement", "aujourd", "hui", "peut", "permet", "permettre", "capable"}


def nom_projet(texte: str, run: str, mots: int = 3) -> str:
    """Nom de projet Capella lisible tiré de la demande : « Drone de surveillance autonome pour... » et le run
    6122dfdb donnent drone_surveillance_autonome_6122dfdb (sans accent ni espace, unique par run) ; « Je souhaite
    qu'on fasse un drone qui inspecte des lignes » donne drone_inspecte_lignes_<run>."""
    ascii_ = unicodedata.normalize("NFKD", texte.lower()).encode("ascii", "ignore").decode()
    utiles = [w for w in re.findall(r"[a-z0-9]+", ascii_) if w not in MOTS_VIDES and len(w) > 1]
    return "_".join([*utiles[:mots], run]) if utiles else f"modele_{run}"


def copier_modele(aird: pathlib.Path, dossier: pathlib.Path, nom: str | None = None) -> pathlib.Path:
    """Copie le dossier du projet Capella dans dossier/<nom> (nom du dossier d'origine par défaut). Avec un nom,
    le projet et les fichiers du modèle sont renommés <nom>.aird, .capella, .afm (sauf modèle fragmenté, laissé
    tel quel). Refuse d'écrire dans l'original."""
    src = aird.resolve().parent
    dst = (dossier / (nom or src.name)).resolve()
    if dst == src or src in dst.parents:
        raise ValueError(f"la copie {dst} doit être hors du modèle d'origine {src}")
    if dst.exists():
        raise FileExistsError(f"{dst} existe déjà")
    shutil.copytree(src, dst)
    renommer_projet(dst, nom or f"{src.name}_{dst.parent.name}")
    copie = renommer_fichiers(dst, aird.stem, nom) if nom else dst / aird.name
    retirer_vues_hors_capella(copie)
    return copie


def renommer_fichiers(dossier: pathlib.Path, stem: str, nom: str) -> pathlib.Path:
    """empty.aird, .capella, .afm (et leurs .license) -> <nom>.* ; le .aird référence le .capella et le .afm
    par leur nom, encodé en URL par Capella dès qu'il contient un espace ou un accent (« In-Flight%20... »).
    Un modèle fragmenté (.capellafragment) garde ses noms."""
    if nom == stem or any(dossier.rglob("*.capellafragment")):
        return dossier / f"{stem}.aird"
    for f in list(dossier.iterdir()):
        if f.name.startswith(f"{stem}."):
            f.rename(dossier / f"{nom}{f.name[len(stem):]}")
    aird = dossier / f"{nom}.aird"
    texte = aird.read_text(encoding="utf-8")
    for ext in (".capella", ".afm"):
        for ancien, nouveau in ((stem + ext, nom + ext), (quote(stem + ext), quote(nom + ext))):
            texte = re.sub(rf'(?<![\w.%-]){re.escape(ancien)}(?=[<#"])', nouveau, texte)
    aird.write_text(texte, encoding="utf-8")
    return aird


NATURE_CAPELLA = "org.polarsys.capella.project.nature"
PROJET_CAPELLA = ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<projectDescription>\n\t<name>{nom}</name>\n"
                  "\t<comment></comment>\n\t<projects>\n\t</projects>\n\t<buildSpec>\n\t</buildSpec>\n\t<natures>\n"
                  f"\t\t<nature>{NATURE_CAPELLA}</nature>\n\t</natures>\n</projectDescription>\n")


def renommer_projet(dossier: pathlib.Path, nom: str) -> None:
    """Nom unique dans le .project de la copie : Capella refuse d'importer deux projets de même nom
    (toutes les copies du modèle vide s'appelaient « empty »). Projet déposé sans .project (fichiers .aird, .capella,
    .afm déposés un par un) ou sans la nature Capella : la copie en reçoit un, sinon Capella ne peut pas l'importer
    (File > Import > Existing Projects, 07/11)."""
    projet = dossier / ".project"
    nom = escape(nom)
    if not projet.is_file():
        projet.write_text(PROJET_CAPELLA.format(nom=nom), encoding="utf-8")
        return
    texte = re.sub(r"<name>[^<]*</name>", lambda _: f"<name>{nom}</name>", projet.read_text(encoding="utf-8"),
                   count=1)
    if NATURE_CAPELLA not in texte:
        nature = f"<nature>{NATURE_CAPELLA}</nature>"
        texte = (texte.replace("<natures>", f"<natures>\n\t\t{nature}", 1) if "<natures>" in texte
                 else texte.replace("</projectDescription>", f"\t<natures>\n\t\t{nature}\n\t</natures>\n"
                                    "</projectDescription>", 1))
    projet.write_text(texte, encoding="utf-8")


def retirer_vues_hors_capella(aird: pathlib.Path) -> None:
    """Retire du .aird de la copie les vues (sans diagramme) d'un plugin absent du Capella public.
    Le modèle vide de py-capellambse active « Diagram Styler » (com.thalesgroup.mde.capella.diagramstyler) :
    Capella 7 refuse alors d'ouvrir la copie (« Some extensions are missing »)."""
    texte = aird.read_text(encoding="utf-8")
    retirees: list[str] = []

    def garder(vue: re.Match) -> str:
        bloc = vue.group(0)
        prive = any(not p.startswith(PLUGINS_PUBLICS) for p in _PLUGIN.findall(bloc))
        if prive and "ownedRepresentation" not in bloc:
            retirees.extend(re.findall(r'uid="([^"]+)"', bloc)[:1])
            return ""
        return bloc

    texte = _VUE.sub(garder, texte)
    # la vue retirée est aussi citée dans selectedViews : une référence restante casse la migration Capella
    texte = re.sub(r'selectedViews="([^"]*)"',
                   lambda s: 'selectedViews="' + " ".join(u for u in s.group(1).split() if u not in retirees) + '"',
                   texte, count=1)
    aird.write_text(texte, encoding="utf-8")


def activer_viewpoints_exigences(aird: pathlib.Path) -> None:
    """Déclare le viewpoint Exigences dans le .afm de la copie.
    MelodyModel.activate_viewpoint échoue (KeyError) dans capellambse 0.8 : on édite le XML nous-mêmes."""
    afm = aird.with_suffix(".afm")
    ns = "http://www.polarsys.org/kitalpha/ad/metadata/1.0.0"
    ElementTree.register_namespace("xmi", "http://www.omg.org/XMI")
    ElementTree.register_namespace("metadata", ns)
    arbre = ElementTree.parse(afm)
    racine = arbre.getroot()
    presents = {v.get("vpId"): v.get("version") for v in racine.iter("viewpointReferences")}
    for vp, version in VIEWPOINTS_EXIGENCES.items():
        if vp in presents:
            continue
        ElementTree.SubElement(racine, "viewpointReferences",
                               {"id": f"_{uuid.uuid4().hex}", "vpId": vp, "version": version})
    ElementTree.indent(arbre, space="  ")
    arbre.write(afm, encoding="UTF-8", xml_declaration=True)


def _module_exigences(m):
    for mod in m.sa.requirement_modules:
        if mod.long_name == NOM_MODULE:
            return mod
    return m.sa.requirement_modules.create("CapellaModule", long_name=NOM_MODULE)


def _type_relation(m):
    for t in m.sa.all_relation_types:
        if t.long_name == NOM_RELATION:
            return t
    dossier = m.sa.requirement_types_folders.create("CapellaTypesFolder", long_name=NOM_TYPES)
    return dossier.types.create("RelationType", long_name=NOM_RELATION)


def _nom_libre(freres, nom: str, id_: str) -> str:
    """nom, suffixé de l'identifiant si un élément frère porte déjà ce nom (règle Capella I_19 : deux éléments de
    même nom dans un même conteneur). Les frères comptent les éléments importés (S3) comme ceux déjà écrits ici.
    Recette du 22/11 : sept échanges homonymes (« Audio Signal » x3...) ajoutés sous la fonction racine d'IFE. Nom
    suffixé déjà pris (S3 sur un modèle que l'outil a lui-même complété) : numéro en plus."""
    pris = {e.name for e in freres}
    candidat, n = nom, 1
    while candidat in pris:
        candidat = f"{nom} ({id_})" if n == 1 else f"{nom} ({id_}, {n})"
        n += 1
    return candidat


def _nom_port(ports, sens: str, x) -> str:
    """« out <échange> », suffixé de l'identifiant si la fonction a déjà un port de ce nom (deux échanges
    homonymes)."""
    return _nom_libre(ports, f"{sens} {x.nom}", x.id)


def _allouer(m, fonction, allouee_a: str) -> None:
    if allouee_a == "Systeme":
        m.sa.root_component.allocated_functions.append(fonction)
        return
    acteurs = {a.name: a for a in m.sa.all_components if a.is_actor}
    acteur = acteurs.get(allouee_a) or m.sa.component_pkg.components.create(
        "SystemComponent", name=allouee_a, is_actor=True)
    acteur.allocated_functions.append(fonction)


def _allocations(srd: EtatSRD, c) -> list[str]:
    """Système ou acteurs réalisant la capacité : allocation de ses fonctions et de celles de ses chaînes ; une
    fonction mère compte pour l'allocation de ses sous-fonctions (elle-même n'est pas allouée)."""
    enfants: dict[str, list[str]] = {}
    for f in srd.fonctions:
        if f.parent:
            enfants.setdefault(f.parent, []).append(f.id)
    alloc = {f.id: f.allouee_a for f in srd.fonctions}
    a_voir = list(c.fonctions) + [f for ch in srd.chaines if ch.capacite == c.id for f in ch.fonctions]
    vus, res = set(), []
    while a_voir:
        f = a_voir.pop(0)
        if f in vus or f not in alloc:
            continue
        vus.add(f)
        if f in enfants:
            a_voir += enfants[f]
        elif alloc[f] not in res:
            res.append(alloc[f])
    return res


def _composants_impliques(m, srd: EtatSRD, c) -> list:
    acteurs = {a.name: a for a in m.sa.all_components if a.is_actor}
    return [m.sa.root_component if a == "Systeme" else acteurs[a] for a in _allocations(srd, c)
            if a == "Systeme" or a in acteurs]


def ecrire(srd: EtatSRD, aird_copie: pathlib.Path, titre: str | None = None) -> RapportExport:
    if srd.exigences:
        activer_viewpoints_exigences(aird_copie)
    m = capellambse.MelodyModel(str(aird_copie))
    rap = RapportExport(modele=str(aird_copie))
    if titre:   # racine du modèle affichée dans l'explorateur de Capella (« empty » pour le modèle vide)
        m.project.name = m.project.model_root.name = titre
    obj: dict[str, object] = {}

    def reprendre(e) -> bool:
        if e.uuid_capella:
            try:
                obj[e.id] = m.by_uuid(e.uuid_capella)
            except KeyError:
                raise ValueError(f"{e.id} ({e.nom}) : uuid {e.uuid_capella} absent du modèle cible ; "
                                 "en S3, exporter vers le modèle d'où vient l'entrée") from None
            rap.repris += 1
            return True
        rap.crees += 1
        return False

    def nommer(freres, e) -> str:   # nom libre parmi les frères ; un nom suffixé est repris par l'état exporté
        nom = _nom_libre(freres, e.nom, e.id)
        if nom != e.nom:
            rap.noms[e.id] = nom
        return nom

    # fonctions : parents d'abord, pour que la décomposition existe au moment de créer les enfants ; seules les
    # fonctions feuilles sont allouées (règles Capella DWF_DC_09 et DWF_DC_15 : pas d'allocation d'une fonction mère)
    meres = {f.parent for f in srd.fonctions if f.parent}
    restantes = list(srd.fonctions)
    while restantes:
        pretes = [f for f in restantes if not f.parent or f.parent in obj]
        if not pretes:
            raise ValueError(f"décomposition cyclique : {[f.id for f in restantes]}")
        for f in pretes:
            if not reprendre(f):
                parent = obj[f.parent] if f.parent else m.sa.root_function
                obj[f.id] = parent.functions.create("SystemFunction", name=nommer(parent.functions, f))
                if f.id not in meres:
                    _allouer(m, obj[f.id], f.allouee_a)
            restantes.remove(f)
    # S3 : une fonction feuille importée que l'agent a décomposée devient mère, elle n'est plus allouée
    composants = {c.uuid: c for c in (m.sa.root_component, *m.sa.all_components)}.values()
    for f in srd.fonctions:
        if f.uuid_capella and f.id in meres:
            for comp in composants:
                if obj[f.id].uuid in {a.uuid for a in comp.allocated_functions}:
                    comp.allocated_functions.remove(obj[f.id])

    for x in srd.echanges:
        src, cib = obj[x.source_fct], obj[x.cible_fct]
        if not reprendre(x):
            obj[x.id] = m.sa.root_function.exchanges.create(
                "FunctionalExchange", name=nommer(m.sa.root_function.exchanges, x),
                source=src.outputs.create("FunctionOutputPort", name=_nom_port(src.outputs, "out", x)),
                target=cib.inputs.create("FunctionInputPort", name=_nom_port(cib.inputs, "in", x)))
            continue
        # échange importé rebranché par l'agent (typiquement sur une sous-fonction, règle DCOM_20) : nouveau port
        # sur la nouvelle fonction ; l'ancien port reste, un diagramme du .aird peut le référencer
        if obj[x.id].source.parent.uuid != src.uuid:
            obj[x.id].source = src.outputs.create("FunctionOutputPort", name=_nom_port(src.outputs, "out", x))
        if obj[x.id].target.parent.uuid != cib.uuid:
            obj[x.id].target = cib.inputs.create("FunctionInputPort", name=_nom_port(cib.inputs, "in", x))

    for c in srd.capacites:
        if not reprendre(c):
            obj[c.id] = m.sa.capability_pkg.capabilities.create(
                "Capability", name=nommer(m.sa.capability_pkg.capabilities, c))
        # capacité reprise (S3) : on ajoute seulement les fonctions qu'elle n'implique pas encore
        deja = {f.uuid for f in obj[c.id].involved_functions}
        for f in c.fonctions:   # involved_functions.append produit un xsi:type invalide (ns0:)
            if obj[f].uuid not in deja:
                obj[c.id].function_involvements.create("AbstractFunctionAbstractCapabilityInvolvement",
                                                       involved=obj[f])

    echange_entre = {(x.source_fct, x.cible_fct): x.id for x in srd.echanges}
    echanges = {x.id: x for x in srd.echanges}

    def relier(chaine, ch) -> None:
        """Liens d'implication de la chaîne : ses échanges (cadrage du tuteur, règle DWF_DF_03), sinon, pour une
        chaîne sans échanges, l'échange entre deux fonctions consécutives quand il existe."""
        par_fct = {i.involved.uuid: i for i in chaine.involvements
                   if i.xtype.endswith("FunctionalChainInvolvementFunction")}
        deja = {i.involved.uuid for i in chaine.involvements if i.xtype.endswith("FunctionalChainInvolvementLink")}
        ids = ch.echanges or [echange_entre[p] for p in pairwise(ch.fonctions) if p in echange_entre]
        for xid in ids:
            x = echanges[xid]
            if obj[xid].uuid not in deja:
                chaine.involvements.create("FunctionalChainInvolvementLink", involved=obj[xid],
                                           source=par_fct[obj[x.source_fct].uuid],
                                           target=par_fct[obj[x.cible_fct].uuid])

    for ch in srd.chaines:
        if reprendre(ch):
            # chaîne reprise (S3) : ajouter les fonctions et échanges manquants, sans toucher aux liens existants
            deja = {f.uuid for f in obj[ch.id].involved_functions}
            for f in ch.fonctions:
                if obj[f].uuid not in deja:
                    obj[ch.id].involvements.create("FunctionalChainInvolvementFunction", involved=obj[f])
            relier(obj[ch.id], ch)
            # chaîne importée rattachée à une capacité (correction de CAPACITE_SANS_CHAINE)
            if ch.capacite and obj[ch.id].uuid not in {c.uuid for c in obj[ch.capacite].involved_chains}:
                obj[ch.capacite].chain_involvements.create("FunctionalChainAbstractCapabilityInvolvement",
                                                           involved=obj[ch.id])
            continue
        chaine = m.sa.root_function.functional_chains.create(
            "FunctionalChain", name=nommer(m.sa.root_function.functional_chains, ch))
        for f in ch.fonctions:
            chaine.involvements.create("FunctionalChainInvolvementFunction", involved=obj[f])
        relier(chaine, ch)
        if ch.capacite:
            # idem pour involved_chains.append (mal typé dans capellambse 0.8)
            obj[ch.capacite].chain_involvements.create("FunctionalChainAbstractCapabilityInvolvement",
                                                       involved=chaine)
        obj[ch.id] = chaine

    # Le Système et les acteurs dont une fonction réalise la capacité y sont impliqués (DCOV_07, DWF_CA_08)
    for c in srd.capacites:
        deja = {x.uuid for x in obj[c.id].involved_components}
        for comp in _composants_impliques(m, srd, c):
            if comp.uuid not in deja:
                obj[c.id].involvements.create("CapabilityInvolvement", involved=comp)
                deja.add(comp.uuid)

    if srd.exigences:
        # module et type créés seulement s'il y a quelque chose de nouveau à y mettre (S3 : exigences importées)
        module = type_lien = None
        for r in srd.exigences:
            if not reprendre(r):
                module = module or _module_exigences(m)
                obj[r.id] = module.requirements.create("Requirement", identifier=r.id, long_name=r.nom,
                                                       text=r.texte)
        for lien in srd.liens:
            req, fct = obj[lien.exigence], obj[lien.fonction]
            if fct.uuid not in {rel.target.uuid for rel in req.owned_relations}:   # pas de doublon en S3
                type_lien = type_lien or _type_relation(m)
                req.owned_relations.create("CapellaIncomingRelation", target=fct, type=type_lien)

    # Contraintes (exigences non fonctionnelles) : « Constraint » de la SA, allouée au système, à des capacités,
    # des chaînes ou des fonctions (cadrage du tuteur Thales, 28/09)
    for ct in srd.contraintes:
        if not reprendre(ct):
            obj[ct.id] = m.sa.constraints.create(
                "Constraint", name=ct.nom, description=ct.texte,
                summary=f"{ct.id}" + (f" (exigence d'origine {ct.origine})" if ct.origine else ""))
        deja = {e.uuid for e in obj[ct.id].constrained_elements}
        for el in ct.elements:
            cible = m.sa.root_component if el == SYSTEME else obj[el]
            if cible.uuid not in deja:
                obj[ct.id].constrained_elements.append(cible)

    m.save()
    rap.uuids = {k: v.uuid for k, v in obj.items()}
    rap.erreurs = relire(srd, aird_copie, rap.uuids)
    if rap.noms:
        rap.notes.append("nom suffixé de l'identifiant (un élément voisin porte déjà ce nom, règle Capella I_19) : "
                         + ", ".join(f"{i} « {n} »" for i, n in rap.noms.items()))
    return rap


def relire(srd: EtatSRD, aird: pathlib.Path, uuids: dict[str, str]) -> list[str]:
    """Recharge la copie et vérifie chaque élément et chaque lien exigence-fonction (critère 2)."""
    m = capellambse.MelodyModel(str(aird))
    erreurs = []
    for id_, uid in uuids.items():
        try:
            o = m.by_uuid(uid)
        except KeyError:
            erreurs.append(f"{id_} ({uid}) introuvable après relecture")
            continue
        couche = type(o).__module__.rsplit(".", 1)[-1]
        if couche in COUCHES_INTERDITES:
            erreurs.append(f"{id_} écrit comme {type(o).__name__} ({couche.upper()}) au lieu de la SA")
    for r in srd.exigences:
        if r.id not in uuids:
            continue
        cibles = {rel.target.uuid for rel in m.by_uuid(uuids[r.id]).relations}
        for lien in (l for l in srd.liens if l.exigence == r.id):
            if uuids.get(lien.fonction) not in cibles:
                erreurs.append(f"lien {r.id} -> {lien.fonction} absent après relecture")
    for x in srd.echanges:   # extrémités, y compris d'un échange importé rebranché
        if x.id in uuids:
            e = m.by_uuid(uuids[x.id])
            if (e.source.parent.uuid, e.target.parent.uuid) != (uuids.get(x.source_fct), uuids.get(x.cible_fct)):
                erreurs.append(f"{x.id} ne relie pas {x.source_fct} à {x.cible_fct} après relecture")
    alloues = {a.uuid for comp in (m.sa.root_component, *m.sa.all_components) for a in comp.allocated_functions}
    erreurs += [f"{f.id} est décomposée mais encore allouée (règles Capella DWF_DC_09 et DWF_DC_15)"
                for f in srd.fonctions if f.id in {g.parent for g in srd.fonctions} and uuids.get(f.id) in alloues]
    for c in srd.capacites:
        if c.id in uuids:
            impliquees = {f.uuid for f in m.by_uuid(uuids[c.id]).involved_functions}
            erreurs += [f"{c.id} n'implique pas {f}" for f in c.fonctions if uuids.get(f) not in impliquees]
    for ct in srd.contraintes:
        if ct.id in uuids:
            contraints = {e.uuid for e in m.by_uuid(uuids[ct.id]).constrained_elements}
            for el in ct.elements:
                attendu = m.sa.root_component.uuid if el == SYSTEME else uuids.get(el)
                if attendu not in contraints:
                    erreurs.append(f"{ct.id} ne contraint pas {el} après relecture")
    for ch in srd.chaines:
        if ch.id in uuids:
            dans_chaine = {f.uuid for f in m.by_uuid(uuids[ch.id]).involved_functions}
            erreurs += [f"{ch.id} n'implique pas {f}" for f in ch.fonctions if uuids.get(f) not in dans_chaine]
            if ch.capacite and uuids[ch.id] not in {x.uuid for x in m.by_uuid(uuids[ch.capacite]).involved_chains}:
                erreurs.append(f"{ch.capacite} n'implique pas la chaîne {ch.id}")
            dans_liens = {x.uuid for x in m.by_uuid(uuids[ch.id]).involved_links}
            erreurs += [f"{ch.id} n'implique pas l'échange {x}" for x in ch.echanges if uuids.get(x) not in dans_liens]
    for c in srd.capacites:
        if c.id in uuids:
            impliques = {x.name if x.is_actor else "Systeme" for x in m.by_uuid(uuids[c.id]).involved_components}
            erreurs += [f"{c.id} n'implique pas {a}" for a in _allocations(srd, c) if a not in impliques]
    return erreurs


def exporter(srd: EtatSRD, aird: str | pathlib.Path, dossier: str | pathlib.Path, nom: str | None = None,
             titre: str | None = None, diagrammes: bool | None = None) -> RapportExport:
    """nom : nom du projet et des fichiers de la copie ; titre : nom de la racine du modèle (hors S3, où le modèle
    de l'ingénieur garde le sien). diagrammes : écrire le [SAB] et le [SDFB] dans la copie (None : selon
    CAPELLA_DIAGRAMMES) ; un échec n'invalide pas l'export, le .aird reste celui d'avant."""
    rap = ecrire(srd, copier_modele(pathlib.Path(aird), pathlib.Path(dossier), nom), titre)
    from sf5 import diagrammes_capella
    if rap.ok and (diagrammes_capella.actif() if diagrammes is None else diagrammes):
        try:
            rap.diagrammes = diagrammes_capella.ajouter(srd, pathlib.Path(rap.modele), rap.uuids)
            rap.notes.append(f"diagrammes écrits dans la copie (essai) : {', '.join(rap.diagrammes)}")
        except Exception as e:
            rap.notes.append(f"diagrammes non écrits, copie laissée sans diagramme : {type(e).__name__}: {e}")
    return rap


CAS_PUBLICS = pathlib.Path(__file__).resolve().parent.parent / "cas"   # modèles de référence du dépôt


def sauvegarder(aird: pathlib.Path, dossier: pathlib.Path) -> pathlib.Path:
    """Copie complète du projet avant import direct : dossier/sauvegarde_<projet>_<date>."""
    src = aird.resolve().parent
    horodatage = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = (dossier / f"sauvegarde_{src.name}_{horodatage}").resolve()
    if src in dst.parents:
        raise ValueError(f"la sauvegarde {dst} doit être hors du projet {src}")
    shutil.copytree(src, dst)
    return dst


def exporter_en_place(srd: EtatSRD, aird: str | pathlib.Path, dossier: str | pathlib.Path) -> RapportExport:
    """Import automatique dans le projet de l'ingénieur, après sauvegarde. Refusé sur les modèles du dépôt.
    Si l'écriture échoue, le projet est restauré depuis la sauvegarde avant de propager l'erreur."""
    aird = pathlib.Path(aird).resolve()
    if not aird.is_file():
        raise ValueError(f"modèle introuvable : {aird}")
    # samefile : sur un système de fichiers insensible à la casse (macOS, Windows), « CAS/ » désigne aussi cas/
    if any(p.is_dir() and os.path.samefile(p, CAS_PUBLICS) for p in aird.parents):
        raise ValueError(f"import direct refusé sur un modèle de référence du dépôt ({aird}) : utiliser la copie")
    dossier = pathlib.Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    sauvegarde = sauvegarder(aird, dossier)
    try:
        rap = ecrire(srd, aird)
    except Exception:
        # écriture interrompue (le .afm est modifié avant le modèle) : le projet reprend son état d'avant
        shutil.copytree(sauvegarde, aird.parent, dirs_exist_ok=True)
        raise
    rap.sauvegarde = str(sauvegarde)
    return rap


if __name__ == "__main__":
    etat = EtatSRD.model_validate_json(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    en_place = "--en-place" in sys.argv[4:]
    r = (exporter_en_place if en_place else exporter)(etat, sys.argv[2], sys.argv[3])
    print(f"{'Projet modifié' if en_place else 'Copie'} : {r.modele}\n{r.crees} éléments créés, {r.repris} repris")
    if r.sauvegarde:
        print(f"Sauvegarde : {r.sauvegarde}")
    print("\n".join(r.erreurs) or "Relecture OK")
    print("\n".join(r.notes))
    sys.exit(0 if r.ok else 1)
