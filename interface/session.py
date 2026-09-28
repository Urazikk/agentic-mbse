"""SF4 : logique de l'interface de validation, sans Streamlit (testable sans navigateur).

Un run = un thread LangGraph conservé dans sorties/reprise.sqlite, avec ses paramètres dans
sorties/reprise/<id>.json : le même mécanisme que `run.py --reprendre`, donc un run lancé depuis
l'interface peut être repris en ligne de commande, et inversement. Le graphe est reconstruit à chaque
appel (Streamlit réexécute le script à chaque clic) ; l'état, lui, vit dans le checkpointer.
"""
from __future__ import annotations
import json
import pathlib
import re
import uuid
from langgraph.types import Command
from orchestration.graphe import construire_graphe
from orchestration.llm import creer_llm
from orchestration.run import points_de_reprise, reponses_par_defaut

DEFINITIONS = pathlib.Path("cas/definitions")
MODELES = {"aucun": None, "modèle Capella vide": "cas/modeles/vide/empty.aird"}
SORTIE = pathlib.Path("sorties")   # runs, reprise et exports (même dossier que run.py)


def lister_cas(dossier: pathlib.Path = DEFINITIONS) -> list[str]:
    return sorted(p.stem for p in dossier.glob("*.json"))


def _graphe(meta: dict, sortie: pathlib.Path, run_id: str):
    cas = json.loads(pathlib.Path(meta["cas"]).read_text(encoding="utf-8"))
    llm = creer_llm(meta["llm"], reponses_faux=reponses_par_defaut(pathlib.Path(meta["cas"]), cas))
    g = construire_graphe(llm, sortie / run_id, checkpointer=points_de_reprise(sortie), modele=meta["modele"])
    return g, cas, {"configurable": {"thread_id": run_id}}


def _meta(sortie: pathlib.Path, run_id: str) -> dict:
    return json.loads((sortie / "reprise" / f"{run_id}.json").read_text(encoding="utf-8"))


ACCORDS = {"ok", "oui", "accord", "valide", "validé", "je valide", "d'accord", "c'est bon", "go", "parfait"}


def cas_depuis_message(texte: str) -> dict:
    """Premier message du chat -> cas. Des exigences (puces, numéros ou « ... doit ... ») donnent S2 ;
    sinon le texte est une consigne seule (S1)."""
    exigences, besoin = [], []
    for ligne in (l.strip() for l in texte.splitlines() if l.strip()):
        puce = re.match(r"^(?:[-*•]|\d+[.)]|REQ-\d+\s*:?)\s*(.+)$", ligne)
        if puce or re.search(r"\bdoit\b|\bdoivent\b|\bshall\b", ligne, re.I):
            exigences.append(puce.group(1) if puce else ligne)
        else:
            besoin.append(ligne)
    if exigences:
        return {"scenario": "S2", "besoin": " ".join(besoin), "exigences_fournies": exigences}
    return {"scenario": "S1", "besoin": " ".join(besoin)}


def est_accord(message: str) -> bool:
    return message.strip().lower().rstrip(" !.") in ACCORDS


def lancer(nom_cas: str | dict, llm: str, modele: str | None = None, max_corrections: int = 3,
           sortie: pathlib.Path | None = None) -> str:
    """Lance la chaîne jusqu'à la pause humaine (ou jusqu'à l'échec) et renvoie l'identifiant du run.
    nom_cas : nom d'un cas de cas/definitions, ou cas écrit dans le chat (enregistré avec le run)."""
    sortie = sortie or SORTIE
    run_id = uuid.uuid4().hex[:8]
    (sortie / "reprise").mkdir(parents=True, exist_ok=True)
    if isinstance(nom_cas, dict):
        chemin = sortie / "reprise" / f"{run_id}_cas.json"
        chemin.write_text(json.dumps(nom_cas, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        chemin = DEFINITIONS / f"{nom_cas}.json"
    cas = json.loads(chemin.read_text(encoding="utf-8"))
    meta = {"cas": str(chemin), "llm": llm, "modele": modele, "max_corrections": max_corrections,
            "reponses": str(reponses_par_defaut(chemin, cas)), "origine": "interface"}   # format de run.py
    (sortie / "reprise" / f"{run_id}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    g, cas, config = _graphe(meta, sortie, run_id)
    g.invoke({"cas": cas, "max_corrections": max_corrections}, config)
    return run_id


def decider(run_id: str, verdict: str, commentaire: str = "",
            sortie: pathlib.Path | None = None) -> None:
    """Reprend le run à la pause humaine avec la décision de l'ingénieur."""
    sortie = sortie or SORTIE
    if verdict not in ("accord", "refus"):
        raise ValueError(f"verdict attendu accord ou refus, reçu {verdict!r}")
    g, _, config = _graphe(_meta(sortie, run_id), sortie, run_id)
    g.invoke(Command(resume={"verdict": verdict, "commentaire": commentaire}), config)


def lire(run_id: str, sortie: pathlib.Path | None = None) -> dict:
    """État du run pour l'affichage : en pause (à valider) ou terminé (statut, fichiers, journal)."""
    sortie = sortie or SORTIE
    g, _, config = _graphe(_meta(sortie, run_id), sortie, run_id)
    instantane = g.get_state(config)
    valeurs = instantane.values
    pauses = [i.value for t in instantane.tasks for i in t.interrupts]
    return {"en_pause": bool(pauses), "pause": pauses[0] if pauses else None,
            "statut": valeurs.get("statut"), "etat": valeurs.get("etat"), "journal": valeurs.get("journal", []),
            "fichiers": valeurs.get("fichiers", []), "corrections": valeurs.get("corrections", 0),
            "consommation": valeurs.get("consommation", [])}


def tableaux(etat: dict) -> dict[str, list[dict]]:
    """Lignes à afficher par onglet ; les exigences portent leurs fonctions sources (critère soutenance 2)."""
    fct = {f["id"]: f["nom"] for f in etat.get("fonctions", [])}
    sources: dict[str, list[str]] = {}
    for l in etat.get("liens", []):
        sources.setdefault(l["exigence"], []).append(f'{l["fonction"]} {fct.get(l["fonction"], "?")}')
    noms = fct | {c["id"]: c["nom"] for c in etat.get("capacites", []) + etat.get("chaines", [])}
    for c in etat.get("contraintes", []):   # exigence non fonctionnelle : élément contraint (Constraint Capella)
        sources.setdefault(c["exigence"], []).append(
            "Système" if c["element"] == "Systeme" else f'{c["element"]} {noms.get(c["element"], "?")}')
    return {
        "Capacités": [{"id": c["id"], "nom": c["nom"], "fonctions": ", ".join(c["fonctions"])}
                      for c in etat.get("capacites", [])],
        "Fonctions": [{"id": f["id"], "nom": f["nom"], "allouée à": f.get("allouee_a", ""),
                       "parent": f.get("parent") or ""} for f in etat.get("fonctions", [])],
        "Échanges": [{"id": e["id"], "nom": e["nom"], "source": f'{e["source_fct"]} {fct.get(e["source_fct"], "?")}',
                      "cible": f'{e["cible_fct"]} {fct.get(e["cible_fct"], "?")}'} for e in etat.get("echanges", [])],
        "Chaînes": [{"id": c["id"], "nom": c["nom"], "fonctions": " > ".join(c["fonctions"])}
                    for c in etat.get("chaines", [])],
        "Exigences": [{"id": r["id"], "texte": r["texte"],
                       "nature": "contrainte" if r.get("nature") == "non_fonctionnelle" else "fonctionnelle",
                       "fonctions sources": " ; ".join(sources.get(r["id"], [])) or "AUCUNE"}
                      for r in etat.get("exigences", [])],
    }
