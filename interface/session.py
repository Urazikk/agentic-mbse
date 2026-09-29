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
from collections.abc import Callable
from langgraph.types import Command
from orchestration.graphe import construire_graphe
from orchestration.llm import creer_llm
from orchestration.run import points_de_reprise, reponses_par_defaut

DEFINITIONS = pathlib.Path("cas/definitions")
MODELES = {"aucun": None, "modèle Capella vide": "cas/modeles/vide/empty.aird"}
SORTIE = pathlib.Path("sorties")   # runs, reprise et exports (même dossier que run.py)


def etape_lisible(noeud: str, maj: dict) -> str:
    """Ligne de suivi d'une étape du graphe, pour l'ingénieur."""
    journal = maj.get("journal") or [""]
    if maj.get("statut") == "echec" or noeud == "echec":
        return f"Arrêt : {journal[-1]}"
    tokens = sum(c.get("entree", 0) + c.get("sortie", 0) for c in maj.get("consommation", []))
    if noeud == "controle":
        n = len([a for a in maj.get("anomalies", []) if not a.get("preexistante")])
        suite = "correction automatique demandée" if "corrections" in maj else "proposition prête"
        return f"Contrôles SF3 : {n} anomalie(s), {suite}" if n else "Contrôles SF3 : aucune anomalie"
    if noeud == "validation_humaine":
        return "Accord de l'ingénieur" if maj.get("statut") == "approuve" else "Refus transmis aux agents"
    if noeud == "export":
        return "Export : " + ", ".join(pathlib.Path(f).name for f in maj.get("fichiers", []))
    libelles = {"qualifier": "Entrées qualifiées",
                "agent_sa": "Agent SA : analyse système proposée",
                "agent_exigences": "Agent Exigences : exigences, liens et contraintes proposés"}
    return libelles.get(noeud, noeud) + (f" ({tokens} tokens)" if tokens else "")


def _derouler(g, entree, config: dict, suivi: Callable[[str], None] | None) -> None:
    """Exécute le graphe jusqu'à la pause ou la fin, en signalant chaque étape terminée."""
    for maj in g.stream(entree, config, stream_mode="updates"):
        for noeud, valeurs in maj.items():
            if suivi and noeud != "__interrupt__" and isinstance(valeurs, dict):
                suivi(etape_lisible(noeud, valeurs))


SEUIL_DETAIL = 15   # au-delà, le schéma montre par défaut les seules fonctions principales


def replier(etat: dict) -> dict:
    """Vue des fonctions principales : chaque sous-fonction est remplacée par son ancêtre ; les échanges
    entre deux mêmes fonctions principales sont regroupés, ceux internes à une fonction disparaissent."""
    fonctions = etat.get("fonctions", [])
    parents = {f["id"]: f.get("parent") for f in fonctions}

    def racine(fid: str) -> str:
        vus = set()
        while parents.get(fid) in parents and fid not in vus:
            vus.add(fid)
            fid = parents[fid]
        return fid

    sous = {}
    for f in fonctions:
        if racine(f["id"]) != f["id"]:
            sous[racine(f["id"])] = sous.get(racine(f["id"]), 0) + 1
    racines = [{**f, "parent": None, "nom": f["nom"] + (f" (+{sous[f['id']]} sous-fonction{'s' if sous[f['id']] > 1 else ''})" if f["id"] in sous else "")}
               for f in fonctions if racine(f["id"]) == f["id"]]
    groupes: dict[tuple[str, str], list[str]] = {}
    for x in etat.get("echanges", []):
        if x["source_fct"] in parents and x["cible_fct"] in parents:
            cle = (racine(x["source_fct"]), racine(x["cible_fct"]))
            if cle[0] != cle[1]:
                groupes.setdefault(cle, []).append(x["nom"])
    echanges = [{"id": f"EXC-{i:03d}", "nom": noms[0] if len(noms) == 1 else f"{len(noms)} échanges",
                 "source_fct": a, "cible_fct": b} for i, ((a, b), noms) in enumerate(groupes.items(), 1)]
    chaines = []
    for c in etat.get("chaines", []):
        suite = [racine(f) for f in c["fonctions"] if f in parents]
        chaines.append({**c, "fonctions": [f for i, f in enumerate(suite) if i == 0 or f != suite[i - 1]]})
    return {**etat, "fonctions": racines, "echanges": echanges, "chaines": chaines}


def schema_dot(etat: dict, chaine: str | None = None, detail: bool = True) -> str:
    """Schéma DOT de la SA : fonctions regroupées par Système et acteurs (sous-fonctions dans leur fonction
    principale), échanges fonctionnels en flèches. Avec chaine, ses fonctions et échanges sont mis en évidence.
    detail=False : fonctions principales seulement (voir replier)."""
    if not detail:
        etat = replier(etat)
    def q(t: str) -> str:
        return '"' + str(t).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    fonctions = etat.get("fonctions", [])
    ids = {f["id"] for f in fonctions}
    enfants: dict[str, list[dict]] = {}
    for f in fonctions:
        if f.get("parent") in ids:
            enfants.setdefault(f["parent"], []).append(f)
    ch = next((c for c in etat.get("chaines", []) if c["id"] == chaine), None)
    dans_chaine = set(ch["fonctions"]) if ch else set()
    suite = set(zip(ch["fonctions"], ch["fonctions"][1:])) if ch else set()
    lignes = ["digraph SA {", "  rankdir=TB; compound=true; nodesep=0.3;",
              '  node [shape=box, style="rounded,filled", fillcolor="#FFFFFF", color="#5B7083", '
              'fontname="Helvetica", fontsize=11];',
              '  edge [color="#8A99A8", fontname="Helvetica", fontsize=9];']

    def noeud(f: dict, retrait: str) -> None:
        style = ', fillcolor="#D6ECFA", color="#0B5394", penwidth=2' if f["id"] in dans_chaine else ""
        lignes.append(f'{retrait}{q(f["id"])} [label={q(f["id"] + chr(10) + f["nom"])}{style}];')

    def bloc(f: dict, retrait: str) -> None:
        if f["id"] in enfants:
            lignes.append(f'{retrait}subgraph {q("cluster_" + f["id"])} {{ label={q(f["id"] + " " + f["nom"])}; '
                          'style="rounded,dashed"; color="#8A99A8"; fontsize=10;')
            for e in enfants[f["id"]]:
                bloc(e, retrait + "  ")
            lignes.append(f"{retrait}}}")
        else:
            noeud(f, retrait)

    proprietaires: dict[str, list[dict]] = {}
    for f in fonctions:
        if f.get("parent") not in ids:
            proprietaires.setdefault(f.get("allouee_a") or "Systeme", []).append(f)
    for i, (qui, racines) in enumerate(sorted(proprietaires.items(), key=lambda x: x[0] != "Systeme")):
        systeme = qui == "Systeme"
        lignes.append(f'  subgraph cluster_{i} {{ label={q("Système" if systeme else "Acteur : " + qui)}; '
                      f'style="rounded,filled"; fillcolor="{"#EEF5FB" if systeme else "#F4F4F2"}"; '
                      f'color="{"#0B5394" if systeme else "#A0A4A8"}"; fontname="Helvetica-Bold";')
        for f in racines:
            bloc(f, "    ")
        lignes.append("  }")
    def feuille(fid: str) -> str:   # une flèche vers une fonction décomposée vise le bord de son cadre
        return feuille(enfants[fid][0]["id"]) if fid in enfants else fid

    for x in etat.get("echanges", []):
        src, dst = x["source_fct"], x["cible_fct"]
        if src not in ids or dst not in ids:
            continue
        attributs = [f"label={q(x['nom'])}"]
        if src in enfants:
            attributs.append(f"ltail={q('cluster_' + src)}")
        if dst in enfants:
            attributs.append(f"lhead={q('cluster_' + dst)}")
        if (src, dst) in suite:
            attributs.append('color="#0B5394", fontcolor="#0B5394", penwidth=2.2')
        lignes.append(f'  {q(feuille(src))} -> {q(feuille(dst))} [{", ".join(attributs)}];')
    lignes.append("}")
    return "\n".join(lignes)


def lister_cas(dossier: pathlib.Path = DEFINITIONS) -> list[str]:
    return sorted(p.stem for p in dossier.glob("*.json"))


def _graphe(meta: dict, sortie: pathlib.Path, run_id: str):
    cas = json.loads(pathlib.Path(meta["cas"]).read_text(encoding="utf-8"))
    llm = creer_llm(meta["llm"], reponses_faux=reponses_par_defaut(pathlib.Path(meta["cas"]), cas))
    g = construire_graphe(llm, sortie / run_id, checkpointer=points_de_reprise(sortie), modele=meta["modele"],
                          en_place=meta.get("en_place", False))
    return g, cas, {"configurable": {"thread_id": run_id}}


def _meta(sortie: pathlib.Path, run_id: str) -> dict:
    return json.loads((sortie / "reprise" / f"{run_id}.json").read_text(encoding="utf-8"))


# Accord : message fait uniquement de ces mots (« Ok, c'est bon. », « Oui, je valide. », souvent dictés), dont au
# moins un mot clé. Au moindre autre mot (« ok mais ajoute... », « pas ok »), c'est un refus commenté : dans le doute,
# rien n'est écrit dans le modèle (critère 3).
MOTS_CLES_ACCORD = {"ok", "okay", "oui", "accord", "d'accord", "valide", "validé", "valider", "validée", "approuve",
                    "approuvé", "j'approuve", "parfait", "go", "exporte", "exporter", "bon", "nickel", "top"}
MOTS_ACCORD = MOTS_CLES_ACCORD | {"je", "j'ai", "c'est", "ça", "ca", "me", "va", "très", "bien", "tout", "est",
                                  "et", "vas-y", "allez", "merci", "super", "parfaitement", "le", "la", "modèle"}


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
    mots = re.findall(r"[\w'-]+", message.lower().replace("\u2019", "'"))
    return bool(mots) and set(mots) <= MOTS_ACCORD and bool(set(mots) & MOTS_CLES_ACCORD)


def lancer(nom_cas: str | dict, llm: str, modele: str | None = None, max_corrections: int = 3,
           sortie: pathlib.Path | None = None, en_place: bool = False,
           suivi: Callable[[str], None] | None = None) -> str:
    """Lance la chaîne jusqu'à la pause humaine (ou jusqu'à l'échec) et renvoie l'identifiant du run.
    nom_cas : nom d'un cas de cas/definitions, ou cas écrit dans le chat (enregistré avec le run).
    suivi : appelé avec une ligne lisible à la fin de chaque étape (affichage en direct)."""
    sortie = sortie or SORTIE
    run_id = uuid.uuid4().hex[:8]
    (sortie / "reprise").mkdir(parents=True, exist_ok=True)
    if isinstance(nom_cas, dict):
        chemin = sortie / "reprise" / f"{run_id}_cas.json"
        chemin.write_text(json.dumps(nom_cas, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        chemin = DEFINITIONS / f"{nom_cas}.json"
    cas = json.loads(chemin.read_text(encoding="utf-8"))
    meta = {"cas": str(chemin), "llm": llm, "modele": modele, "en_place": bool(en_place and modele),
            "max_corrections": max_corrections,
            "reponses": str(reponses_par_defaut(chemin, cas)), "origine": "interface"}   # format de run.py
    (sortie / "reprise" / f"{run_id}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    g, cas, config = _graphe(meta, sortie, run_id)
    _derouler(g, {"cas": cas, "max_corrections": max_corrections}, config, suivi)
    return run_id


def decider(run_id: str, verdict: str, commentaire: str = "",
            sortie: pathlib.Path | None = None, suivi: Callable[[str], None] | None = None) -> None:
    """Reprend le run à la pause humaine avec la décision de l'ingénieur."""
    sortie = sortie or SORTIE
    if verdict not in ("accord", "refus"):
        raise ValueError(f"verdict attendu accord ou refus, reçu {verdict!r}")
    g, _, config = _graphe(_meta(sortie, run_id), sortie, run_id)
    _derouler(g, Command(resume={"verdict": verdict, "commentaire": commentaire}), config, suivi)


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
    return {
        "Capacités": [{"id": c["id"], "nom": c["nom"], "fonctions": ", ".join(c["fonctions"])}
                      for c in etat.get("capacites", [])],
        "Fonctions": [{"id": f["id"], "nom": f["nom"], "allouée à": f.get("allouee_a", ""),
                       "parent": f.get("parent") or ""} for f in etat.get("fonctions", [])],
        "Échanges": [{"id": e["id"], "nom": e["nom"], "source": f'{e["source_fct"]} {fct.get(e["source_fct"], "?")}',
                      "cible": f'{e["cible_fct"]} {fct.get(e["cible_fct"], "?")}'} for e in etat.get("echanges", [])],
        "Chaînes": [{"id": c["id"], "nom": c["nom"], "fonctions": " > ".join(c["fonctions"])}
                    for c in etat.get("chaines", [])],
        "Exigences": [{"id": r["id"], "texte": r["texte"], "fonctions sources": " ; ".join(sources.get(r["id"], []))
                       or "AUCUNE"} for r in etat.get("exigences", [])],
        "Contraintes": [{"id": c["id"], "texte": c["texte"], "origine": c.get("origine") or "",
                         "éléments contraints": " ; ".join(c.get("elements", [])) or "AUCUN"}
                        for c in etat.get("contraintes", [])],
    }
