---
titre: Kit de transmission finalisé
numero: 313
date: 04/12/2026
---

Dépôt `github.com/Urazikk/agentic-mbse`. README technique : `README.md` à la racine (installation, configuration,
lancement), complété par `V2/README.md` (application de bureau), `V2/docker/LISEZMOI.md` (Docker sur le poste), `docker/README.md` (web app serveur) et `CLAUDE.md` (état
détaillé de chaque module, décisions datées). Ce kit décrit ce qui existe au 04/12/2026, pas ce qui était prévu.

## 1. Présentation synthétique

**Problème.** L'analyse système ARCADIA (couche SA) d'un sujet, ses exigences et sa spécification demandent plusieurs
heures d'expert. **Solution.** Une chaîne d'agents LLM orchestrée par un graphe LangGraph déterministe propose la SA
(capacités, fonctions sur deux niveaux, échanges, chaînes, allocation), les exigences reliées à leur fonction source,
les contraintes et la spécification ; le code répare et contrôle ; l'ingénieur valide ; seul l'état approuvé est écrit,
par le code, dans une copie du modèle Capella. **Périmètre livré** : couche SA seule ; entrées S1 (consigne), S2
(exigences), S3 (modèle SA) ; Capella 7.0 ; plusieurs accès au même moteur (interface Streamlit, application de bureau,
Docker sur le poste, web app Docker sur un serveur).

## 2. Prise en main

| Pour | Faire | Durée |
|---|---|---|
| Voir fonctionner, sans clé | Paquets de la version 2.3 (`V2/README.md`) : application de bureau ou Docker (`Demarrer-Atelier-MBSE-Docker.cmd`, `http://127.0.0.1:18742`), puis « Explorer l'exemple » | 5 à 10 min |
| Déployer la web app | Paquet serveur : `./demarrer-serveur.sh`, `mbse.env`, `smoke_serveur.py` (`docker/README.md`) | 15 min |
| Développer | `bash installer.sh` (Linux, macOS) ou `installer.ps1` (Windows) : `.venv`, dépendances figées, `.env`, diagnostic, démo hors ligne | 5 à 10 min |
| Lancer l'interface | `python -m streamlit run interface/app.py` ; V2 : `python -m studio.server` puis `http://127.0.0.1:18741` | |
| Une analyse en ligne de commande | `python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json --llm faux --auto accord` | 10 s |
| Vérifier l'installation | `python -m sf8.diagnostic` ; avec une clé : `--appel gemini-lite` | 1 min |
| Tester | `python -m pytest tests -q` (620 tests, sans réseau) ; `ruff check .` | 2 min |

Configuration : clé du LLM dans l'interface (testée puis enregistrée) ou dans `.env` (modèle : `.env.exemple`) ;
import automatique dans Capella : `CAPELLA_HOME` et `CAPELLA_WORKSPACE` dans `.env` (Windows) ; web app serveur :
`docker/mbse.env` (modèle : `docker/mbse.env.exemple`), lancée par `docker compose -f compose.serveur.yaml up --build -d`.

## 3. Points d'entrée

À lire dans cet ordre : `sf3/etat.py` (**le contrat** `EtatSRD` entre tous les agents) ; `orchestration/graphe.py`
(le graphe) et `noeuds.py` (chaque étape) ; `orchestration/prompts.py` (ce que voient les agents) ; `sf3/controles.py`
(chaque anomalie et son message) ; `sf5/export_capella.py` (écriture du modèle, contournements capellambse).
Schémas : `docs/soutenance_finale/architecture_finale.png` ; contrat HTTP de la V2 : `studio/API_CONTRACT.md`.
Mesures : `benchmark/graphe.py`, résultats dans `docs/benchmark_2026-10-06/` et `docs/benchmark_sans_mistral.md`.

## 4. Dépendances et prérequis

| Type | Détail |
|---|---|
| Logiciel | Python 3.11 à 3.13 ; LangGraph 1.x, LangChain (openai, ollama), capellambse 0.8.1, pydantic 2, Streamlit 1.64, pypdf, python-docx, Pillow ; versions exactes dans `constraints.txt` |
| Capella (facultatif) | Capella 7.0.1 et add-on Requirements 0.14 (paquet dropins compilé), extrait dans un chemin court (`C:\Capella70`) ; inclus dans l'application de bureau |
| Matériel | poste de bureau, sans GPU ; Docker : 1 Go d'image, 1 cœur suffit pour un pilote |
| Comptes | une clé de LLM (Gemini gratuit, Mistral facturé, Groq) ou un LLM interne compatible OpenAI ; aucune pour la démo |
| Données | cas publics fournis (`cas/`) : IFE (Capella samples), AIDA (IRT Saint Exupéry, CC BY-SA 4.0), drone de l'équipe |
| Construction des paquets | PyInstaller ; Mac : Xcode Command Line Tools ; Windows : Inno Setup 7.1.1 et runner Windows (`studio-distribution.yml`) |

## 5. Limites connues

- La SA générée seule reste éloignée d'une SA d'expert (F1 fonctions 0,58 sur AIDA S2) : la relecture est
  indispensable. Les liens exigence-fonction sont bons quand la SA est donnée (F1 0,92).
- Avec gemini-lite, l'acceptation par Capella n'est mesurée que sur 2 analyses AIDA S2 (1 refusée puis corrigée).
- Diagrammes Capella natifs activés dans la V2 seulement, peu lisibles en thème sombre ; schémas aussi livrés en images.
- En S3, les modifications d'éléments importés sont signalées et jamais appliquées.
- Import automatique dans Capella : Windows et Mac ARM ; pas dans Docker (zip à importer à la main).
- Paquets de l'application non signés ni notariés ; installation par un tiers non chronométrée.
- **Codé en dur** : borne de 3 corrections par défaut ; modèle vide de référence `cas/modeles/vide/` ; débit Mistral
  (1 requête par seconde) ; port 18741 de la V2 ; diagrammes natifs activés dans la V2 (`CAPELLA_DIAGRAMMES=1`, 04/12).

## 6. Précautions particulières

- **Données confidentielles** : avec un LLM distant, le texte saisi sort du poste. Données Thales : web app Docker avec
  LLM interne imposé (`MBSE_LLM_URL`, réglages verrouillés) ou Ollama local ; ne pas utiliser la dictée (Mistral).
- **Modèle de l'ingénieur** : l'export écrit une copie. L'import direct (`--en-place`) modifie le projet après
  sauvegarde complète : fermer le projet dans Capella avant l'accord ; jamais sur les modèles de `cas/`.
- **Clés** : jamais dans git (`.env` et `docker/mbse.env` ignorés) ; en Docker, préférer `MBSE_LLM_CLE_FICHIER`.
- **Web app** : renseigner `MBSE_HOTES` et une authentification (HTTP Basic ou SSO en amont) avant d'ouvrir le port.

## 7. Difficultés de maintenance

capellambse 0.8 et ses 4 contournements (`sf5/export_capella.py`) ; le XML Sirius des diagrammes natifs
(`sf5/diagrammes_capella.py`) ; `capellac` (chemins longs Windows, sortie en cp1252, verrou du workspace) ; les
modèles gratuits retirés sans préavis (procédure de remplacement : document 312) ; la variabilité du LLM : toute
retouche de prompt se mesure sur 5 runs avec un témoin, sinon les chiffres ne veulent plus rien dire.

## 8. Évolutions recommandées, par priorité

1. Faire installer l'application par une personne extérieure, chronométrée (critère 4).
2. Remesurer l'acceptation par Capella avec le LLM par défaut sur 5 runs AIDA S2.
3. Fixer avec un expert Thales un seuil de qualité de la SA, puis améliorer l'agent SA en mesurant chaque essai.
4. Signer l'EXE, notariser le DMG ; publier une version avec la génération pas à pas (la `v2.3.0-preview.1` du 05/12 ne l'a pas).
5. Rendre les libellés des diagrammes natifs lisibles dans les deux thèmes, refaire D1 à D8, puis les activer aussi dans la V1.
6. Web app multi-utilisateurs (historique par utilisateur, authentification de l'entreprise).
7. Autoriser en S3 les modifications voulues d'éléments importés.

## 9. Les cinq choses à savoir avant de toucher à quoi que ce soit

1. Le LLM ne produit qu'un JSON validé (`EtatSRD`), **jamais** le modèle Capella ; ne pas casser cette règle.
2. Rien n'est écrit sans accord humain : le graphe est déterministe, aucun agent ne décide de l'export.
3. Capella est le juge final : chaque règle qu'il révèle devient un contrôle SF3 ou une règle d'export, avec son test.
4. Toute retouche de prompt ou de modèle se mesure (`python -m benchmark.graphe`, 5 runs, témoin).
5. `CLAUDE.md` tient l'état réel de chaque module et la preuve de chaque décision : le lire, et le tenir à jour.
