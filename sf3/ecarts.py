"""Révision d'une analyse exportée : écarts entre la version approuvée et la nouvelle proposition.

L'ingénieur demande une révision après l'export (aller-retour) ; les agents repartent de la version approuvée et
ne doivent changer que ce qu'il demande. Ces écarts lui sont montrés à la validation : c'est son moyen de vérifier
qu'aucun élément n'a été modifié ou supprimé sans qu'il l'ait voulu.
"""
from __future__ import annotations
from sf3.etat import EtatSRD

GROUPES = ("capacites", "fonctions", "echanges", "chaines", "exigences", "contraintes")
LIBELLES = {"capacites": "capacité", "fonctions": "fonction", "echanges": "échange", "chaines": "chaîne",
            "exigences": "exigence", "contraintes": "contrainte"}
IGNORES = {"uuid_capella", "source"}   # posés par le code (import, export), jamais par l'ingénieur


def _contenu(e) -> dict:
    return {k: v for k, v in e.model_dump(mode="json").items() if k not in IGNORES}


def _details(a, b, liens_a: dict[str, list[str]], liens_b: dict[str, list[str]]) -> list[dict]:
    """Champ par champ ce qui change dans un élément modifié : [{"champ", "avant", "apres"}]. Les liens d'une exigence
    (fonctions sources) sont un champ « fonctions_sources » : liste triée des fonctions avant et après."""
    ca, cb = _contenu(a), _contenu(b)
    details = [{"champ": k, "avant": ca.get(k), "apres": cb.get(k)}
               for k in dict.fromkeys([*ca, *cb]) if ca.get(k) != cb.get(k)]
    if liens_a.get(a.id, []) != liens_b.get(a.id, []):
        details.append({"champ": "fonctions_sources", "avant": liens_a.get(a.id, []),
                        "apres": liens_b.get(a.id, [])})
    return details


def _liens_par_exigence(e: EtatSRD) -> dict[str, list[str]]:
    res: dict[str, set[str]] = {}
    for l in e.liens:
        res.setdefault(l.exigence, set()).add(l.fonction)
    return {k: sorted(v) for k, v in res.items()}


def ecarts(avant: EtatSRD | dict, apres: EtatSRD | dict) -> dict:
    """{"ajoutes": [...], "modifies": [...], "supprimes": [...]} : éléments {"id", "nom", "type"} ; un lien
    exigence-fonction ajouté ou retiré compte comme une modification de son exigence ; "titre" si le titre change.
    Un élément modifié porte aussi "details" : [{"champ", "avant", "apres"}] (uuid et source jamais comptés)."""
    avant = avant if isinstance(avant, EtatSRD) else EtatSRD.model_validate(avant)
    apres = apres if isinstance(apres, EtatSRD) else EtatSRD.model_validate(apres)
    res: dict[str, list[dict]] = {"ajoutes": [], "modifies": [], "supprimes": []}
    liens_avant = {(l.exigence, l.fonction) for l in avant.liens}
    liens_apres = {(l.exigence, l.fonction) for l in apres.liens}
    liens_changes = {r for r, _ in liens_avant ^ liens_apres}
    par_a, par_b = _liens_par_exigence(avant), _liens_par_exigence(apres)
    for groupe in GROUPES:
        a = {e.id: e for e in getattr(avant, groupe)}
        b = {e.id: e for e in getattr(apres, groupe)}
        for i, e in b.items():
            el = {"id": i, "nom": e.nom, "type": LIBELLES[groupe]}
            if i not in a:
                res["ajoutes"].append(el)
            elif _contenu(e) != _contenu(a[i]) or i in liens_changes:
                res["modifies"].append(el | {"details": _details(a[i], e, par_a, par_b)})
        res["supprimes"] += [{"id": i, "nom": e.nom, "type": LIBELLES[groupe]} for i, e in a.items() if i not in b]
    if avant.titre != apres.titre:
        res["titre"] = {"avant": avant.titre, "apres": apres.titre}
    return res


def resume(e: dict) -> str:
    """Ligne lisible : « 2 ajouts, 1 modification, aucune suppression »."""
    def n(k: str, un: str, plusieurs: str) -> str:
        x = len(e.get(k, []))
        return f"{x} {un if x == 1 else plusieurs}" if x else f"aucun{'e' if un.endswith('ion') else ''} {un}"
    return ", ".join((n("ajoutes", "ajout", "ajouts"), n("modifies", "modification", "modifications"),
                      n("supprimes", "suppression", "suppressions")))
