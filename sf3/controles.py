"""SF3 : contrôler liens et incohérences.

Niveau 1 Structure  -> bloquant (proposition invalide ; une référence à un élément inexistant en fait partie :
                       elle ne peut pas être écrite dans Capella, l'ingénieur ne doit donc pas pouvoir l'approuver)
Niveau 2 Traçabilité -> correction demandée à l'agent
Niveau 3 Sens métier -> hors code, revue de l'ingénieur (SF4)
"""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass
from typing import Literal
from pydantic import ValidationError
from .etat import EtatSRD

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


def controler(etat: EtatSRD, uuids_modele: set[str] | None = None,
              importe: EtatSRD | None = None, fournies: int = 0) -> Rapport:
    """importe : modèle d'entrée (S3), dont chaque élément doit être conservé par la proposition.
    fournies : nombre d'exigences fournies en entrée, numérotées REQ-001... ; chacune doit être reprise."""
    anos: list[Anomalie] = []
    tous = etat.capacites + etat.fonctions + etat.echanges + etat.chaines + etat.exigences

    # Niveau 1 : structure
    for id_, n in Counter(e.id for e in tous).items():
        if n > 1:
            anos.append(Anomalie("structure", "DOUBLON_ID", id_, f"identifiant présent {n} fois"))
    prefixes = {"capacites": "CAP", "fonctions": "FCT", "echanges": "EXC", "chaines": "CHN", "exigences": "REQ"}
    for champ, pfx in prefixes.items():
        for e in getattr(etat, champ):
            if not e.id.startswith(pfx):
                anos.append(Anomalie("structure", "MAUVAIS_PREFIXE", e.id, f"attendu {pfx}-xxx dans {champ}"))
    if uuids_modele is not None:
        for e in tous:
            if e.uuid_capella and e.uuid_capella not in uuids_modele:
                anos.append(Anomalie("structure", "UUID_INCONNU", e.id,
                                     f"uuid {e.uuid_capella} absent du modèle Capella"))

    # Niveau 2 : traçabilité
    fct_ids = {f.id for f in etat.fonctions}
    meres = {f.parent for f in etat.fonctions if f.parent}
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
            anos.append(Anomalie("tracabilite", "BOUCLE", x.id, "source et cible identiques"))
        # règle Capella DCOM_20 : un échange relie des fonctions feuilles, jamais une fonction décomposée
        for f in (x.source_fct, x.cible_fct):
            if f in meres:
                anos.append(Anomalie("tracabilite", "ECHANGE_FONCTION_MERE", x.id,
                                     f"{f} est décomposée : relie l'échange à celle de ses sous-fonctions qui "
                                     "produit ou utilise l'information"))
    cap_ids = {c.id for c in etat.capacites}
    for f in etat.fonctions:
        if f.parent and f.parent not in fct_ids:
            anos.append(Anomalie("structure", "REF_INCONNUE", f.id, f"parent {f.parent} inexistant"))
    for ch in etat.chaines:
        if len(ch.fonctions) < 2:
            anos.append(Anomalie("tracabilite", "CHAINE_COURTE", ch.id, "moins de 2 fonctions"))
        for f in ch.fonctions:
            if f not in fct_ids:
                anos.append(Anomalie("structure", "REF_INCONNUE", ch.id, f"fonction {f} inexistante"))
        if ch.capacite and ch.capacite not in cap_ids:
            anos.append(Anomalie("structure", "REF_INCONNUE", ch.id, f"capacité {ch.capacite} inexistante"))
    for l in etat.liens:
        if l.exigence not in req_ids:
            anos.append(Anomalie("structure", "REF_INCONNUE", l.exigence, "exigence inexistante"))
        if l.fonction not in fct_ids:
            anos.append(Anomalie("structure", "REF_INCONNUE", l.exigence, f"fonction {l.fonction} inexistante"))
    contraignables = {"Systeme"} | cap_ids | fct_ids | {ch.id for ch in etat.chaines}
    for ct in etat.contraintes:
        if ct.exigence not in req_ids:
            anos.append(Anomalie("structure", "REF_INCONNUE", ct.exigence, "exigence inexistante"))
        if ct.element not in contraignables:
            anos.append(Anomalie("structure", "REF_INCONNUE", ct.exigence,
                                 f"élément contraint {ct.element} inexistant (Systeme, CAP, FCT ou CHN attendu)"))
    exig_liees = {l.exigence for l in etat.liens}
    exig_allouees = {ct.exigence for ct in etat.contraintes}
    for r in etat.exigences:
        if r.nature == "fonctionnelle" and r.id not in exig_liees:
            anos.append(Anomalie("tracabilite", "EXIGENCE_ORPHELINE", r.id, "aucune fonction source"))
        if r.nature == "non_fonctionnelle" and r.id not in exig_allouees:
            anos.append(Anomalie("tracabilite", "CONTRAINTE_NON_ALLOUEE", r.id,
                                 "exigence non fonctionnelle allouée à aucun élément : ajoute-la dans "
                                 "\"contraintes\" (Systeme, capacité, fonction ou chaîne)"))
        if r.nature == "fonctionnelle" and r.id in exig_allouees:
            anos.append(Anomalie("tracabilite", "CONTRAINTE_SUR_FONCTIONNELLE", r.id,
                                 "exigence fonctionnelle allouée comme contrainte : relie-la à ses fonctions "
                                 "sources dans \"liens\", ou déclare-la non_fonctionnelle"))
    fct_utilisees = ({f for c in etat.capacites for f in c.fonctions} | {l.fonction for l in etat.liens}
                     | {ct.element for ct in etat.contraintes}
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
    req_ids = {r.id for r in etat.exigences}
    anos += [Anomalie("tracabilite", "EXIGENCE_FOURNIE_ABSENTE", f"REQ-{i:03d}",
                      "exigence fournie absente de la proposition : reprends-la avec cet identifiant")
             for i in range(1, fournies + 1) if f"REQ-{i:03d}" not in req_ids]
    if importe is not None:
        anos += controler_conservation(etat, importe)
    return Rapport(anos)


def controler_conservation(etat: EtatSRD, importe: EtatSRD) -> list[Anomalie]:
    """S3 : l'agent complète le modèle, il ne supprime aucun élément existant (niveau traçabilité)."""
    anos = []
    for champ in ("capacites", "fonctions", "echanges", "chaines", "exigences"):
        presents = {e.id for e in getattr(etat, champ)}
        anos += [Anomalie("tracabilite", "ELEMENT_IMPORTE_SUPPRIME", e.id,
                          f"élément du modèle d'entrée ({e.nom}) absent de la proposition")
                 for e in getattr(importe, champ) if e.id not in presents]
    return anos
