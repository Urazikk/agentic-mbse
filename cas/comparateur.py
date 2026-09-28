"""Compare une sortie d'agent à une référence (modèle Capella extrait).

Appariement par similarité de noms (les IDs diffèrent forcément) :
rappel = part des éléments de la référence retrouvés, précision = part des éléments générés
qui correspondent à la référence. Métrique volontairement simple et explicable au jury ;
elle ne juge pas le sens métier (revue humaine).
"""
from __future__ import annotations
import re, unicodedata
from difflib import SequenceMatcher
from sf3.etat import EtatSRD

MOTS_VIDES = {"the", "a", "an", "of", "to", "on", "in", "and", "for", "with", "le", "la", "les",
              "de", "des", "du", "un", "une", "et", "a", "au", "aux", "en", "sur", "pour"}


def _norm(s: str) -> str:
    s = re.sub(r"\[[^\]]*\]", " ", s)   # étiquettes de modélisation ([SysFun_1], [OP]) : pas du sens
    s = unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
    return " ".join(w for w in re.findall(r"[a-z0-9]+", s) if w not in MOTS_VIDES)


def similarite(a: str, b: str) -> float:
    a, b = _norm(a), _norm(b)
    ta, tb = set(a.split()), set(b.split())
    jac = len(ta & tb) / max(1, len(ta | tb))
    return max(jac, SequenceMatcher(None, a, b).ratio())


def apparier(ref: list, gen: list, seuil: float) -> dict[str, str]:
    """Appariement glouton 1-1 par score décroissant. Retourne {id_ref: id_gen}."""
    paires = sorted(((similarite(r.nom, g.nom), r.id, g.id) for r in ref for g in gen), reverse=True)
    pris_r, pris_g, res = set(), set(), {}
    for s, r, g in paires:
        if s < seuil:
            break
        if r not in pris_r and g not in pris_g:
            res[r] = g; pris_r.add(r); pris_g.add(g)
    return res


def _score(n_match: int, n_ref: int, n_gen: int) -> dict:
    rap = n_match / n_ref if n_ref else None
    pre = n_match / n_gen if n_gen else None
    f1 = 2 * rap * pre / (rap + pre) if rap and pre else 0.0
    return {"ref": n_ref, "gen": n_gen, "apparies": n_match,
            "rappel": round(rap, 2) if rap is not None else None,
            "precision": round(pre, 2) if pre is not None else None, "f1": round(f1, 2)}


def fonctions_comparees(ref: EtatSRD, gen: EtatSRD, systeme_seul: bool = True) -> tuple[list, list]:
    """Fonctions mises en regard : celles du Système seulement (une fonction d'acteur au nom voisin n'est pas
    la bonne) ; si la référence n'a pas de décomposition (AIDA : 7 fonctions système à plat), seules les
    fonctions principales générées, les sous-fonctions détaillent et ne comptent pas comme fonctions en trop."""
    rf = [f for f in ref.fonctions if not systeme_seul or f.allouee_a == "Systeme"]
    gf = [f for f in gen.fonctions if not systeme_seul or f.allouee_a == "Systeme"]
    if not any(f.parent for f in rf):
        gf = [f for f in gf if not f.parent]
    return rf, gf


def comparer(ref: EtatSRD, gen: EtatSRD, seuil: float = 0.5, systeme_seul: bool = True) -> dict:
    rf, gf = fonctions_comparees(ref, gen, systeme_seul)
    m_fct = apparier(rf, gf, seuil)
    m_cap = apparier(ref.capacites, gen.capacites, seuil)
    # un échange est retrouvé si ses deux extrémités sont appariées et reliées dans la sortie
    m_all = apparier(ref.fonctions, gen.fonctions, seuil)
    gen_ex = {(e.source_fct, e.cible_fct) for e in gen.echanges}
    ex_ok = sum(1 for e in ref.echanges
                if (m_all.get(e.source_fct), m_all.get(e.cible_fct)) in gen_ex)
    scores = {"capacites": _score(len(m_cap), len(ref.capacites), len(gen.capacites)),
              "fonctions": _score(len(m_fct), len(rf), len(gf)),
              "echanges": _score(ex_ok, len(ref.echanges), len(gen.echanges)),
              "paires_fonctions": {r: g for r, g in m_fct.items()}}
    if ref.liens:
        scores["liens"] = comparer_liens(ref, gen, m_fct)   # fonctions du Système seulement
    return scores


def comparer_liens(ref: EtatSRD, gen: EtatSRD, m_all: dict[str, str]) -> dict:
    """Liens exigence-fonction, notés sur les seules exigences qui ont un lien de référence (les exigences
    non fonctionnelles, sans fonction source évidente, ne sont pas notées). Les exigences sont appariées
    par identifiant (conservé depuis l'entrée S2), les fonctions par similarité de noms. Un lien vers une
    sous-fonction compte pour la fonction de référence appariée à son plus proche ancêtre (la SA générée
    peut être plus détaillée que la référence)."""
    notees = {l.exigence for l in ref.liens}
    attendus = {(l.exigence, l.fonction) for l in ref.liens}
    vers_ref = {g: r for r, g in m_all.items()}
    parents = {f.id: f.parent for f in gen.fonctions}

    def en_ref(fct: str) -> str:
        vus, courant = set(), fct
        while courant and courant not in vus:
            if courant in vers_ref:
                return vers_ref[courant]
            vus.add(courant)
            courant = parents.get(courant)
        return "?" + fct
    # une contrainte (exigence non fonctionnelle) allouée à une fonction vaut lien vers cette fonction
    liens = [(l.exigence, l.fonction) for l in gen.liens] + [(c.exigence, c.element) for c in gen.contraintes
                                                             if c.element.startswith("FCT")]
    proposes = {(e, en_ref(f)) for e, f in liens if e in notees}
    return _score(len(attendus & proposes), len(attendus), len(proposes))
