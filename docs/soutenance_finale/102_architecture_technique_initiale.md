---
titre: Architecture technique et état de l'art composant
numero: 102
date: 11/12/2026
---

Architecture de départ, décidée en séquence 1 (septembre 2026) pour répondre au cahier des charges Thales. Ce qui a
changé en construisant, et pourquoi : documents 208 (consolidée) et 206 (choix des composants et preuves).

![Big Picture technique de la séquence 1](architecture_initiale.png)

**Lecture.** L'ingénieur fournit une consigne (S1), des exigences (S2) ou un modèle SA existant (S3). Un graphe
LangGraph qualifie l'entrée, appelle l'agent SA puis l'agent Exigences, qui ne produisent que du **JSON** validé par
un schéma pydantic commun (`EtatSRD`). Des contrôles automatiques renvoient les anomalies à l'agent concerné (nombre de
tours borné), puis le graphe **s'arrête** sur une pause humaine. Seul un accord mène à l'export : du **code**
(capellambse), jamais le LLM, écrit le modèle dans une **copie** du projet Capella, et la spécification est produite
depuis l'état approuvé.

## Exigences du cahier des charges qui dimensionnent l'architecture

| Contrainte | Conséquence sur l'architecture |
|---|---|
| Modèle rouvert sans erreur dans Capella (critère 1) | Le LLM ne touche jamais au XML : sortie JSON validée, écriture par une bibliothèque qui connaît le métamodèle |
| Chaque exigence reliée à sa fonction source (critère 2) | Un agent dédié aux exigences et un contrôle qui renvoie les exigences orphelines à l'agent, puis les signale à l'ingénieur (non bloquant dans l'implémentation actuelle) |
| Aucune écriture sans accord humain (critère 3) | Flux fixé par le code (graphe), pas par les agents ; l'export n'est atteignable que depuis la pause humaine |
| Installation hors ECE par un tiers (critère 4) | Python seul, versions figées, scripts d'installation, démonstration possible sans clé API |
| Mistral demandé par le tuteur, budget 200 € TTC, données d'ingénierie | Offre gratuite d'abord, exécution locale, seul flux sortant : le LLM ; uniquement des cas publics envoyés |

## État de l'art des composants et choix de la séquence 1

| Brique | Options étudiées | Choix | Pourquoi |
|---|---|---|---|
| Orchestration | Chaîne LangChain simple ; frameworks multi-agents autonomes (CrewAI, AutoGen, en maintenance depuis octobre 2025) ; script Python maison | **LangGraph** | Graphe explicite et testable, état partagé, [`interrupt()`](https://docs.langchain.com/oss/python/langgraph/interrupts) pour la pause humaine, reprise par checkpoint. Pour ce PoC, nous préférons un flux fixé par le code, où la validation (critère 3) et le nombre de tours se contrôlent directement. Aucune comparaison expérimentale entre ces options |
| Accès au LLM | SDK propre à chaque fournisseur ; LangChain | **LangChain** (API compatible OpenAI, JSON forcé) | Un seul connecteur pour comparer plusieurs modèles et fournisseurs sans changer le code |
| LLM | Famille Mistral (large, small, codestral, ministral) ; autres fournisseurs (Groq, Gemini) ; modèle local (Ollama) | **Mistral**, modèle à trancher par un banc d'essai | Consigne du tuteur, fournisseur européen ; le modèle est choisi sur des mesures (validité du JSON, justesse des liens), pas sur sa réputation |
| Représentation produite par le LLM | XML Capella direct ; SysML v2 textuel ; JSON validé par un schéma | **JSON + pydantic** | XML Capella : identifiants et références croisées `.capella`/`.aird`, une erreur rend le projet inouvrable. JSON : vérifiable, réparable, contrat unique entre les agents |
| Écriture du modèle | LLM qui écrit le XML ; Python4Capella (scripts dans Capella ouvert) ; export ReqIF des seules exigences ; [AI for Capella](https://www.obeosoft.com/fr/produits/ai-for-capella/) (Obeo : MCP, contrôle humain) | **capellambse** (Apache-2.0) sur une copie | Lit et écrit un modèle sans lancer Capella ; libre et gratuit, intégrable à notre graphe ; ReqIF ne porte pas la SA. AI for Capella est un produit éditeur, non essayé ni comparé expérimentalement |
| Contrôles | Revue humaine seule ; second LLM « vérificateur » | **Code** : niveau 1 structure, niveau 2 traçabilité ; niveau 3 (sens métier) laissé à l'ingénieur | Un contrôle déterministe ne se trompe pas de la même façon que l'agent qu'il contrôle |
| Interface | Interface web d'abord ; ligne de commande d'abord | **Ligne de commande**, interface ensuite (SF4) | Livrer d'abord la chaîne S2 complète et mesurable |
| Qualité | Tests manuels | **pytest + intégration continue GitHub**, faux LLM | Aucun test ne dépend du réseau ou d'une clé ; démos rejouables à chaque modification |

## Points à prouver en premier (spikes)

1. capellambse écrit-il bien des éléments **SA** que Capella 7.0 rouvre ? Premier essai : sans type explicite,
   `create()` créait des fonctions de la couche LA ; contournement retenu : toujours passer le type.
2. Un modèle Mistral de l'offre gratuite tient-il un JSON valide sur un cas réel, pas seulement sur un exemple jouet ?
3. La pause humaine de LangGraph permet-elle de reprendre plus tard sans rappeler les agents ?
