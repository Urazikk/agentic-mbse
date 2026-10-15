"""SF3 : réparer, avant validation, les écarts de forme sans ambiguïté que font souvent les LLM.

Principe : on ne corrige que ce qui a une seule interprétation possible, et chaque réparation est
notée pour le journal. Le reste (JSON tronqué, référence inconnue, doublon) est laissé aux contrôles,
qui renvoient une anomalie à l'agent.
"""
from __future__ import annotations
import json
import re
from difflib import SequenceMatcher

PREFIXES = {"capacites": "CAP", "fonctions": "FCT", "echanges": "EXC", "chaines": "CHN", "exigences": "REQ",
            "contraintes": "CTR"}
ALIAS = {"name": "nom", "label": "nom", "titre": "nom", "text": "texte", "description": "texte",
         "statement": "texte"}
SYSTEME = {"systeme", "système", "system", "le systeme", "le système", "the system"}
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
    n_alias = n_vide = n_alloc = 0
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
            if champ == "contraintes":
                if isinstance(e.get("elements"), str):
                    e["elements"] = [e["elements"]]
                if isinstance(e.get("elements"), list):
                    avant = list(e["elements"])
                    e["elements"] = ["Systeme" if isinstance(x, str) and x.strip().lower() in SYSTEME else x
                                     for x in e["elements"]]
                    n_alloc += sum(1 for a, b in zip(avant, e["elements"]) if a != b)
                if e.get("origine") in ("", "null", "None", "aucune"):
                    e["origine"] = None
    for champ in ("liens",):
        if d.get(champ) is None and champ in d:
            d[champ] = []
    if n_alias:
        notes.append(f"{n_alias} champ(s) renommé(s) (name, text…)")
    if n_vide:
        notes.append(f"{n_vide} liste(s) nulle(s) remplacée(s) par une liste vide")
    if n_alloc:
        notes.append(f"{n_alloc} allocation(s) au système normalisée(s)")
    notes += _liens_imbriques(d)
    notes += _identifiants(d)
    notes += _references_par_nom(d)
    notes += _fonctions_des_echanges_de_chaine(d)
    notes += _echanges_sur_feuille(d)
    return notes


def feuilles_de(fonctions: list[dict], mere: str) -> list[str]:
    """Fonctions feuilles descendant de « mere », dans l'ordre de la liste (boucle de parents ignorée)."""
    enfants: dict = {}
    for f in fonctions:
        enfants.setdefault(f.get("parent"), []).append(f.get("id"))
    feuilles, vues, pile = [], {mere}, list(enfants.get(mere, []))
    while pile:
        f = pile.pop(0)
        if f in vues:
            continue
        vues.add(f)
        if enfants.get(f):
            pile = enfants[f] + pile
        else:
            feuilles.append(f)
    return feuilles


def _echanges_sur_feuille(d: dict) -> list[str]:
    """Règle Capella DCOM_20 : un échange relie des fonctions feuilles. Une extrémité sur une fonction décomposée
    qui n'a qu'une seule feuille descendante est rebranchée sur cette feuille (sans ambiguïté) ; avec plusieurs
    feuilles, SF3 signale ECHANGE_FONCTION_MERE et l'agent choisit (15/10 : Drone S2 avec codestral rejeté par
    Capella sur cette règle)."""
    fonctions = [f for f in d.get("fonctions") or [] if isinstance(f, dict)]
    meres = {f.get("parent") for f in fonctions if f.get("parent")}
    n = 0
    for x in d.get("echanges") or []:
        if not isinstance(x, dict):
            continue
        for cle in ("source_fct", "cible_fct"):
            if x.get(cle) in meres:
                feuilles = feuilles_de(fonctions, x[cle])
                if len(feuilles) == 1:
                    x[cle] = feuilles[0]
                    n += 1
    return [f"{n} extrémité(s) d'échange rebranchée(s) de la fonction mère sur son unique sous-fonction"] if n else []


def _fonctions_des_echanges_de_chaine(d: dict) -> list[str]:
    """Une chaîne cite un échange dont une extrémité manque dans ses fonctions : l'échange étant parcouru par la
    chaîne, ses deux fonctions en font partie. La fonction manquante est insérée juste avant ou après l'autre
    extrémité (fin de liste si aucune n'y est)."""
    echanges = {x.get("id"): x for x in d.get("echanges") or [] if isinstance(x, dict)}
    fonctions = {f.get("id") for f in d.get("fonctions") or [] if isinstance(f, dict)}
    n = 0
    for ch in d.get("chaines") or []:
        if not isinstance(ch, dict) or not isinstance(ch.get("echanges"), list) \
                or not isinstance(ch.get("fonctions"), list):
            continue
        fct = ch["fonctions"]
        for xid in ch["echanges"]:
            x = echanges.get(xid)
            if not x:
                continue   # échange inconnu : REF_INCONNUE, l'agent corrige
            src, cib = x.get("source_fct"), x.get("cible_fct")
            for manquante, autre, apres in ((cib, src, True), (src, cib, False)):
                if manquante in fonctions and manquante not in fct:
                    pos = fct.index(autre) + (1 if apres else 0) if autre in fct else len(fct)
                    fct.insert(pos, manquante)
                    n += 1
    return [f"{n} fonction(s) reliée(s) par un échange de leur chaîne ajoutée(s) à cette chaîne"] if n else []


def deduire_echanges_de_chaine(d: dict) -> None:
    """Chaîne sans « echanges » : elle reçoit les échanges qui relient deux de ses fonctions, dans l'ordre de leur
    source dans la chaîne. L'agent SA ne liste plus ces échanges (06/10 : les lui demander donnait des SA de 100 à
    200 fonctions sur AIDA S2, docs/benchmark_2026-10-06/) ; c'est une déduction attendue,
    pas une réparation, d'où l'absence de note. Aucun échange entre ses fonctions : CHAINE_SANS_ECHANGE."""
    echanges = [x for x in d.get("echanges") or [] if isinstance(x, dict)]
    for ch in d.get("chaines") or []:
        if not isinstance(ch, dict) or ch.get("echanges") or not isinstance(ch.get("fonctions"), list):
            continue
        rang: dict = {}
        for i, f in enumerate(ch["fonctions"]):
            rang.setdefault(f, i)
        dedans = [x for x in echanges if x.get("source_fct") in rang and x.get("cible_fct") in rang]
        if dedans:
            ch["echanges"] = [x.get("id") for x in sorted(dedans, key=lambda x: rang[x["source_fct"]])]


SEUIL_TEXTE_FOURNI = 0.8   # au-dessus : même exigence, légèrement reformulée ; en dessous : anomalie SF3


def _texte_normalise(texte: object) -> str:
    return " ".join(str(texte).split())


def retablir_textes_fournis(d: dict, fournies: list[str]) -> list[str]:
    """S2 : l'exigence REQ-00i est la i-ème exigence fournie, dont le texte doit être repris mot pour mot. Une
    reformulation légère (ponctuation, un mot) est remplacée par le texte fourni ; un texte vraiment différent
    est laissé à SF3 (EXIGENCE_FOURNIE_MODIFIEE : texte réécrit ou identifiant erroné, l'agent tranche)."""
    n = 0
    for r in d.get("exigences") or []:
        if not isinstance(r, dict) or not isinstance(r.get("texte"), str):
            continue
        m = re.fullmatch(r"REQ-(\d{3,})", str(r.get("id")))
        i = int(m.group(1)) if m else 0
        if not 1 <= i <= len(fournies):
            continue
        propose, fourni = _texte_normalise(r["texte"]), _texte_normalise(fournies[i - 1])
        if propose != fourni and SequenceMatcher(None, propose, fourni).ratio() >= SEUIL_TEXTE_FOURNI:
            r["texte"] = fournies[i - 1]
            n += 1
    return [f"{n} texte(s) d'exigence fournie rétabli(s) mot pour mot"] if n else []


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
            if isinstance(e.get("echanges"), list):
                e["echanges"] = [ref(x, "EXC") for x in e["echanges"]]
    for l in d.get("liens") or []:
        if isinstance(l, dict):
            l["exigence"], l["fonction"] = ref(l.get("exigence"), "REQ"), ref(l.get("fonction"), "FCT")
    for e in d.get("contraintes") or []:
        if not isinstance(e, dict):
            continue
        if isinstance(e.get("elements"), list):
            e["elements"] = [ref(x, m.group(1).upper()) if isinstance(x, str) and (m := _ID.match(x))
                             and m.group(1).upper() in ("CAP", "CHN", "FCT") else x for x in e["elements"]]
        origine = normaliser_id(e.get("origine"), "REQ")   # l'exigence fournie n'est pas dans la liste
        if origine and origine != e.get("origine"):
            e["origine"] = origine
            n += 1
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
    for e in d.get("contraintes") or []:
        if isinstance(e, dict) and isinstance(e.get("elements"), list):
            e["elements"] = [ref(x) for x in e["elements"]]
    return [f"{n} fonction(s) citée(s) par leur nom remplacée(s) par leur identifiant"] if n else []
