"""SF5 : écrire l'état approuvé dans une COPIE du modèle Capella via capellambse, puis relire la copie.

Le modèle d'origine n'est jamais modifié. Les éléments qui ont déjà un uuid_capella (S3) sont repris
tels quels (une capacité ou une chaîne reprise reçoit les nouvelles fonctions qui lui sont ajoutées ;
les liens existants d'une chaîne reprise ne sont pas modifiés) ; les autres sont créés dans la couche SA. Limite connue : le .aird n'est pas mis à jour,
les éléments créés n'apparaissent dans aucun diagramme (à créer dans Capella).
Exigences non fonctionnelles (consigne du tuteur) : écrites comme Constraint de la SA, avec pour éléments contraints
le Système, des capacités, des chaînes ou des fonctions ; capellambse 0.8 n'écrit pas le texte d'une
OpaqueExpression (mapping muet, attributs bodies/languages en erreur) : on ajoute ses balises XML nous-mêmes.
Toujours passer le type à create() : sans lui, capellambse 0.8 crée par exemple une LogicalFunction (LA)
sous la fonction racine SA. relire() vérifie que chaque élément écrit appartient bien à la couche SA.
Usage : python -m sf5.export_capella etat_approuve.json "modele.aird" dossier_sortie
"""
from __future__ import annotations
import html
import pathlib
import re
import shutil
import unicodedata
import sys
import uuid
import warnings
from xml.etree import ElementTree
from dataclasses import dataclass, field
import capellambse
from capellambse.metamodel import capellacore
from lxml import etree
from sf3.etat import EtatSRD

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


@dataclass
class RapportExport:
    modele: str                                          # .aird de la copie écrite
    uuids: dict[str, str] = field(default_factory=dict)  # ID EtatSRD -> uuid Capella
    crees: int = 0
    repris: int = 0
    erreurs: list[str] = field(default_factory=list)     # relecture de la copie

    @property
    def ok(self) -> bool:
        return not self.erreurs


MOTS_VIDES = {"le", "la", "les", "de", "des", "du", "d", "l", "un", "une", "et", "pour", "a", "au", "aux", "en",
              "sur", "par", "avec", "qui", "que", "dans", "systeme", "doit", "doivent", "etre", "the", "of", "for"}


def nom_projet(texte: str, run: str, mots: int = 3) -> str:
    """Nom de projet Capella lisible tiré de la demande : « Drone de surveillance autonome pour... » et le run
    6122dfdb donnent drone_surveillance_autonome_6122dfdb (sans accent ni espace, unique par run)."""
    ascii_ = unicodedata.normalize("NFKD", texte.lower()).encode("ascii", "ignore").decode()
    utiles = [w for w in re.findall(r"[a-z0-9]+", ascii_) if w not in MOTS_VIDES and len(w) > 1]
    return "_".join(utiles[:mots] + [run]) if utiles else f"modele_{run}"


def copier_modele(aird: pathlib.Path, dossier: pathlib.Path, nom: str | None = None) -> pathlib.Path:
    """Copie le dossier du projet Capella dans dossier/<nom> (nom du dossier d'origine par défaut). Avec un nom,
    les fichiers du modèle sont renommés <nom>.aird, .capella, .afm (sauf modèle fragmenté, laissé tel quel).
    Refuse d'écrire dans l'original."""
    src = aird.resolve().parent
    dst = (dossier / (nom or src.name)).resolve()
    if dst == src or src in dst.parents:
        raise ValueError(f"la copie {dst} doit être hors du modèle d'origine {src}")
    if dst.exists():
        raise FileExistsError(f"{dst} existe déjà")
    shutil.copytree(src, dst)
    if not nom or nom == aird.stem or any(dst.rglob("*.capellafragment")):
        return dst / aird.name
    stem = aird.stem
    for f in list(dst.iterdir()):   # empty.aird, empty.capella, empty.afm (et leurs .license)
        if f.name.startswith(f"{stem}."):
            f.rename(dst / f"{nom}{f.name[len(stem):]}")
    nouveau = dst / f"{nom}.aird"
    texte = nouveau.read_text(encoding="utf-8")   # le .aird référence le .capella et le .afm par leur nom
    for ext in (".capella", ".afm"):
        texte = re.sub(rf'(?<![\w.-]){re.escape(stem + ext)}(?=[<#"])', nom + ext, texte)
    nouveau.write_text(texte, encoding="utf-8")
    return nouveau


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


def _type_relation(m):
    for t in m.sa.all_relation_types:
        if t.long_name == NOM_RELATION:
            return t
    dossier = m.sa.requirement_types_folders.create("CapellaTypesFolder", long_name=NOM_TYPES)
    return dossier.types.create("RelationType", long_name=NOM_RELATION)


def _module_exigences(m):
    for mod in m.sa.requirement_modules:
        if mod.long_name == NOM_MODULE:
            return mod
    return m.sa.requirement_modules.create("CapellaModule", long_name=NOM_MODULE)


def _creer_contrainte(m, r):
    """Constraint de la SA nommée « REQ-nnn nom », texte de l'exigence en spécification (linkedText, HTML)."""
    c = m.sa.constraints.create("Constraint", name=f"{r.id} {r.nom}")
    spec = capellacore.Constraint.specification.wrapped.__get__(c, type(c)).create("OpaqueExpression")
    etree.SubElement(spec._element, "bodies").text = html.escape(r.texte, quote=False)
    etree.SubElement(spec._element, "languages").text = "capella:linkedText"
    return c


def texte_contrainte(c) -> str:
    """Texte brut d'une Constraint (spécification linkedText), vide si absente."""
    spec = c.specification
    try:
        return html.unescape(str(spec["capella:linkedText"])) if spec is not None else ""
    except (KeyError, TypeError):
        return ""


def elements_contraints(srd: EtatSRD) -> dict[str, list[str]]:
    """Exigence non fonctionnelle -> éléments contraints ("Systeme" ou ID). Un lien vers une fonction, s'il
    en reste un sur une exigence non fonctionnelle, vaut contrainte sur cette fonction."""
    nf = {r.id for r in srd.exigences if r.nature == "non_fonctionnelle"}
    res: dict[str, list[str]] = {r: [] for r in nf}
    for exigence, element in ([(c.exigence, c.element) for c in srd.contraintes]
                              + [(l.exigence, l.fonction) for l in srd.liens]):
        if exigence in nf and element not in res[exigence]:
            res[exigence].append(element)
    return res


def _nom_port(ports, sens: str, x) -> str:
    """« out <échange> », suffixé de l'identifiant si la fonction a déjà un port de ce nom (règle Capella I_19 :
    deux éléments de même nom dans une fonction, cas de deux échanges homonymes)."""
    nom = f"{sens} {x.nom}"
    return nom if nom not in {p.name for p in ports} else f"{nom} ({x.id})"


def _allouer(m, fonction, allouee_a: str) -> None:
    if allouee_a == "Systeme":
        m.sa.root_component.allocated_functions.append(fonction)
        return
    acteurs = {a.name: a for a in m.sa.all_components if a.is_actor}
    acteur = acteurs.get(allouee_a) or m.sa.component_pkg.components.create(
        "SystemComponent", name=allouee_a, is_actor=True)
    acteur.allocated_functions.append(fonction)


def ecrire(srd: EtatSRD, aird_copie: pathlib.Path, titre: str | None = None) -> RapportExport:
    fonctionnelles = [r for r in srd.exigences if r.nature == "fonctionnelle"]
    if fonctionnelles:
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
                obj[f.id] = parent.functions.create("SystemFunction", name=f.nom)
                if f.id not in meres:
                    _allouer(m, obj[f.id], f.allouee_a)
            restantes.remove(f)

    for x in srd.echanges:
        if not reprendre(x):
            src, cib = obj[x.source_fct], obj[x.cible_fct]
            obj[x.id] = m.sa.root_function.exchanges.create(
                "FunctionalExchange", name=x.nom,
                source=src.outputs.create("FunctionOutputPort", name=_nom_port(src.outputs, "out", x)),
                target=cib.inputs.create("FunctionInputPort", name=_nom_port(cib.inputs, "in", x)))

    for c in srd.capacites:
        if not reprendre(c):
            obj[c.id] = m.sa.capability_pkg.capabilities.create("Capability", name=c.nom)
        # capacité reprise (S3) : on ajoute seulement les fonctions qu'elle n'implique pas encore
        deja = {f.uuid for f in obj[c.id].involved_functions}
        for f in c.fonctions:   # involved_functions.append produit un xsi:type invalide (ns0:)
            if obj[f].uuid not in deja:
                obj[c.id].function_involvements.create("AbstractFunctionAbstractCapabilityInvolvement",
                                                       involved=obj[f])

    echange_entre = {(x.source_fct, x.cible_fct): obj[x.id] for x in srd.echanges}
    for ch in srd.chaines:
        if reprendre(ch):
            # chaîne reprise (S3) : ajouter les fonctions manquantes, sans toucher aux liens existants
            deja = {f.uuid for f in obj[ch.id].involved_functions}
            for f in ch.fonctions:
                if obj[f].uuid not in deja:
                    obj[ch.id].involvements.create("FunctionalChainInvolvementFunction", involved=obj[f])
            continue
        chaine = m.sa.root_function.functional_chains.create("FunctionalChain", name=ch.nom)
        involv = [chaine.involvements.create("FunctionalChainInvolvementFunction", involved=obj[f])
                  for f in ch.fonctions]
        for (a, b), (ia, ib) in zip(zip(ch.fonctions, ch.fonctions[1:]), zip(involv, involv[1:])):
            if (a, b) in echange_entre:
                chaine.involvements.create("FunctionalChainInvolvementLink",
                                           involved=echange_entre[(a, b)], source=ia, target=ib)
        if ch.capacite:
            # idem pour involved_chains.append (mal typé dans capellambse 0.8)
            obj[ch.capacite].chain_involvements.create("FunctionalChainAbstractCapabilityInvolvement",
                                                       involved=chaine)
        obj[ch.id] = chaine

    if fonctionnelles:
        module, type_lien = _module_exigences(m), _type_relation(m)
        for r in fonctionnelles:
            if not reprendre(r):
                obj[r.id] = module.requirements.create("Requirement", identifier=r.id, long_name=r.nom,
                                                       text=r.texte)
        ids_f = {r.id for r in fonctionnelles}
        for lien in (l for l in srd.liens if l.exigence in ids_f):
            req, fct = obj[lien.exigence], obj[lien.fonction]
            if fct.uuid not in {rel.target.uuid for rel in req.owned_relations}:   # pas de doublon en S3
                req.owned_relations.create("CapellaIncomingRelation", target=fct, type=type_lien)

    for r_id, elements in elements_contraints(srd).items():
        r = next(r for r in srd.exigences if r.id == r_id)
        if not reprendre(r):
            obj[r_id] = _creer_contrainte(m, r)
        elif not isinstance(obj[r_id], capellacore.Constraint):
            raise ValueError(f"{r_id} est un {type(obj[r_id]).__name__} dans le modèle, pas une Constraint : "
                             "une exigence importée ne change pas de nature")
        deja = {e.uuid for e in obj[r_id].constrained_elements}
        for el in elements:
            cible = m.sa.root_component if el == "Systeme" else obj[el]
            if cible.uuid not in deja:
                obj[r_id].constrained_elements.append(cible)

    m.save()
    rap.uuids = {k: v.uuid for k, v in obj.items()}
    rap.erreurs = relire(srd, aird_copie, rap.uuids)
    return rap


def relire(srd: EtatSRD, aird: pathlib.Path, uuids: dict[str, str]) -> list[str]:
    """Recharge la copie et vérifie chaque élément et chaque lien exigence-fonction (critère 2)."""
    m = capellambse.MelodyModel(str(aird))
    erreurs = []
    for id_, uuid in uuids.items():
        try:
            o = m.by_uuid(uuid)
        except KeyError:
            erreurs.append(f"{id_} ({uuid}) introuvable après relecture")
            continue
        couche = type(o).__module__.rsplit(".", 1)[-1]
        if couche in COUCHES_INTERDITES:
            erreurs.append(f"{id_} écrit comme {type(o).__name__} ({couche.upper()}) au lieu de la SA")
    for r_id, elements in elements_contraints(srd).items():
        if r_id not in uuids:
            continue
        c = m.by_uuid(uuids[r_id])
        if not isinstance(c, capellacore.Constraint):
            erreurs.append(f"{r_id} écrit comme {type(c).__name__} au lieu d'une Constraint")
            continue
        contraints = {e.uuid for e in c.constrained_elements}
        for el in elements:
            if (m.sa.root_component.uuid if el == "Systeme" else uuids.get(el)) not in contraints:
                erreurs.append(f"contrainte {r_id} -> {el} absente après relecture")
    for r in srd.exigences:
        if r.id not in uuids or r.nature != "fonctionnelle":
            continue
        cibles = {rel.target.uuid for rel in m.by_uuid(uuids[r.id]).relations}
        for lien in (l for l in srd.liens if l.exigence == r.id):
            if uuids.get(lien.fonction) not in cibles:
                erreurs.append(f"lien {r.id} -> {lien.fonction} absent après relecture")
    for c in srd.capacites:
        if c.id in uuids:
            impliquees = {f.uuid for f in m.by_uuid(uuids[c.id]).involved_functions}
            erreurs += [f"{c.id} n'implique pas {f}" for f in c.fonctions if uuids.get(f) not in impliquees]
    for ch in srd.chaines:
        if ch.id in uuids:
            dans_chaine = {f.uuid for f in m.by_uuid(uuids[ch.id]).involved_functions}
            erreurs += [f"{ch.id} n'implique pas {f}" for f in ch.fonctions if uuids.get(f) not in dans_chaine]
            if ch.capacite and uuids[ch.id] not in {x.uuid for x in m.by_uuid(uuids[ch.capacite]).involved_chains}:
                erreurs.append(f"{ch.capacite} n'implique pas la chaîne {ch.id}")
    return erreurs


def exporter(srd: EtatSRD, aird: str | pathlib.Path, dossier: str | pathlib.Path, nom: str | None = None,
             titre: str | None = None) -> RapportExport:
    """nom : nom du projet et des fichiers de la copie ; titre : nom de la racine du modèle (hors S3, où le modèle
    de l'ingénieur garde le sien)."""
    return ecrire(srd, copier_modele(pathlib.Path(aird), pathlib.Path(dossier), nom), titre)


if __name__ == "__main__":
    etat = EtatSRD.model_validate_json(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    r = exporter(etat, sys.argv[2], sys.argv[3])
    print(f"Copie : {r.modele}\n{r.crees} éléments créés, {r.repris} repris")
    print("\n".join(r.erreurs) or "Relecture OK")
    sys.exit(0 if r.ok else 1)
