"""SF3 : contrôler liens et incohérences.

Niveau 1 Structure  -> bloquant (proposition invalide ; une référence à un élément inexistant en fait partie :
                       elle ne peut pas être écrite dans Capella, l'ingénieur ne doit donc pas pouvoir l'approuver)
Niveau 2 Traçabilité -> correction demandée à l'agent
Niveau 3 Sens métier -> hors code, revue de l'ingénieur (SF4)
"""
from __future__ import annotations
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal
from pydantic import ValidationError
from .etat import SYSTEME, EtatSRD, Scenario

Niveau = Literal["structure", "tracabilite"]


@dataclass
class Anomalie:
    niveau: Niveau
    code: str
    element: str
    message: str


@dataclass
class Rapport:
    anomalies: list[Anomalie]

    @property
    def bloquant(self) -> bool:
        return any(a.niveau == "structure" for a in self.anomalies)

    @property
    def correction_demandee(self) -> bool:
        return any(a.niveau == "tracabilite" for a in self.anomalies)

    @property
    def ok(self) -> bool:
        return not self.anomalies

    def pour_agent(self) -> str:
        """Texte renvoyé à l'agent lors de la boucle de correction."""
        return "\n".join(f"[{a.code}] {a.element}: {a.message}" for a in self.anomalies)


def charger(json_brut: str) -> tuple[EtatSRD | None, Rapport]:
    """Parse la sortie JSON d'un agent. Échec de format = anomalie bloquante."""
    try:
        return EtatSRD.model_validate_json(json_brut), Rapport([])
    except ValidationError as e:
        anos = [Anomalie("structure", "FORMAT", ".".join(map(str, err["loc"])), err["msg"])
                for err in e.errors()]
        return None, Rapport(anos)


def feuilles_sous(f: str, enfants: dict[str, list[str]]) -> list[str]:
    """Fonctions feuilles descendant de f, dans l'ordre du modèle (une boucle de décomposition est ignorée)."""
    feuilles, vus, pile = [], {f}, list(reversed(enfants.get(f, [])))
    while pile:
        g = pile.pop()
        if g in vus:
            continue
        vus.add(g)
        if enfants.get(g):
            pile += reversed(enfants[g])
        else:
            feuilles.append(g)
    return feuilles


def controler(etat: EtatSRD, uuids_modele: set[str] | None = None,
              importe: EtatSRD | None = None, fournies: int | Sequence[str] = 0) -> Rapport:
    """importe : modèle d'entrée (S3), dont chaque élément doit être conservé par la proposition.
    fournies : exigences fournies en entrée (textes, ou leur nombre), numérotées REQ-001... ; chacune doit être
    reprise, avec son texte quand il est donné."""
    textes_fournis = [] if isinstance(fournies, int) else list(fournies)
    nb_fournies = fournies if isinstance(fournies, int) else len(textes_fournis)
    anos: list[Anomalie] = []
    tous = etat.capacites + etat.fonctions + etat.echanges + etat.chaines + etat.exigences + etat.contraintes

    # Niveau 1 : structure
    for id_, n in Counter(e.id for e in tous).items():
        if n > 1:
            anos.append(Anomalie("structure", "DOUBLON_ID", id_, f"identifiant présent {n} fois"))
    prefixes = {"capacites": "CAP", "fonctions": "FCT", "echanges": "EXC", "chaines": "CHN", "exigences": "REQ",
                "contraintes": "CTR"}
    for champ, pfx in prefixes.items():
        for e in getattr(etat, champ):
            if not e.id.startswith(pfx):
                anos.append(Anomalie("structure", "MAUVAIS_PREFIXE", e.id, f"attendu {pfx}-xxx dans {champ}"))
    if uuids_modele is not None:
        for e in tous:
            if e.uuid_capella and e.uuid_capella not in uuids_modele:
                anos.append(Anomalie("structure", "UUID_INCONNU", e.id,
                                     f"uuid {e.uuid_capella} absent du modèle Capella"))

    if not any(f.allouee_a == SYSTEME for f in etat.fonctions):
        anos.append(Anomalie("structure", "SA_VIDE", SYSTEME, "aucune fonction allouée au Système : produis la SA"))

    # Niveau 2 : traçabilité
    fct_ids = {f.id for f in etat.fonctions}
    echanges = {x.id: x for x in etat.echanges}
    meres = {f.parent for f in etat.fonctions if f.parent}
    noms = {f.id: f.nom for f in etat.fonctions}
    enfants: dict[str, list[str]] = {}
    for f in etat.fonctions:
        if f.parent:
            enfants.setdefault(f.parent, []).append(f.id)
    req_ids = {r.id for r in etat.exigences}
    for c in etat.capacites:
        if not c.fonctions:
            anos.append(Anomalie("tracabilite", "CAPACITE_VIDE", c.id, "aucune fonction impliquée"))
        for f in c.fonctions:
            if f not in fct_ids:
                anos.append(Anomalie("structure", "REF_INCONNUE", c.id, f"fonction {f} inexistante"))
    for x in etat.echanges:
        for f in (x.source_fct, x.cible_fct):
            if f not in fct_ids:
                anos.append(Anomalie("structure", "REF_INCONNUE", x.id, f"fonction {f} inexistante"))
        if x.source_fct == x.cible_fct:
            # règle Capella DCOM_23. « source et cible identiques » ne disait pas quoi changer : 29/11, AIDA S2 avec
            # gemini-lite, 2 boucles inchangées sur 4 tours, puis 2 erreurs DCOM_23 à la validation Capella
            anos.append(Anomalie("tracabilite", "BOUCLE", x.id,
                                 f"« {x.nom} » relie {x.source_fct} « {noms.get(x.source_fct, '?')} » à elle-même "
                                 "(Capella refuse un échange en boucle, règle DCOM_23) : remplace source_fct ou "
                                 "cible_fct par l'identifiant de l'autre fonction, du Système ou d'un acteur, qui "
                                 f"produit ou utilise « {x.nom} », "
                                 "ou supprime l'échange s'il reste interne à cette fonction"))
        # règle Capella DCOM_20 : un échange relie des fonctions feuilles, jamais une fonction décomposée. Le message
        # nomme l'extrémité à changer et les feuilles candidates : sans elles, codestral ne corrigeait jamais
        # (15/10 : 5 anomalies inchangées sur 4 tours, 3 démos Drone S2 sur 3 refusées par Capella)
        for champ, f in (("source_fct", x.source_fct), ("cible_fct", x.cible_fct)):
            if f in meres:
                candidates = ", ".join(f"{c} « {noms[c]} »" for c in feuilles_sous(f, enfants))
                anos.append(Anomalie("tracabilite", "ECHANGE_FONCTION_MERE", x.id,
                                     f"{champ} = {f} « {noms.get(f, '?')} », fonction décomposée (Capella refuse "
                                     f"l'échange, règle DCOM_20) : remplace {champ} par celle de ses sous-fonctions "
                                     f"feuilles qui {'produit' if champ == 'source_fct' else 'utilise'} "
                                     f"« {x.nom} » : {candidates}"))
    cap_ids = {c.id for c in etat.capacites}
    parents = {f.id: f.parent for f in etat.fonctions}
    for f in etat.fonctions:
        if f.parent and f.parent not in fct_ids:
            anos.append(Anomalie("structure", "REF_INCONNUE", f.id, f"parent {f.parent} inexistant"))
        # une fonction ne peut pas être sa propre ancêtre : l'export ne saurait pas dans quel ordre la créer
        vus, p = {f.id}, f.parent
        while p in parents and p not in vus:
            vus.add(p)
            p = parents[p]
        if p == f.id:
            anos.append(Anomalie("structure", "DECOMPOSITION_CYCLIQUE", f.id,
                                 "la fonction est sa propre ancêtre (parent en boucle) : corrige les parents"))
    for ch in etat.chaines:
        if len(ch.fonctions) < 2:
            anos.append(Anomalie("tracabilite", "CHAINE_COURTE", ch.id, "moins de 2 fonctions"))
        for f in ch.fonctions:
            if f not in fct_ids:
                anos.append(Anomalie("structure", "REF_INCONNUE", ch.id, f"fonction {f} inexistante"))
        if ch.capacite and ch.capacite not in cap_ids:
            anos.append(Anomalie("structure", "REF_INCONNUE", ch.id, f"capacité {ch.capacite} inexistante"))
        # Cadrage Thales : une chaîne appelle des fonctions et des échanges (règle Capella DWF_DF_03). Pas de
        # contrôle de continuité : le modèle IFE officiel a des chaînes dont une fonction n'est reliée par aucun
        # de leurs échanges.
        for x in ch.echanges:
            if x not in echanges:
                anos.append(Anomalie("structure", "REF_INCONNUE", ch.id, f"échange {x} inexistant"))
            elif not {echanges[x].source_fct, echanges[x].cible_fct} <= set(ch.fonctions):
                anos.append(Anomalie("structure", "CHAINE_ECHANGE_HORS", ch.id,
                                     f"{x} relie {echanges[x].source_fct} à {echanges[x].cible_fct} : ajoute ces "
                                     "fonctions à la chaîne ou retire l'échange"))
        if len(ch.fonctions) >= 2 and not ch.echanges:
            anos.append(Anomalie("tracabilite", "CHAINE_SANS_ECHANGE", ch.id,
                                 "aucun échange ne relie deux de ses fonctions : ajoute l'échange qui relie "
                                 "ses fonctions consécutives (source puis cible)"))
    for l in etat.liens:
        if l.exigence not in req_ids:
            anos.append(Anomalie("structure", "REF_INCONNUE", l.exigence, "exigence inexistante"))
        if l.fonction not in fct_ids:
            anos.append(Anomalie("structure", "REF_INCONNUE", l.exigence, f"fonction {l.fonction} inexistante"))
    exig_liees = {l.exigence for l in etat.liens}
    for r in etat.exigences:
        if r.id not in exig_liees:
            anos.append(Anomalie("tracabilite", "EXIGENCE_ORPHELINE", r.id, "aucune fonction source"))
    # Contraintes (exigences non fonctionnelles) : allouées au système, à des capacités, chaînes ou fonctions
    cibles = {SYSTEME} | fct_ids | cap_ids | {ch.id for ch in etat.chaines}
    for ct in etat.contraintes:
        if not ct.elements:
            anos.append(Anomalie("tracabilite", "CONTRAINTE_NON_ALLOUEE", ct.id,
                                 "à allouer au système (\"Systeme\"), à une capacité, une chaîne ou une fonction"))
        for el in ct.elements:
            if el not in cibles:
                anos.append(Anomalie("structure", "REF_INCONNUE", ct.id, f"élément contraint {el} inexistant"))
    # Cadrage Thales : une capacité est décrite par des chaînes fonctionnelles
    decrites = {ch.capacite for ch in etat.chaines if ch.capacite}
    for c in etat.capacites:
        if c.id not in decrites:
            anos.append(Anomalie("tracabilite", "CAPACITE_SANS_CHAINE", c.id,
                                 "aucune chaîne fonctionnelle ne décrit cette capacité"))
    fct_utilisees = ({f for c in etat.capacites for f in c.fonctions} | {l.fonction for l in etat.liens}
                     | {e for ct in etat.contraintes for e in ct.elements}
                     | {f for ch in etat.chaines for f in ch.fonctions}
                     | {f.parent for f in etat.fonctions if f.parent})
    for f in etat.fonctions:
        if f.id not in fct_utilisees:
            anos.append(Anomalie("tracabilite", "FONCTION_ORPHELINE", f.id,
                                 "ni capacité ni exigence ne la référence"))
    # Règle ARCADIA : une interface avec un acteur est un échange fonctionnel, pas une fonction « Échanger ... »
    for f in etat.fonctions:
        if f.allouee_a == "Systeme" and f.nom.strip().lower().startswith(("échanger", "echanger")):
            anos.append(Anomalie("tracabilite", "FONCTION_ECHANGE", f.id,
                                 f"« {f.nom} » décrit une interface, pas une fonction : supprime-la, remplace-la par "
                                 "des échanges fonctionnels entre la fonction de l'acteur et la fonction du Système "
                                 "qui produit ou utilise l'information, et relie ses exigences à cette fonction"))
    # S1 : sans exigence fournie, la consigne « sous-fonctions quand une exigence vise un détail » ne donnait qu'un
    # niveau (recette Windows du 24/11) ; le cadrage du tuteur demande des fonctions SA sur deux niveaux
    systeme = [f for f in etat.fonctions if f.allouee_a == SYSTEME]
    if etat.scenario is Scenario.S1 and systeme and not any(f.parent for f in systeme):
        anos.append(Anomalie("tracabilite", "DECOMPOSITION_ABSENTE", SYSTEME,
                             f"SA sur un seul niveau ({len(systeme)} fonctions du Système, aucune sous-fonction) : "
                             "décompose chaque fonction principale qui regroupe plusieurs actions en 2 à 5 "
                             "sous-fonctions (parent = son identifiant) et rebranche ses échanges sur ces "
                             "sous-fonctions"))
    req_ids = {r.id for r in etat.exigences} | {ct.origine for ct in etat.contraintes if ct.origine}
    anos += [Anomalie("tracabilite", "EXIGENCE_FOURNIE_ABSENTE", f"REQ-{i:03d}",
                      "exigence fournie absente de la proposition : reprends-la avec cet identifiant")
             for i in range(1, nb_fournies + 1) if f"REQ-{i:03d}" not in req_ids]
    for r in etat.exigences:   # le texte d'une exigence fournie est celui de l'ingénieur (reformulations légères
        m = re.fullmatch(r"REQ-(\d{3,})", r.id)   # déjà rétablies par sf3.reparation)
        i = int(m.group(1)) if m else 0
        if 1 <= i <= len(textes_fournis) and " ".join(r.texte.split()) != " ".join(textes_fournis[i - 1].split()):
            anos.append(Anomalie("tracabilite", "EXIGENCE_FOURNIE_MODIFIEE", r.id,
                                 f"texte différent de l'exigence fournie {r.id} (« {textes_fournis[i - 1][:80]} ») : "
                                 "reprends son texte mot pour mot, ou corrige l'identifiant"))
    if importe is not None:
        anos += controler_conservation(etat, importe)
    return Rapport(anos)


def _normal(element: object, champ: str) -> str:
    """Valeur d'un champ, espaces normalisés (un double espace n'est pas une modification)."""
    return " ".join(str(getattr(element, champ)).split())


def controler_conservation(etat: EtatSRD, importe: EtatSRD) -> list[Anomalie]:
    """S3 : l'agent complète le modèle, il ne supprime aucun élément existant ni aucun lien exigence-fonction, et
    ne change pas le texte d'une exigence ou d'une contrainte importée (niveau traçabilité). Un élément importé
    garde son uuid Capella et l'export le reprend tel quel : un identifiant réutilisé pour une autre exigence
    rattacherait ses liens à l'exigence existante du modèle."""
    anos = []
    for champ in ("capacites", "fonctions", "echanges", "chaines", "exigences", "contraintes"):
        presents = {e.id: e for e in getattr(etat, champ)}
        for e in getattr(importe, champ):
            p = presents.get(e.id)
            if p is None:
                anos.append(Anomalie("tracabilite", "ELEMENT_IMPORTE_SUPPRIME", e.id,
                                     f"élément du modèle d'entrée ({e.nom}) absent de la proposition"))
                continue
            # l'export reprend l'élément importé tel quel (seules ses nouvelles fonctions, sa désallocation s'il
            # devient mère et les extrémités d'un échange rebranché sont écrites) : ces changements n'iraient pas
            # dans Capella
            changes = [c for c in ("nom", "texte", "parent", "allouee_a")
                       if hasattr(e, c) and _normal(e, c) != _normal(p, c)]
            if changes:
                anos.append(Anomalie("tracabilite", "ELEMENT_IMPORTE_MODIFIE", e.id,
                                     f"{', '.join(changes)} différent(s) du modèle d'entrée ({e.nom}) : reprends "
                                     "l'élément tel quel (l'export ne le modifie pas) ; un nouvel élément prend "
                                     "un nouvel identifiant"))
    liens = {(l.exigence, l.fonction) for l in etat.liens}
    anos += [Anomalie("tracabilite", "LIEN_IMPORTE_SUPPRIME", l.exigence,
                      f"lien vers {l.fonction} du modèle d'entrée absent de la proposition")
             for l in importe.liens if (l.exigence, l.fonction) not in liens]
    return anos
