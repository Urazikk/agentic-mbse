"""SF6 : construction du graphe LangGraph.

qualifier -> [S2] agent_sa -> agent_exigences -> controle -> validation_humaine -> export
                                    ^                 |              |
                                    +-- correction ---+---- refus ---+   (boucle bornée par max_corrections)
S1 et S3 : nœud non_supporte en attendant leur branchement.
"""
from __future__ import annotations
import functools
import pathlib
from typing import Callable
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from . import noeuds
from .noeuds import EtatGraphe


def echec(etat: EtatGraphe) -> dict:
    return {"statut": "echec", "journal": ["SF6 : anomalies bloquantes après la dernière correction"]}


def apres_qualification(etat: EtatGraphe) -> str:
    if etat.get("statut") == "echec":
        return END
    return "agent_sa" if etat["cas"]["scenario"] == "S2" else "non_supporte"


def apres_controle(etat: EtatGraphe) -> str:
    anomalies = etat.get("anomalies", [])
    if not anomalies:
        return "validation_humaine"
    if etat["corrections"] <= etat["max_corrections"]:
        return "agent_sa"
    if any(a["niveau"] == "structure" for a in anomalies):
        return "echec"
    return "validation_humaine"   # anomalies de traçabilité restantes : l'ingénieur tranche


def apres_validation(etat: EtatGraphe) -> str:
    return {"approuve": "export", "en_cours": "agent_sa"}.get(etat["statut"], END)


def construire_graphe(llm, dossier_sortie: str | pathlib.Path, checkpointer=None,
                      remplacements: dict[str, Callable] | None = None):
    """llm : modèle chat LangChain (FauxLLM ou vrai). remplacements : {nom_noeud: fonction(etat) -> dict}."""
    n: dict[str, Callable] = {
        "qualifier": noeuds.qualifier,
        "non_supporte": noeuds.non_supporte,
        "agent_sa": functools.partial(noeuds.agent_sa, llm=llm),
        "agent_exigences": functools.partial(noeuds.agent_exigences, llm=llm),
        "controle": noeuds.controle,
        "validation_humaine": noeuds.validation_humaine,
        "export": functools.partial(noeuds.export, dossier=pathlib.Path(dossier_sortie)),
        "echec": echec,
    }
    inconnus = set(remplacements or {}) - set(n)
    if inconnus:
        raise KeyError(f"nœuds inconnus : {sorted(inconnus)}")
    n.update(remplacements or {})

    g = StateGraph(EtatGraphe)
    for nom, fn in n.items():
        g.add_node(nom, fn)
    g.add_edge(START, "qualifier")
    g.add_conditional_edges("qualifier", apres_qualification, ["agent_sa", "non_supporte", END])
    g.add_edge("agent_sa", "agent_exigences")
    g.add_edge("agent_exigences", "controle")
    g.add_conditional_edges("controle", apres_controle, ["agent_sa", "validation_humaine", "echec"])
    g.add_conditional_edges("validation_humaine", apres_validation, ["export", "agent_sa", END])
    for fin in ("non_supporte", "echec", "export"):
        g.add_edge(fin, END)
    return g.compile(checkpointer=checkpointer or InMemorySaver())
