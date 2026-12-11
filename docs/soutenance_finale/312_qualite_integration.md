---
titre: Dossier de qualité technique et d'intégration
numero: 312
date: 11/12/2026
---

## Structuration et gestion de configuration

- **Dépôt** `github.com/Urazikk/agentic-mbse` : règle de travail (`CLAUDE.md`) = une branche et une pull request par
  évolution, pas de push direct sur `main`. Point d'entrée : `README.md` (installation), `CLAUDE.md` (état détaillé de chaque module,
  décisions datées et leur preuve).
- **Un dossier par service fonctionnel** : `sf3/` (contrat `EtatSRD`, contrôles, réparation), `orchestration/`
  (SF2, SF6, SF7), `sf5/` (export, Capella, documentaire), `sf8/` (diagnostic, rapport d'usage), `interface/` et
  `studio/` (SF4, accès), `cas/` (données publiques, références, comparateur), `benchmark/`, `tests/`.
- **Versions figées** (`constraints.txt`, régénération documentée) ; lint `ruff` imposé en CI.
- **Tests**, sans réseau ni clé (LLM simulé) : dernier résultat consigné ici, 05/12 sous Linux, 619 verts et
  1 ignoré (propre à Windows). La suite en compte 635 d'après `CLAUDE.md` ; pas de nouvelle exécution pour ce dossier.
  La CI définie (`tests.yml`) se déclenche sur les PR et les pushs sur `main`, hors changements de documentation
  seule : Ubuntu Python 3.11 à 3.13, Windows 3.12, lint, tests, démos S1, S2 et S3.
- **Part générée identifiée** : le code a été écrit avec un assistant de programmation (Claude Code) ; des commits le
  mentionnent en co-auteur, ce qui ne prouve pas à lui seul une relecture humaine complète. Les choix
  (architecture, seuils, cas de test, décisions LLM) et les recettes sur vrais postes relèvent de l'équipe.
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

**Preuves d'intégration observables.** Les démos CI en ligne de commande traversent le graphe et l'export (I1, I3,
I4) avec un LLM simulé ; I6 à I8 relèvent de leurs tests dédiés, I5 des essais avec Capella. Aussi :
`tests/test_studio_api.py` démarre le vrai serveur HTTP et le vrai moteur ; le workflow
`studio-distribution.yml` prévoit d'installer l'EXE sur Windows et de rejouer la démo jusqu'aux livrables ; le 03/12, l'image Docker
a mené une analyse réelle (LLM distant, 4 appels) jusqu'à l'export par l'API HTTP. Chaque run garde son journal
(étapes, anomalies par code, réparations, tokens) et, pour Capella, la sortie de chaque commande
(`sorties/<run>/capella_<étape>.log`).

**Défaillances traitées** : JSON du LLM illisible ou tronqué (réparé, sinon anomalie `FORMAT` renvoyée à l'agent) ;
quota (429 retenté, 402 expliqué) ; Capella absent ou workspace verrouillé (signalé avant toute copie) ; erreur
d'écriture (`export_incomplet`, état approuvé conservé ; import direct : projet restauré depuis la sauvegarde) ;
page rechargée pendant un appel (un seul déroulé par analyse).

## Scénario de remplacement d'un composant : le LLM (réalisé le 29/11)

**Situation.** Sur le compte de l'équipe, sans facturation, codestral (LLM mesuré et choisi) répond 402.
**Parties touchées.** Deux réglages : `PAR_DEFAUT` dans `benchmark/fournisseurs.py` et l'ordre
des fournisseurs proposés dans l'encart de clé (`interface/cle_api.ACCES`). Le connecteur, le graphe et le format
d'échange restent stables : tous les fournisseurs passent par la même interface I2 (API compatible OpenAI, sortie JSON
validée par `EtatSRD`). Un modèle se teste sans modifier le code (`plateforme:modele`, par exemple
`gemini:gemini-3.5-flash-lite`).
**Vérification.** Diagnostic (`python -m sf8.diagnostic --appel gemini-lite`), puis 17 runs sur 6 cas (1 à 5 par
cas), tous validés ; F1 liens 0,92 contre 0,94 pour codestral le 06/10, sur un code antérieur : comparaison
exploratoire. Une analyse complète jusqu'à Capella a ensuite révélé une boucle (DCOM_23) : le message du contrôle
SF3 a été corrigé le 29/11, et la relance a donné 0 erreur Capella (un seul run).
**Même mécanisme** pour la web app Docker en mode serveur : le LLM interne est branché par variables
d'environnement (`MBSE_LLM_URL`, `MBSE_LLM_MODELE`, clé facultative), sans reconstruire l'image.

## Difficultés de maintenance connues

capellambse 0.8 (4 contournements documentés dans `sf5/export_capella.py`) ; diagrammes natifs (XML Sirius écrit par
nous) ; `capellac` sensible au chemin d'installation sous Windows ; qualité dépendante du modèle de LLM : toute
retouche de prompt se mesure sur 5 runs avec un témoin.
