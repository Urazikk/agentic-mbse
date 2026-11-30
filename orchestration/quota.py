"""SF7 : utilisation de l'offre du LLM, pour que l'ingénieur voie sa limite avant d'être bloqué.

Deux sources, gardées par plateforme (mistral, groq...) dans sorties/quota.json (hors git) :
- limites données par le fournisseur : en-têtes HTTP de réponse de la famille « ratelimit » (limite et restant, par
  minute, jour ou mois, en tokens ou en requêtes), captés à chaque appel par un event_hook httpx (creer_llm). Les noms
  exacts ne sont pas supposés : le lecteur reconnaît les familles (x-ratelimitbysize-remaining-month,
  x-ratelimit-limit-tokens, ratelimit-remaining, en-tête structuré « ratelimit: limit=..., remaining=... »...) ;
- compteur local du mois : tokens de tous les appels de ce poste (noeuds.appeler), comparé à LIMITE_TOKENS_MOIS
  (.env) si le fournisseur ne donne pas sa limite mensuelle. Par défaut, pas de limite : le compteur seul.
Seuls les en-têtes de limite sont écrits (jamais Authorization ni clé) ; une erreur ici ne bloque jamais un appel.
"""
from __future__ import annotations
import contextlib
import datetime
import json
import os
import pathlib
import re
import time
import urllib.parse

RACINE = pathlib.Path(__file__).resolve().parent.parent
FICHIER = RACINE / "sorties" / "quota.json"
SEUILS = (0.80, 0.95)   # alerte « attention », puis « critique »
MOIS_GARDES = 12
VALEUR_MAX = 64   # une valeur d'en-tête de limite est courte ; au-delà, elle n'est pas gardée

PERIODES = {"seconde": ("second", "sec"), "minute": ("minute", "min"), "heure": ("hour", "hr"),
            "jour": ("day", "daily"), "mois": ("month", "monthly")}
RANG = {"mois": 5, "jour": 4, "heure": 3, "minute": 2, "seconde": 1, None: 0}
QUOTAS = ("mois", "jour")   # périodes qui bloquent pour longtemps : celles de la jauge


def maintenant() -> datetime.datetime:
    return datetime.datetime.now().replace(microsecond=0)


def plateforme(url: str) -> str | None:
    """Plateforme d'une adresse d'API (mistral pour api.mistral.ai), None pour un modèle local."""
    from benchmark.fournisseurs import PLATEFORMES
    hote = urllib.parse.urlsplit(url).hostname or ""
    if hote in ("localhost", "127.0.0.1", "") or hote.endswith(".local"):
        return None
    for nom, p in PLATEFORMES.items():
        if urllib.parse.urlsplit(p["url"]).hostname == hote:
            return nom
    return hote


def _entier(valeur: str) -> int | None:
    try:
        n = float(str(valeur).strip())
    except ValueError:
        return None
    return int(n) if n >= 0 and n == n and n != float("inf") else None


def _sens(mots: list[str]) -> tuple[str | None, str | None, str | None]:
    """(type, période, unité) d'un nom d'en-tête découpé en mots, après « ratelimit »."""
    joint = "".join(mots)
    type_ = ("restant" if "remaining" in joint else "reinit" if "reset" in joint
             else "limite" if "limit" in joint or not mots else None)
    periode = next((p for p, cles in PERIODES.items()
                    if any(m == c or m.startswith(c) for m in mots for c in cles)), None)
    unite = ("tokens" if any(m.startswith(("token", "bysize", "size")) for m in mots)
             else "requetes" if any(m.startswith(("request", "req")) for m in mots) else None)
    return type_, periode, unite


def lire_entetes(entetes) -> dict:
    """Lecteur tolérant des en-têtes de limite. entetes : dict ou httpx.Headers.
    Renvoie {"entetes": {nom: valeur brute}, "limites": [{"nom", "type", "periode", "unite", "valeur"}]} ;
    un en-tête hors famille « ratelimit », ou une valeur illisible, n'est pas interprété."""
    gardes, limites = {}, []
    for nom_brut, valeur_brute in dict(entetes or {}).items():
        nom = str(nom_brut).lower()
        compact = re.sub(r"[-_]", "", nom)
        if "ratelimit" not in compact or any(s in compact for s in ("authorization", "apikey", "cookie")):
            continue
        valeur = str(valeur_brute).strip()
        if len(valeur) > VALEUR_MAX or not re.fullmatch(r"[\w .:;=,/\-]*", valeur):
            continue
        gardes[nom] = valeur
        if "policy" in compact:
            continue
        reste = nom[nom.find("limit", nom.find("rate")) + len("limit"):] if "rate" in nom else nom
        mots = [m for m in re.split(r"[^a-z0-9]+", reste) if m and m != "x"]
        if not mots and "=" in valeur:   # en-tête structuré (IETF) : « limit=100, remaining=50, reset=30 »
            for cle, _, v in (p.strip().partition("=") for p in re.split(r"[;,]", valeur)):
                t, _, _ = _sens([cle.strip().lower()])
                if t and _entier(v) is not None:
                    limites.append({"nom": nom, "type": t, "periode": None, "unite": None, "valeur": _entier(v)})
            continue
        type_, periode, unite = _sens(mots)
        if type_ and _entier(valeur) is not None:
            limites.append({"nom": nom, "type": type_, "periode": periode, "unite": unite,
                            "valeur": _entier(valeur)})
    return {"entetes": gardes, "limites": limites}


def lire(fichier: pathlib.Path | None = None) -> dict:
    fichier = fichier or FICHIER
    try:
        donnees = json.loads(fichier.read_text(encoding="utf-8"))
        return donnees if isinstance(donnees, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(donnees: dict, fichier: pathlib.Path) -> None:
    fichier.parent.mkdir(parents=True, exist_ok=True)
    tmp = fichier.with_name(fichier.name + ".tmp")
    tmp.write_text(json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(fichier)


def enregistrer_entetes(nom: str, entetes, fichier: pathlib.Path | None = None,
                        quand: datetime.datetime | None = None) -> dict | None:
    """Garde les dernières limites vues pour cette plateforme (rien si la réponse n'en donne aucune)."""
    lu = lire_entetes(entetes)
    if not lu["entetes"]:
        return None
    fichier = fichier or FICHIER
    donnees = lire(fichier)
    p = donnees.setdefault(nom, {})
    p.update(lu, date=(quand or maintenant()).isoformat())
    _ecrire(donnees, fichier)
    return lu


def ajouter_tokens(nom: str, tokens: int, fichier: pathlib.Path | None = None,
                   quand: datetime.datetime | None = None) -> None:
    """Compteur local du mois : un appel et ses tokens (entrée + sortie)."""
    fichier = fichier or FICHIER
    donnees = lire(fichier)
    mois = donnees.setdefault(nom, {}).setdefault("mois", {})
    cle = (quand or maintenant()).strftime("%Y-%m")
    m = mois.setdefault(cle, {"tokens": 0, "appels": 0})
    m["tokens"] += int(tokens)
    m["appels"] += 1
    for vieux in sorted(mois)[:-MOIS_GARDES]:
        del mois[vieux]
    _ecrire(donnees, fichier)


# Dernière réponse vue par plateforme, en mémoire (sf8.diagnostic l'affiche) : en-têtes de limite lus, et les seuls
# NOMS de tous les en-têtes reçus, pour repérer une famille que le lecteur ne reconnaîtrait pas
DERNIERES: dict[str, dict] = {}


def capter(reponse) -> None:
    """event_hook httpx de réponse (creer_llm) : lit les en-têtes de limite, ne touche ni au corps ni à la requête.
    Ne lève jamais : un fichier illisible ou un disque plein ne doit pas faire échouer l'appel au LLM."""
    try:
        nom = plateforme(str(reponse.request.url))
        if nom:
            # statut et heure de réception des en-têtes : le diagnostic distingue un fournisseur muet d'un modèle lent
            DERNIERES[nom] = {**lire_entetes(reponse.headers), "noms": sorted({k.lower() for k in reponse.headers}),
                              "statut": reponse.status_code, "recu": time.monotonic()}
            enregistrer_entetes(nom, reponse.headers)
    except Exception:
        pass


def brancher(client) -> None:
    """Ajoute capter aux event_hooks de réponse d'un client httpx (une seule fois : langchain-openai partage
    parfois son client par défaut entre plusieurs LLM). Aucun autre réglage du client n'est changé."""
    hooks = dict(client.event_hooks)
    if capter not in hooks.get("response", []):
        hooks["response"] = [*hooks.get("response", []), capter]
        client.event_hooks = hooks


def compter(llm, conso: dict) -> None:
    """Après un appel (noeuds.appeler) : ajoute ses tokens au compteur du mois si le LLM vient de creer_llm pour une
    plateforme distante (le faux LLM et Ollama ne sont pas comptés)."""
    nom = (getattr(llm, "config", None) or {}).get("metadata", {}).get("plateforme")
    if not nom:
        return
    with contextlib.suppress(Exception):   # le suivi de l'offre ne fait jamais échouer un run
        ajouter_tokens(nom, conso.get("entree", 0) + conso.get("sortie", 0))


def limite_configuree() -> int | None:
    """LIMITE_TOKENS_MOIS de .env (espaces et _ acceptés), None si absente, vide ou invalide."""
    brut = re.sub(r"[\s_]", "", os.getenv("LIMITE_TOKENS_MOIS", ""))
    n = _entier(brut) if brut else None
    return n or None


def _familles(limites: list[dict]) -> dict[tuple, dict]:
    familles: dict[tuple, dict] = {}
    for x in limites:
        if x["type"] in ("limite", "restant"):
            familles.setdefault((x["periode"], x["unite"]), {})[x["type"]] = x["valeur"]
    return familles


def niveau(taux: float | None) -> str | None:
    """None, « attention » (80 %) ou « critique » (95 %)."""
    if taux is None:
        return None
    return "critique" if taux >= SEUILS[1] else "attention" if taux >= SEUILS[0] else None


def bilan(nom: str, fichier: pathlib.Path | None = None, quand: datetime.datetime | None = None) -> dict:
    """Utilisation du mois pour une plateforme : tokens et appels comptés sur ce poste, limite (donnée par le
    fournisseur pour le mois ou le jour, sinon LIMITE_TOKENS_MOIS), restant, taux, alerte et source.
    debits : autres limites lues (par minute...), pour information."""
    quand = quand or maintenant()
    p = lire(fichier).get(nom, {})
    mois = p.get("mois", {}).get(quand.strftime("%Y-%m"), {})
    res = {"plateforme": nom, "tokens_mois": mois.get("tokens", 0), "appels_mois": mois.get("appels", 0),
           "limite": None, "restant": None, "taux": None, "alerte": None, "source": None, "date": None,
           "periode": None, "unite": "tokens", "debits": []}
    familles = _familles(p.get("limites", []))
    date = p.get("date")
    try:
        date = datetime.datetime.fromisoformat(date) if date else None
    except ValueError:
        date = None
    # une limite mensuelle lue un autre mois n'a plus cours
    a_jour = date is not None and date.strftime("%Y-%m") == quand.strftime("%Y-%m")
    candidates = sorted(((k, v) for k, v in familles.items() if v.get("limite") and k[0] in QUOTAS and a_jour
                         and (k[0] == "mois" or date.date() == quand.date())),
                        key=lambda kv: (RANG[kv[0][0]], kv[0][1] == "tokens", kv[0][1] is None), reverse=True)
    principale = None
    if candidates:
        principale, v = candidates[0]
        periode, unite = principale
        res.update(limite=v["limite"], periode=periode, unite=unite or "tokens", source="fournisseur", date=date,
                   restant=v.get("restant"))
        if res["restant"] is None and periode == "mois" and unite != "requetes":
            res["restant"] = max(v["limite"] - res["tokens_mois"], 0)
    elif limite_configuree():
        res.update(limite=limite_configuree(), periode="mois", source="configuree",
                   restant=max(limite_configuree() - res["tokens_mois"], 0))
    if res["limite"] and res["restant"] is not None:
        res["taux"] = min(max((res["limite"] - res["restant"]) / res["limite"], 0.0), 1.0)
        res["alerte"] = niveau(res["taux"])
    for (periode, unite), v in sorted(familles.items(), key=lambda kv: -RANG[kv[0][0]]):
        if (periode, unite) != principale and v.get("limite") and date:
            res["debits"].append({"periode": periode, "unite": unite, **v})
    return res


def nombre(n: int) -> str:
    """12345 -> « 12 345 » (espace insécable fine, lisible dans la barre latérale)."""
    return f"{n:,}".replace(",", " ")


def lignes_lisibles(b: dict) -> dict:
    """Textes de l'encart « Utilisation du LLM » de l'interface (aucune donnée sensible)."""
    fournisseur = b["plateforme"].capitalize()
    unite = "requêtes" if b["unite"] == "requetes" else "tokens"
    sur = {"mois": "ce mois", "jour": "aujourd'hui"}.get(b["periode"], "")
    res = {"compteur": f"**{nombre(b['tokens_mois'])} tokens** utilisés ce mois sur ce poste "
                       f"({b['appels_mois']} appel{'s' if b['appels_mois'] > 1 else ''})",
           "jauge": None, "source": None, "message_alerte": None, "debits": []}
    if b["limite"] and b["restant"] is not None:
        res["jauge"] = (f"{nombre(b['limite'] - b['restant'])} / {nombre(b['limite'])} {unite} {sur}".strip()
                        + f" · restant {nombre(b['restant'])}")
    elif b["limite"]:
        res["jauge"] = f"limite {nombre(b['limite'])} {unite} {sur}".strip()
    if b["limite"]:
        res["source"] = (f"donnée par {fournisseur} à l'appel du {b['date']:%d/%m %H:%M}"
                         if b["source"] == "fournisseur" else
                         "limite configurée (LIMITE_TOKENS_MOIS dans .env), comparée au compteur de ce poste")
    else:
        res["source"] = (f"Limite de l'offre inconnue : {fournisseur} ne l'a pas donnée. La relever dans la console "
                         f"{fournisseur} (limites de l'offre) et la noter dans .env (LIMITE_TOKENS_MOIS).")
    if b["alerte"]:
        pourcent = round(b["taux"] * 100)
        res["message_alerte"] = (f"{pourcent} % de la limite utilisés : "
                         + ("les prochains appels risquent d'être refusés (429)." if b["alerte"] == "critique"
                            else "prévoir une analyse de moins ou attendre la fin de la période."))
    noms = {"seconde": "Par seconde", "minute": "Par minute", "heure": "Par heure", "jour": "Par jour",
            "mois": "Par mois", None: "Limite de débit"}
    for d in b["debits"]:
        u = {"requetes": " requêtes", "tokens": " tokens"}.get(d["unite"], "")
        res["debits"].append(f"{noms[d['periode']]} : {nombre(d['limite'])}{u}"
                             + (f", restant {nombre(d['restant'])}" if d.get("restant") is not None else ""))
    return res
