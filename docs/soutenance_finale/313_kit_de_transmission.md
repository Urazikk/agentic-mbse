---
titre: Kit de transmission finalisé
numero: 313
date: 11/12/2026
---

Dépôt `github.com/Urazikk/agentic-mbse`. README technique : `README.md` à la racine (installation, configuration,
lancement), complété par `V2/README.md` (application de bureau), `V2/docker/LISEZMOI.md` (Docker sur le poste), `docker/README.md` (web app serveur) et `CLAUDE.md` (état
détaillé de chaque module, décisions datées). Ce kit décrit l'existant au 11/12/2026, pas ce qui était prévu. La
release publiée `v2.3.0-preview.1` (05/12) ne contient pas la génération pas à pas, présente dans les sources.

## 1. Présentation synthétique

**Problème.** L'analyse système ARCADIA (couche SA) d'un sujet, ses exigences et sa spécification demandent plusieurs
heures d'expert. **Solution.** Une chaîne d'agents LLM orchestrée par un graphe LangGraph déterministe propose la SA
(capacités, fonctions sur deux niveaux, échanges, chaînes, allocation), les exigences reliées à leur fonction source,
les contraintes et la spécification ; le code répare et contrôle ; l'ingénieur valide ; seul l'état approuvé est écrit,
par le code, dans une copie du modèle Capella. **Périmètre livré** : couche SA seule ; entrées S1 (consigne), S2
(exigences), S3 (modèle SA) ; Capella 7.0 ; plusieurs accès au même moteur (interface Streamlit, application de bureau,
Docker sur le poste, web app Docker sur un serveur).

## 2. Prise en main

**Accès.** Le dépôt GitHub est privé : obtenir une invitation de l'équipe ou utiliser une archive remise avec le kit. Conserver cette archive ; le lien temporaire envoyé au tuteur expire le 22/12. La release 2.3 contient l'EXE Windows et les deux paquets Docker ; le DMG Mac publié en 2.1 est plus ancien (démo drone). Tester la version locale Mac avant de la choisir comme secours.

Les guides liés peuvent conserver des mentions historiques (branche V2 séparée, diagrammes désactivés). Pour ce bilan, suivre la version datée du présent kit et vérifier `CLAUDE.md` au commit utilisé.

Les durées sont des estimations, non chronométrées.

**Avec les paquets préconstruits** (release 2.3, sans Python ni code source) :

| Pour | Faire | Durée estimée |
|---|---|---|
| Voir fonctionner, sans clé (Windows, Docker Desktop démarré) | Extraire le ZIP Docker, lancer `Demarrer-Atelier-MBSE-Docker.cmd` (`http://127.0.0.1:18742`), « Explorer l'exemple » | 5 à 10 min |
| Déployer la web app (serveur Linux) | Extraire le ZIP serveur, `./demarrer-serveur.sh`, renseigner `mbse.env`, relancer ; ouvrir la page ; diagnostic Python facultatif `smoke_serveur.py` (identifiants requis, voir guide serveur) | 15 min |

**Depuis les sources** : installer par `bash installer.sh` (Linux, macOS) ou
`powershell -ExecutionPolicy Bypass -File installer.ps1` (Windows), puis activer l'environnement
(`source .venv/bin/activate` ou `.venv\Scripts\Activate.ps1`) avant les commandes Python.

| Pour | Commande |
|---|---|
| Vérifier l'installation | `python -m sf8.diagnostic` (avec une clé : ajouter `--appel gemini-lite`) |
| Lancer l'interface | `python -m streamlit run interface/app.py` ; V2 : `python -m studio.server` puis `http://127.0.0.1:18741` |
| Analyse en ligne de commande, avec relecture et accord | `python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json --llm faux` |
| Tester | `python -m pytest tests -q` (635 tests, sans réseau) ; `ruff check .` |
| Web app construite depuis les sources | copier `docker/mbse.env.exemple` en `docker/mbse.env`, le renseigner, `docker compose -f compose.serveur.yaml up -d --build` |

`--auto accord` supprime la relecture : le réserver à une démonstration annoncée comme telle (ou à la CI).
Configuration : clé du LLM dans l'interface ou dans `.env` (modèle : `.env.exemple`) ; import automatique dans
Capella : `CAPELLA_HOME` et `CAPELLA_WORKSPACE` dans `.env`. Web app : publier derrière un proxy HTTPS ; les
analyses passent l'une après l'autre et l'historique est commun à tous les utilisateurs.

### Essai d'installation par un tiers (V2 Docker, sans Python) : à faire

1. Remettre au testeur, extérieur à l'équipe, le ZIP Docker Windows et `LISEZMOI.md` ; Docker Desktop doit être installé
   (le noter s'il faut l'installer). Démarrer le chronomètre à la réception de l'archive.
2. Noter la version de Windows et celle de Docker Desktop.
3. Extraire, lancer `Demarrer-Atelier-MBSE-Docker.cmd`, sans aide. Noter toute aide demandée, alerte SmartScreen ou
   autorisation du service informatique.
4. « Explorer l'exemple », relire, approuver, télécharger la spécification Word et l'ouvrir : arrêter le chronomètre.
5. Menu **Plus > Rapport d'usage** > « Préparer l'aperçu » > « Télécharger ce rapport » ; renvoyer ce fichier avec la
   durée et les notes.

**Résultat : NON MESURÉ.** Ce parcours évalue la V2 (ENF-11). ENF-08 historique impose les scripts `installer.*` : recette distincte, sauf adaptation du protocole approuvée par le tuteur. Aucun poste Thales validé.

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
| Capella | facultatif pour produire le ZIP du modèle, requis pour prouver « 0 erreur » dans Capella : 7.0.1 et add-on Requirements 0.14 (paquet dropins compilé), dans un chemin court (`C:\Capella70`) ; inclus dans l'application de bureau, absent de Docker |
| Matériel | poste de bureau, sans GPU ; Docker : 1 Go d'image, 1 cœur suffit pour un pilote |
| Comptes | une clé de LLM (Gemini gratuit, Mistral facturé, Groq) ou un LLM interne compatible OpenAI ; aucune pour la démo |
| Données | cas publics fournis (`cas/`) : IFE (Capella samples), AIDA (IRT Saint Exupéry, CC BY-SA 4.0), drone de l'équipe |
| Construction des paquets | PyInstaller ; Mac : Xcode Command Line Tools ; Windows : Inno Setup 7.1.1 et runner Windows (`studio-distribution.yml`) |

## 5. Limites connues

- La SA générée seule reste éloignée d'une SA d'expert (F1 fonctions 0,58 sur AIDA S2) : la relecture est
  indispensable. Les liens exigence-fonction sont meilleurs quand la SA est donnée (F1 0,92, 5 runs).
- Avec gemini-lite, l'acceptation par Capella n'est mesurée que sur 2 analyses AIDA S2 (1 refusée puis corrigée).
- Diagrammes Capella natifs activés dans la V2 seulement, peu lisibles en thème sombre ; schémas aussi livrés en images.
- Les anomalies de traçabilité (exigence orpheline, boucle) peuvent rester à la pause : ne pas approuver sans relecture. Capella peut refuser la copie ensuite.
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
- **Web app** : renseigner `MBSE_HOTES` et une authentification (HTTP Basic ou SSO en amont) avant d'ouvrir le port ;
  sans HTTPS devant le serveur, le mot de passe HTTP Basic circule en clair.

## 7. Difficultés de maintenance

capellambse 0.8 et ses 4 contournements (`sf5/export_capella.py`) ; le XML Sirius des diagrammes natifs
(`sf5/diagrammes_capella.py`) ; `capellac` (chemins longs Windows, sortie en cp1252, verrou du workspace) ; les
modèles gratuits qui peuvent devenir indisponibles (procédure de remplacement : document 312) ; la variabilité du LLM : toute
retouche de prompt se mesure sur 5 runs avec un témoin, sinon les chiffres ne veulent plus rien dire.

## 8. Évolutions recommandées, par priorité

**Preuves à récupérer d'abord** (hors Git) : les CSV du benchmark du 29/11 (`benchmark/resultats/`, poste d'Oscar) et
les journaux Capella des analyses citées (`sorties/<run>/capella_*.log`) ; les copier dans un dossier daté de `docs/`.

1. Faire réaliser la recette ENF-08 par un tiers avec `installer.*` (`docs/installation_tiers.md`, critère 4) ; tester séparément la V2 (section 2, ENF-11).
2. Remesurer l'acceptation par Capella avec le LLM par défaut sur 5 runs AIDA S2.
3. Fixer avec un expert Thales un seuil de qualité de la SA, puis améliorer l'agent SA en mesurant chaque essai.
4. Signer l'EXE, notariser le DMG ; publier une version avec la génération pas à pas (la `v2.3.0-preview.1` du 05/12 ne l'a pas).
5. Rendre les libellés des diagrammes natifs lisibles dans les deux thèmes, refaire D1 à D8, puis les activer aussi dans la V1.
6. Web app multi-utilisateurs (historique par utilisateur, authentification de l'entreprise).
7. Autoriser en S3 les modifications voulues d'éléments importés.

## 9. Les cinq choses à savoir avant de toucher à quoi que ce soit

1. Le LLM ne produit qu'un JSON validé (`EtatSRD`), **jamais** le modèle Capella ; ne pas casser cette règle.
2. Pas d'export sans accord : le graphe est déterministe, aucun agent ne décide de l'export (l'accord scripté de la
   ligne de commande n'écrit que sur une copie).
3. Capella est le juge final : chaque règle qu'il révèle devient un contrôle SF3 ou une règle d'export, avec son test.
4. Toute retouche de prompt ou de modèle se mesure (`python -m benchmark.graphe`, 5 runs, témoin).
5. `CLAUDE.md` tient l'état réel de chaque module et la preuve de chaque décision : le lire, et le tenir à jour.
