"""SF3 : réparer, avant validation, les écarts de forme sans ambiguïté que font souvent les LLM.

Principe : on ne corrige que ce qui a une seule interprétation possible, et chaque réparation est
notée pour le journal. Le reste (JSON tronqué, référence inconnue, doublon) est laissé aux contrôles,
qui renvoient une anomalie à l'agent.
"""
from __future__ import annotations
import json
import re

PREFIXES = {"capacites": "CAP", "fonctions": "FCT", "echanges": "EXC", "chaines": "CHN", "exigences": "REQ"}
ALIAS = {"name": "nom", "label": "nom", "titre": "nom", "text": "texte", "description": "texte",
         "statement": "texte"}
SYSTEME = {"systeme", "système", "system", "le systeme", "le système", "the system"}
NATURES = {"fonctionnelle": "fonctionnelle", "functional": "fonctionnelle", "fonctionnel": "fonctionnelle",
           "non_fonctionnelle": "non_fonctionnelle", "non fonctionnelle": "non_fonctionnelle",
           "non-fonctionnelle": "non_fonctionnelle", "non_functional": "non_fonctionnelle",
           "non-functional": "non_fonctionnelle", "non functional": "non_fonctionnelle", "nfr": "non_fonctionnelle",
           "contrainte": "non_fonctionnelle", "constraint": "non_fonctionnelle"}
_ID = re.compile(r"^\s*([A-Za-z]{3})[\s_-]*0*(\d+)\s*$")


def charger_json(texte: str) -> tuple[object, list[str]]:
    """json.loads tolérant : retire le texte autour de l'objet et les virgules finales.
    Lève json.JSONDecodeError si le JSON reste invalide (tronqué par exemple)."""
    notes = []
    try:
        return json.loads(texte), notes
    except json.JSONDecodeError:
        pass
    debut, fin = texte.find("{"), texte.rfind("}")
    if debut == -1 or fin <= debut:
        return json.loads(texte), notes   # lève l'erreur d'origine
    extrait = texte[debut:fin + 1]
    if extrait != texte.strip():
        notes.append("texte autour du JSON retiré")
    sans_virgule = re.sub(r",\s*([}\]])", r"\1", extrait)
    if sans_virgule != extrait:
        notes.append("virgules finales retirées")
    return json.loads(sans_virgule), notes


def compter(notes: list[str]) -> int:
    """Nombre de réparations individuelles décrites par les notes ('19 champ(s) renommé(s)' compte 19)."""
    total = 0
    for note in notes:
        m = re.search(r"(?:^|: )(\d+) ", note)
        total += int(m.group(1)) if m else 1
    return total


def normaliser_id(brut: object, prefixe: str) -> str | None:
    """'FCT-1', 'fct_01', 'FCT001' -> 'FCT-001'. None si la forme ne correspond pas au préfixe."""
    if not isinstance(brut, str):
        return None
    m = _ID.match(brut)
    if not m or m.group(1).upper() != prefixe:
        return None
    return f"{prefixe}-{int(m.group(2)):03d}"


def reparer(d: dict) -> list[str]:
    """Répare en place un état brut (dict issu du JSON des agents). Renvoie les notes de réparation."""
    notes: list[str] = []
    n_alias = n_vide = n_alloc = n_nature = 0
    for champ in PREFIXES:
        if d.get(champ) is None and champ in d:
            d[champ] = []
            n_vide += 1
        for e in d.get(champ) or []:
            if not isinstance(e, dict):
                continue
            for alias, cible in ALIAS.items():
                if alias in e and cible not in e:
                    e[cible] = e.pop(alias)
                    n_alias += 1
            if champ == "fonctions":
                if e.get("parent") in ("", "null", "None", "aucun"):
                    e["parent"] = None
                alloc = e.get("allouee_a")
                if isinstance(alloc, str) and alloc.strip().lower() in SYSTEME and alloc != "Systeme":
                    e["allouee_a"] = "Systeme"
                    n_alloc += 1
                elif alloc in (None, ""):
                    e.pop("allouee_a", None)
            if champ == "exigences":
                if "type" in e and "nature" not in e:
                    e["nature"] = e.pop("type")
                nature = e.get("nature")
                if isinstance(nature, str) and NATURES.get(nature.strip().lower()) not in (None, nature):
                    e["nature"] = NATURES[nature.strip().lower()]
                    n_nature += 1
                elif nature in (None, ""):
                    e.pop("nature", None)
    for champ in ("liens", "contraintes"):
        if d.get(champ) is None and champ in d:
            d[champ] = []
    for ct in d.get("contraintes") or []:
        if isinstance(ct, dict):
            el = ct.get("element")
            if isinstance(el, str) and el.strip().lower() in SYSTEME and el != "Systeme":
                ct["element"] = "Systeme"
                n_alloc += 1
    if n_alias:
        notes.append(f"{n_alias} champ(s) renommé(s) (name, text…)")
    if n_vide:
        notes.append(f"{n_vide} liste(s) nulle(s) remplacée(s) par une liste vide")
    if n_alloc:
        notes.append(f"{n_alloc} allocation(s) au système normalisée(s)")
    if n_nature:
        notes.append(f"{n_nature} nature(s) d'exigence normalisée(s)")
    notes += _liens_imbriques(d)
    notes += _identifiants(d)
    notes += _references_par_nom(d)
    notes += _nature_deduite(d)
    return notes


def _nature_deduite(d: dict) -> list[str]:
    """Exigence sans nature déclarée, allouée comme contrainte et sans aucun lien : non fonctionnelle."""
    liees = {l.get("exigence") for l in d.get("liens") or [] if isinstance(l, dict)}
    allouees = {c.get("exigence") for c in d.get("contraintes") or [] if isinstance(c, dict)}
    n = 0
    for r in d.get("exigences") or []:
        if isinstance(r, dict) and "nature" not in r and r.get("id") in allouees - liees:
            r["nature"] = "non_fonctionnelle"
            n += 1
    return [f"{n} exigence(s) allouée(s) comme contrainte déclarée(s) non fonctionnelle(s)"] if n else []


def _liens_imbriques(d: dict) -> list[str]:
    """Exigence portant ses fonctions ('fonctions': [...]) au lieu de la liste 'liens' : on déplie."""
    n = 0
    liens = d.setdefault("liens", []) if "exigences" in d else d.get("liens", [])
    for r in d.get("exigences") or []:
        if isinstance(r, dict) and isinstance(r.get("fonctions"), list):
            for f in r.pop("fonctions"):
                liens.append({"exigence": r.get("id"), "fonction": f})
                n += 1
    return [f"{n} lien(s) imbriqué(s) dans les exigences déplacé(s) vers 'liens'"] if n else []


def _identifiants(d: dict) -> list[str]:
    """Remet chaque identifiant au format PREFIXE-nnn, puis chaque référence écrite sous une autre forme
    du même numéro ('FCT-01' pour 'FCT-1'). Si deux éléments d'une même liste donneraient le même
    identifiant, on ne touche pas à cette liste (le contrôle DOUBLON_ID tranche)."""
    canon: dict[str, set[str]] = {}   # préfixe -> identifiants normalisés existants
    n = 0
    for champ, pfx in PREFIXES.items():
        elems = [e for e in d.get(champ) or [] if isinstance(e, dict)]
        cibles = [normaliser_id(e.get("id"), pfx) for e in elems]
        if len({c for c in cibles if c}) != len([c for c in cibles if c]):
            continue   # collision
        for e, c in zip(elems, cibles):
            if c and e.get("id") != c:
                e["id"] = c
                n += 1
        canon[pfx] = {c for c in cibles if c}

    def ref(x, pfx):
        nonlocal n
        c = normaliser_id(x, pfx)
        if c and c != x and c in canon.get(pfx, set()):
            n += 1
            return c
        return x

    for e in d.get("fonctions") or []:
        if isinstance(e, dict):
            e["parent"] = ref(e.get("parent"), "FCT")
    for e in d.get("echanges") or []:
        if isinstance(e, dict):
            e["source_fct"], e["cible_fct"] = ref(e.get("source_fct"), "FCT"), ref(e.get("cible_fct"), "FCT")
    for champ in ("capacites", "chaines"):
        for e in d.get(champ) or []:
            if isinstance(e, dict) and isinstance(e.get("fonctions"), list):
                e["fonctions"] = [ref(f, "FCT") for f in e["fonctions"]]
    for e in d.get("chaines") or []:
        if isinstance(e, dict):
            e["capacite"] = ref(e.get("capacite"), "CAP")
    for l in d.get("liens") or []:
        if isinstance(l, dict):
            l["exigence"], l["fonction"] = ref(l.get("exigence"), "REQ"), ref(l.get("fonction"), "FCT")
    for ct in d.get("contraintes") or []:
        if isinstance(ct, dict):
            ct["exigence"] = ref(ct.get("exigence"), "REQ")
            for pfx in ("CAP", "FCT", "CHN"):
                ct["element"] = ref(ct.get("element"), pfx)
    return [f"{n} identifiant(s) ou référence(s) remis au format PREFIXE-nnn"] if n else []


def _references_par_nom(d: dict) -> list[str]:
    """Une fonction citée par son nom exact (unique) au lieu de son identifiant est remplacée par l'identifiant."""
    fct = [f for f in d.get("fonctions") or [] if isinstance(f, dict)]
    ids = {f.get("id") for f in fct}
    noms: dict[str, list[str]] = {}
    for f in fct:
        if isinstance(f.get("nom"), str):
            noms.setdefault(f["nom"].strip().lower(), []).append(f.get("id"))
    n = 0

    def ref(x):
        nonlocal n
        if isinstance(x, str) and x not in ids and len(noms.get(x.strip().lower(), [])) == 1:
            n += 1
            return noms[x.strip().lower()][0]
        return x

    for champ in ("capacites", "chaines"):
        for e in d.get(champ) or []:
            if isinstance(e, dict) and isinstance(e.get("fonctions"), list):
                e["fonctions"] = [ref(f) for f in e["fonctions"]]
    for e in d.get("echanges") or []:
        if isinstance(e, dict):
            e["source_fct"], e["cible_fct"] = ref(e.get("source_fct")), ref(e.get("cible_fct"))
    for l in d.get("liens") or []:
        if isinstance(l, dict):
            l["fonction"] = ref(l.get("fonction"))
    for ct in d.get("contraintes") or []:
        if isinstance(ct, dict) and ct.get("element") != "Systeme":
            ct["element"] = ref(ct.get("element"))
    return [f"{n} fonction(s) citée(s) par leur nom remplacée(s) par leur identifiant"] if n else []
