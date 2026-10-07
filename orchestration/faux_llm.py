"""Faux LLM pour tester le graphe sans réseau ni clé API.

Implémente l'interface chat de LangChain : les nœuds ne changent pas quand on branche le vrai LLM.
Chaque agent (SA, EXIGENCES, DOCUMENTAIRE) a sa liste de réponses ; la dernière est répétée une fois la liste épuisée.
"""
from __future__ import annotations
import json
import pathlib
from typing import Any
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, SystemMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field

REPONSES = pathlib.Path(__file__).parent / "reponses_faux_llm"


def agent_de(messages: list[BaseMessage]) -> str:
    systeme = next((m.content for m in messages if isinstance(m, SystemMessage)), "")
    if "agent documentaire" in systeme:
        return "DOCUMENTAIRE"
    return "EXIGENCES" if "agent Exigences" in systeme else "SA"


class FauxLLM(BaseChatModel):
    reponses: dict[str, list[str]]
    appels: list[dict] = Field(default_factory=list)   # historique (agent, messages) pour les tests

    @property
    def _llm_type(self) -> str:
        return "faux"

    def _generate(self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None,
                  **kwargs: Any) -> ChatResult:
        agent = agent_de(messages)
        n = sum(a["agent"] == agent for a in self.appels)
        self.appels.append({"agent": agent, "messages": messages})
        liste = self.reponses.get(agent) or ["{}"]   # pas de rédaction prévue : spécification sans prose
        texte = liste[min(n, len(liste) - 1)]
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=texte))])


def depuis_fichier(chemin: str | pathlib.Path) -> FauxLLM:
    """Charge un jeu de réponses {"SA": [...], "EXIGENCES": [...]} ; les objets sont resérialisés en JSON."""
    d = json.loads(pathlib.Path(chemin).read_text(encoding="utf-8"))
    return FauxLLM(reponses={k: [r if isinstance(r, str) else json.dumps(r, ensure_ascii=False) for r in v]
                             for k, v in d.items()})
