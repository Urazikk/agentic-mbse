---
titre: Architecture technique finale
numero: 208
date: 11/12/2026
---

![Architecture technique effectivement construite, bilan au 11/12/2026](architecture_finale.png)

**Lecture.** Trois accès mènent au **même moteur** : l'interface Streamlit (poste avec Python), l'application de
bureau V2 (Mac et Windows, Python et Capella embarqués) et une image Docker (sur le poste avec Docker Desktop, ou
web app sur un serveur de l'entreprise, navigateur seul). Le moteur est un graphe LangGraph déterministe : qualification de l'entrée, agent SA, agent
Exigences (appels au LLM), réparation et contrôles SF3, correction bornée, puis pause humaine.
Seul un accord déclenche l'export : le code, jamais le LLM, écrit l'état approuvé dans une **copie** du modèle avec
capellambse ; si Capella est configuré (hors Docker), il la valide en ligne de commande ; l'agent documentaire, qui
appelle aussi le LLM, rédige la spécification.

## Flux, protocoles et frontières

| Flux | Protocole, format | Frontière |
|---|---|---|
| Navigateur ou fenêtre native vers le serveur V2 | HTTP JSON (`studio/API_CONTRACT.md`), jeton anti-CSRF, même origine | Poste et Docker du poste : 127.0.0.1 seulement. Serveur : hôtes listés, HTTP Basic ou SSO en amont ; HTTPS (proxy) à la charge de l'hébergeur, indispensable avec HTTP Basic |
| Moteur vers LLM | API compatible OpenAI (Chat Completions), réponse JSON forcée ; HTTPS vers un LLM distant | Seul flux de l'analyse ; LLM interne imposé en mode serveur Docker configuré (pas en Docker sur le poste) |
| Dictée (V1, optionnelle) | audio vers Voxtral | Exception : part chez Mistral quel que soit le LLM choisi (l'installation télécharge aussi des composants) |
| Agents vers contrôles | `EtatSRD` (pydantic), identifiants `CAP/FCT/EXC/CHN/REQ/CTR-nnn` | Contrat entre tous les agents |
| Export vers modèle | API Python capellambse 0.8 ; fichiers `.capella`/`.aird` XML | Copie par défaut ; original modifié seulement après accord et sauvegarde (`--en-place`) |
| Export vers Capella | processus `capellac` (ligne de commande), rapport HTML | Poste de l'ingénieur ; absent de l'image Docker |
| Reprise | SQLite (checkpointer LangGraph) | Données locales (`sorties/` ou volume `/data`) |

## Statut réel de chaque composant

| Composant | SF | Statut |
|---|---|---|
| Qualification S1, S2, S3 ; documents PDF, Word, projet Capella | SF1 | implémenté et intégré |
| Agents SA et Exigences | SF2 | implémenté et intégré |
| Réparation de forme, contrôles niveaux 1 et 2 | SF3 | implémenté et intégré |
| Validation humaine, refus commenté, reprise, génération pas à pas | SF4 | implémenté et intégré |
| Export capellambse sur copie, vérification sans Capella | SF5 | implémenté et intégré |
| Validation `capellac`, optionnelle (Windows ; Mac ARM dans la V2 ; pas dans Docker) | SF5 | implémenté et intégré |
| Diagrammes natifs [SAB] et [SDFB] | SF5 | intégré dans la V2 depuis le 04/12 (V1 : désactivé ; réserve D5 en thème sombre) |
| Agent documentaire, spécification Word | SF5 | implémenté et intégré |
| Graphe LangGraph, journal | SF6 | implémenté et intégré |
| Choix du LLM, consommation, quota | SF7 | intégré ; quota partiel (aucun en-tête dans les réponses Gemini observées, affichage V2 à compléter) |
| Faux LLM (démo sans clé, 3 scénarios) | SF7 | préenregistré |
| Interface Streamlit, lanceurs double-clic | SF4, SF8 | implémenté et intégré |
| Application de bureau V2 (installeurs DMG et EXE) | SF8 | implémenté et intégré (paquets de test non signés) |
| Web app Docker (serveur), LLM interne imposé | SF8 | implémenté et intégré (essayé hors Thales le 03/12) |
| LLM (Gemini, Mistral, interne), Capella 7.0.1, Requirements | externe | fourni par un tiers |

## Ce qui a changé depuis la phase 2 (04/11), et pourquoi

| Changement | Déclencheur |
|---|---|
| **LLM par défaut : gemini-lite** au lieu de codestral | 29/11 : 402 sur le compte Mistral de l'équipe sans facturation. Essai exploratoire avant de changer : 17 runs sur 17 validés, F1 liens 0,92 (codestral 0,94, séries non homogènes) |
| Message `BOUCLE` qui nomme la fonction et le champ à changer | 29/11 : analyse AIDA S2 refusée par Capella (règle DCOM_23, échange d'une fonction vers elle-même) ; relancée : 0 erreur |
| S1 sur deux niveaux, demandé et contrôlé (`DECOMPOSITION_ABSENTE`) | Recette Windows du 24/11 : SA sur un seul niveau |
| Défauts corrigés, dont un même run exécuté deux fois (`docs/notes_version_1.0.md`) | Recette Windows du 17 au 28/11 |
| **Application de bureau V2** : serveur HTTP local + interface web sans dépendance, moteur figé par PyInstaller | Installation sans Python ni terminal ; même moteur, aucune règle métier dupliquée |
| **Docker** : une image (Hugo), sur le poste (clé au choix) ou en web app serveur (LLM interne imposé, réglages verrouillés) | Demande du professeur pour Thales : en mode serveur, rien à installer sur les postes, aucun texte vers un LLM public |
| Démo sans clé étendue aux 3 scénarios | Évaluation sans clé API par le professeur |
| Diagrammes natifs activés dans la V2, désactivés dans la V1 | 21/11 : 6 points sur 8 OK ; 30/11 : D5 encore KO en thème sombre ; 04/12 : activation V2 avec réserve, avant la recette complète 8/8 prévue |
| Génération pas à pas (option) | 05/12 : valider l'analyse système avant que l'agent Exigences s'y appuie |

Inchangé : le LLM ne touche jamais au XML, écriture sur une copie par défaut, flux fixé par le code (l'export suit
la validation), LLM seul destinataire du contenu analysé (hors dictée optionnelle).

## Correspondance SF et composants

SF1 `interface/document.py`, `session.py`, nœud `qualifier` · SF2 `orchestration/noeuds.py`, `prompts.py` ·
SF3 `sf3/reparation.py`, `controles.py` · SF4 nœud `validation_humaine`, `interface/`, `studio/web/` ·
SF5 `sf5/export_capella.py`, `verification.py`, `import_capella.py`, `documentaire.py` · SF6 `orchestration/graphe.py` ·
SF7 `orchestration/llm.py`, `quota.py`, `benchmark/fournisseurs.py` · SF8 `installer.*`, `studio/`, `Dockerfile`.
