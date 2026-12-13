"""SF6 : construction du graphe LangGraph.

qualifier -> [S2] agent_sa -> agent_exigences -> controle -> validation_humaine -> export -> agent_documentaire
                   ^                ^                 |              |
                   |                +-- correction ---+              |   (boucle bornée par max_corrections)
                   +------ correction SA ou refus ----+--------------+
S1, S2 et S3 suivent le même chemin ; seules l'entrée et la consigne de l'agent SA changent.

Génération pas à pas (pas_a_pas dans l'entrée du graphe) : une pause de plus, après l'agent SA, pour valider
l'analyse système avant que l'agent Exigences ne s'appuie dessus :
agent_sa -> controle_sa -> validation_sa -> agent_exigences -> controle -> validation_humaine -> ...
   ^           |                |
   +-----------+-- correction --+-- refus (l'analyse système est refaite, puis revalidée)
Un refus de la proposition finale ramène aussi à la validation de l'analyse système. Sans pas_a_pas : inchangé.

Révision de la rédaction seule (cas.revision.portee = "redaction") : qualifier -> controle -> validation_humaine ->
export -> agent_documentaire, sans agent SA ni Exigences ; un refus commenté repasse par validation_humaine.
"""
from __future__ import annotations
import functools
import json
import pathlib
from collections.abc import Callable
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from sf3.reparation import charger_json
from . import noeuds
from .noeuds import EtatGraphe


def echec(etat: EtatGraphe) -> dict:
    return {"statut": "echec", "journal": ["SF6 : anomalies bloquantes après la dernière correction"]}


def apres_qualification(etat: EtatGraphe) -> str:
    if etat.get("statut") == "echec":
        return END
    if noeuds.redaction_seule(etat):   # révision de la rédaction seule : aucun agent du modèle
        return "controle"
    return "agent_sa"


def apres_agent_sa(etat: EtatGraphe) -> str:
    """Réponse SA illisible (JSON cassé ou tronqué) : l'agent Exigences n'a pas de modèle sur lequel travailler,
    on économise son appel et SF3 renvoie directement la correction à l'agent SA. Pas à pas, tant que l'analyse
    système du cycle n'est pas validée : contrôle de la SA seule, puis pause."""
    if etat.get("pas_a_pas") and not etat.get("sa_validee"):
        return "controle_sa"
    try:
        d, _ = charger_json(etat.get("sortie_sa") or "")
    except json.JSONDecodeError:
        return "controle"
    return "agent_exigences" if isinstance(d, dict) else "controle"


agent_responsable = noeuds.agent_responsable   # nom historique, utilisé par les tests


def apres_controle(etat: EtatGraphe) -> str:
    if noeuds.redaction_seule(etat):   # modèle inchangé : jamais de correction par les agents
        return "echec" if any(a["niveau"] == "structure" for a in etat.get("anomalies", [])) else "validation_humaine"
    # les défauts préexistants de traçabilité du modèle d'entrée (S3) sont montrés à l'ingénieur, pas corrigés en
    # boucle ; un défaut de structure l'est toujours (il ne peut pas être écrit dans Capella). Pas à pas : de même pour
    # les défauts de traçabilité d'une analyse système déjà validée (marqués sa_validee par le contrôle)
    anomalies = [a for a in etat.get("anomalies", [])
                 if (not a.get("preexistante") and not a.get("sa_validee")) or a["niveau"] == "structure"]
    if not anomalies:
        return "validation_humaine"
    if etat["corrections"] <= etat.get("plafond", etat["max_corrections"]):
        agents = {agent_responsable(a) for a in anomalies}
        return "agent_sa" if "agent_sa" in agents else "agent_exigences"
    if any(a["niveau"] == "structure" for a in anomalies):
        return "echec"
    return "validation_humaine"   # anomalies de traçabilité restantes : l'ingénieur tranche


def apres_controle_sa(etat: EtatGraphe) -> str:
    """Pas à pas : l'agent SA corrige ses anomalies (même borne que le contrôle complet) avant la pause."""
    anomalies = [a for a in etat.get("anomalies", []) if not a.get("preexistante") or a["niveau"] == "structure"]
    if not anomalies:
        return "validation_sa"
    if etat["corrections"] <= etat.get("plafond", etat["max_corrections"]):
        return "agent_sa"
    if any(a["niveau"] == "structure" for a in anomalies):
        return "echec"
    return "validation_sa"   # traçabilité restante : l'ingénieur tranche


def apres_validation(etat: EtatGraphe) -> str:
    if etat["statut"] == "en_cours" and noeuds.redaction_seule(etat):
        return "validation_humaine"   # refus commenté : la demande s'affine, sans aucun agent du modèle
    return {"approuve": "export", "en_cours": "agent_sa"}.get(etat["statut"], END)


def apres_validation_sa(etat: EtatGraphe) -> str:
    if etat.get("statut") != "en_cours":
        return END   # refus au-delà de la borne
    return "agent_exigences" if etat.get("sa_validee") else "agent_sa"


def construire_graphe(llm, dossier_sortie: str | pathlib.Path, checkpointer=None,
                      remplacements: dict[str, Callable] | None = None,
                      modele: str | pathlib.Path | None = None, en_place: bool = False,
                      consignes: dict[str, list[str]] | None = None):
    """llm : modèle chat LangChain (FauxLLM ou vrai). remplacements : {nom_noeud: fonction(etat) -> dict}.
    modele : .aird Capella ; s'il est donné, l'export écrit l'état approuvé dans une copie, ou directement
    dans le projet si en_place (import automatique après sauvegarde).
    consignes : consignes personnalisées de l'ingénieur par agent ({"sa": [...]}, commandes « / » de l'interface),
    ajoutées à la fin des prompts système ; absentes (run.py, benchmark) : consignes par défaut."""
    n: dict[str, Callable] = {
        "qualifier": noeuds.qualifier,
        "agent_sa": functools.partial(noeuds.agent_sa, llm=llm, consignes=consignes),
        "agent_exigences": functools.partial(noeuds.agent_exigences, llm=llm, consignes=consignes),
        "controle": noeuds.controle,
        "controle_sa": functools.partial(noeuds.controle, sa_seule=True),
        "validation_sa": noeuds.validation_sa,
        "validation_humaine": noeuds.validation_humaine,
        "export": functools.partial(noeuds.export, dossier=pathlib.Path(dossier_sortie),
                                    modele=pathlib.Path(modele) if modele else None, en_place=en_place),
        "agent_documentaire": functools.partial(noeuds.agent_documentaire, llm=llm,
                                                dossier=pathlib.Path(dossier_sortie), consignes=consignes),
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
    g.add_conditional_edges("qualifier", apres_qualification, ["agent_sa", "controle", END])
    g.add_conditional_edges("agent_sa", apres_agent_sa, ["agent_exigences", "controle", "controle_sa"])
    g.add_conditional_edges("controle_sa", apres_controle_sa, ["agent_sa", "validation_sa", "echec"])
    g.add_conditional_edges("validation_sa", apres_validation_sa, ["agent_exigences", "agent_sa", END])
    g.add_edge("agent_exigences", "controle")
    g.add_conditional_edges("controle", apres_controle,
                            ["agent_sa", "agent_exigences", "validation_humaine", "echec"])
    g.add_conditional_edges("validation_humaine", apres_validation,
                            ["export", "agent_sa", "validation_humaine", END])
    g.add_edge("export", "agent_documentaire")
    for fin in ("echec", "agent_documentaire"):
        g.add_edge(fin, END)
    return g.compile(checkpointer=checkpointer or InMemorySaver())
