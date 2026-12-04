---
titre: Dossier de qualité technique et d'intégration
numero: 312
date: 04/12/2026
---

## Structuration et gestion de configuration

- **Dépôt** `github.com/Urazikk/agentic-mbse`, 206 commits, 59 pull requests (une branche par évolution, revue
  avant fusion sur `main`). Point d'entrée : `README.md` (installation), `CLAUDE.md` (état détaillé de chaque module,
  décisions datées et leur preuve).
- **Un dossier par service fonctionnel** : `sf3/` (contrat `EtatSRD`, contrôles, réparation), `orchestration/`
  (SF2, SF6, SF7), `sf5/` (export, Capella, documentaire), `sf8/` (diagnostic, rapport d'usage), `interface/` et
  `studio/` (SF4, accès), `cas/` (données publiques, références, comparateur), `benchmark/`, `tests/`.
- **Versions figées** (`constraints.txt`, régénération documentée) ; lint `ruff` imposé en CI.
- **Tests** : 616 (615 verts, 1 propre à Windows), aucun réseau ni clé ; LLM simulé. CI à chaque push : Ubuntu
  Python 3.11 à 3.13 et Windows 3.12, lint, tests, démos S1, S2 et S3 de bout en bout.
- **Part générée identifiée** : le code a été écrit avec un assistant de programmation (Claude Code) : 120 commits
  sur 206 sont signés par l'assistant. Chaque modification passe par une PR relue par un membre ; les choix
  (architecture, seuils, cas de test, décisions LLM) et les recettes sur vrais postes sont faits par l'équipe.
  Réutilisé tel quel : LangGraph, LangChain, capellambse, Streamlit, pydantic ; modèles de test sous licence
  (Capella samples, AIDA CC BY-SA, py-capellambse Apache-2.0).

## Matrice des interfaces

| # | Interface | Entre | Nature, format | Test d'intégration |
|---|---|---|---|---|
| I1 | Contrat d'état `EtatSRD` | agents SA et Exigences, SF3, export, documentaire | objet pydantic, JSON, IDs `CAP/FCT/EXC/CHN/REQ/CTR-nnn` | `tests/test_sf3.py`, `test_reparation.py` |
| I2 | Appel au LLM | nœuds du graphe, fournisseur | HTTPS, API compatible OpenAI via LangChain, JSON forcé ; tokens comptés | `tests/test_llm.py` (faux fournisseur), benchmark réel |
| I3 | Pause humaine | graphe, interface | `interrupt()` LangGraph, reprise par `Command(resume=...)` ; checkpoint SQLite | `tests/test_orchestration.py`, `test_interface.py` (AppTest) |
| I4 | Écriture du modèle | export, capellambse | API Python capellambse 0.8 ; `.capella` et `.aird` XML | `tests/test_sf5.py`, `sf5.verification` |
| I5 | Validation Capella | export, `capellac` | processus en ligne de commande, rapport HTML (cp1252) | `tests/test_import_capella.py`, `test_regles_capella.py`, recette Windows |
| I6 | API locale V2 | fenêtre native ou navigateur, `studio/server.py` | HTTP JSON (`studio/API_CONTRACT.md`), jeton anti-CSRF, révision de la proposition affichée | `tests/test_studio_api.py` (serveur HTTP réel, moteur réel) |
| I7 | Mode serveur Docker | conteneur, environnement | variables `MBSE_*`, HTTP Basic, hôtes autorisés, `/api/health` | `tests/test_studio_serveur.py`, `test_studio_docker.py` ; essais du conteneur (03 et 04/12) |
| I8 | Documents déposés | interface, pypdf, python-docx | PDF, Word, zip de projet borné | `tests/test_document.py` |

**Preuves d'intégration observables.** Les démos CI traversent toutes les interfaces sauf I5 (Capella absent de la
CI) ; `tests/test_studio_api.py` démarre le vrai serveur HTTP et le vrai moteur ; le workflow
`studio-distribution.yml` installe l'EXE sur Windows et rejoue la démo jusqu'aux livrables ; le 03/12, l'image Docker
a mené une analyse réelle (LLM distant, 4 appels) jusqu'à l'export par l'API HTTP. Chaque run garde son journal
(étapes, anomalies par code, réparations, tokens) et, pour Capella, la sortie de chaque commande
(`sorties/<run>/capella_<étape>.log`).

**Défaillances traitées** : JSON du LLM illisible ou tronqué (réparé, sinon anomalie `FORMAT` renvoyée à l'agent) ;
quota (429 retenté, 402 expliqué) ; Capella absent ou workspace verrouillé (signalé avant toute copie) ; erreur
d'écriture (`export_incomplet`, état approuvé conservé ; import direct : projet restauré depuis la sauvegarde) ;
page rechargée pendant un appel (un seul déroulé par analyse).

## Scénario de remplacement d'un composant : le LLM (réalisé le 29/11)

**Situation.** L'offre gratuite Mistral ferme : codestral, LLM mesuré et choisi, répond 402.
**Parties touchées.** Une seule ligne de configuration : `PAR_DEFAUT` dans `benchmark/fournisseurs.py`, et l'ordre
des fournisseurs proposés dans l'encart de clé (`interface/cle_api.ACCES`). Le graphe, les prompts, les contrôles et
l'export ne changent pas : tous les fournisseurs passent par la même interface I2 (API compatible OpenAI, sortie JSON
validée par `EtatSRD`). Un modèle se teste sans modifier le code (`plateforme:modele`, par exemple
`gemini:gemini-3.5-flash-lite`).
**Vérification.** Diagnostic (`python -m sf8.diagnostic --appel gemini-lite`), puis la mesure qui compte : 17 runs
sur les 6 cas, comparés à codestral (I1 100 %, F1 liens 0,92 contre 0,94), puis une analyse complète jusqu'à Capella.
Elle a révélé un défaut (boucle DCOM_23) corrigé dans SF3, pas dans le LLM. **Durée** : une soirée.
**Même mécanisme** pour la web app Docker : le LLM interne de l'entreprise est branché par trois variables
d'environnement, sans reconstruire l'image.

## Difficultés de maintenance connues

capellambse 0.8 (4 contournements documentés dans `sf5/export_capella.py`) ; diagrammes natifs (XML Sirius écrit par
nous) ; `capellac` sensible au chemin d'installation sous Windows ; qualité dépendante du modèle de LLM : toute
retouche de prompt se mesure sur 5 runs avec un témoin.
