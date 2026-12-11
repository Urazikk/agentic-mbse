# Atelier MBSE V2 — application de bureau Mac et Windows

La V2 ajoute une interface de revue et un lanceur natif au moteur de l’équipe.
Le moteur LangGraph, les contrôles SF3, l’accord humain et l’export sur copie
sont réutilisés. La V1 reste à son emplacement initial et n’est pas modifiée.

## Utilisation installée

Ouvrir `Atelier MBSE.app` dans le dossier `PFE MBSE` du Bureau. Le lanceur
embarque Python et ses dépendances et démarre un serveur sur `127.0.0.1:18741`.
La fenêtre utilise ce serveur local ; aucun terminal ni serveur distant n’est requis.
Le stockage de l’application utilise le dossier standard du compte macOS.

Le mode « Explorer l’exemple » rejoue des réponses enregistrées. Un besoin
personnalisé exige un véritable fournisseur, sélectionné dans Réglages.
Ollama et `qwen2.5:7b` sont présents sur ce Mac ; les essais de génération
restent expérimentaux et ne constituent pas une validation métier.

Les données restent dans `Donnees`, les téléchargements dans `Exports` et
les imports Capella dans `Modeles/Workspace-V2`, sous
`~/Library/Application Support/Atelier MBSE V2` sur Mac ou
`%LOCALAPPDATA%/Atelier MBSE V2` sur Windows. Le menu **Accès rapide** ouvre ces
dossiers. Les analyses et les clés restent séparées de l’application lors des mises
à jour. Les anciens essais dans le dossier PFE du Bureau sont conservés à leur
place ; l’application autonome démarre avec son propre historique.
Le lanceur de développement sans moteur embarqué utilise encore ce dossier PFE.
Le moteur n’importe pas automatiquement dans
Capella : l’action explicite des livrables importe la copie puis ouvre Capella.

Les diagrammes natifs Capella sont **activés** dans les nouveaux exports
(`CAPELLA_DIAGRAMMES=1`, 4 décembre) : la copie reçoit un « [SAB] Architecture SA
(Agentic MBSE) » et un « [SDFB] Fonctions et échanges (Agentic MBSE) », disposés
par l’outil. Réserve connue de la recette D1-D8 (`docs/verification_capella.md`
§6) : avec le thème sombre de Capella, les libellés vert foncé restent peu
lisibles (D5). Si l’outil détecte un défaut dans les diagrammes écrits, il
restaure le `.aird` et la copie reste valable sans diagramme. Les vues en image
(SVG et PNG), leur reprise dans la spécification Word et Markdown et la vue du
modèle dans l’application restent produites. Les exports déjà créés ne sont pas
modifiés.

## Mode démo et web app (Docker)

« Explorer l’exemple » propose trois cas enregistrés, un par scénario d’entrée (S2 drone, S1 et S3
divertissement à bord), déroulés sans clé ni réseau jusqu’aux livrables. La même interface tourne aussi en web
app Docker, avec la même image : sur le poste (`compose.yaml`, paquet `V2/docker/`) ou sur un serveur avec
identifiants et LLM interne imposé (`compose.serveur.yaml`) : voir `docker/README.md`.

## Changer d’IA sans modifier de fichier

Dans **Réglages**, choisir un fournisseur, coller sa clé et garder ou modifier le
modèle proposé. **Tester la connexion** vérifie le formulaire sans l’enregistrer ;
**Enregistrer** choisit ce fournisseur pour les nouvelles analyses. Une clé vide
conserve la clé déjà enregistrée, une nouvelle clé la remplace. **Retirer la clé**
efface uniquement cette clé. Les modèles Gemini ou Mistral partagent la clé de
leur fournisseur.

Gemini Flash-Lite reprend le modèle retenu par l’équipe dans la PR 59. Mistral,
Groq, OpenAI, OpenRouter et Ollama sont proposés, ainsi qu’une API personnalisée
compatible **OpenAI Chat Completions et JSON**. Ce dernier choix ne rend pas
compatibles les protocoles natifs différents, notamment celui d’Anthropic.
Aucune offre gratuite ou capacité de modèle n’est garantie par l’application.

Le test envoie une courte demande sans contenu métier et peut consommer quelques
tokens. Une clé enregistrée n’est pas présentée comme une connexion vérifiée.
Les clés sont conservées localement, jamais retournées à l’interface ni incluses
dans les archives de diffusion. Aucun compte ou crédit n’est fourni avec l’app.

## Consignes des agents

L’écran **Agents** donne accès au contexte de l’agent SA, de l’agent Exigences
et de l’agent documentaire. Les boutons et les commandes `/aide`, `/sa`,
`/exigences`, `/documentaire` offrent les mêmes actions. L’ajout d’une consigne
et sa réinitialisation restent séparés de l’analyse et de son approbation.

Les consignes sont communes à cette V2 et appliquées aux nouvelles analyses
et aux prochaines reprises. Elles ne modifient pas les propositions déjà calculées.
Leur effet n’est pas mesuré automatiquement par le benchmark. Une portée limitée
à une seule session n’est pas encore proposée.

## Distribution en quelques actions

- **Mac** : ouvrir le DMG correspondant à l’architecture, glisser Atelier MBSE
  dans Applications, puis ouvrir l’app. Un raccourci Bureau est créé. Les menus
  proposent Nouvelle analyse, Réglages et Mes exports.
- **Windows 10/11 x64** : ouvrir le programme Setup, lancer l’installation, puis
  ouvrir Atelier MBSE. Installation dans le compte utilisateur, raccourcis Bureau
  et menu Démarrer. Python, le moteur, Capella et Requirements sont inclus ;
  WebView2 est installé automatiquement si nécessaire (connexion Internet).
- **Premier usage** : choisir l’IA et sa clé dans Réglages, ou explorer tout de
  suite l’exemple sans clé. Ollama reste une option à installer séparément.

Les paquets actuels sont des versions de test : Mac est signé localement sans
notarisation Apple, Windows n’a pas de signature éditeur. Les protections du
système peuvent donc ajouter une vérification au premier lancement. Une diffusion
sans ces interruptions demande la signature et la notarisation appropriées.


## Développement et construction

Depuis le dossier Application, avec l’environnement `.venv` installé :

```sh
.venv/bin/python -m studio.server --port 18741
.venv/bin/pytest -q
.venv/bin/ruff check .
.venv/bin/python studio/build_engine.py
.venv/bin/python studio/build_macos.py --engine build/distribution/AtelierEngine
```

`requirements.txt` et `constraints.txt` fixent le moteur ;
`requirements-studio-build.txt` ajoute PyInstaller. Le bundle produit ici est
arm64 et signé localement. Le code de fabrication Windows est dans
`build_windows.py`, exécuté sur un runner Windows par
`.github/workflows/studio-distribution.yml`. Le paquet Windows doit être construit
et testé sur Windows ; le Mac ne fabrique pas un EXE de substitution.

Pour fabriquer le paquet Mac complet (depuis Application) :

```sh
.venv/bin/python -m studio.build_engine
.venv/bin/python -m studio.build_macos --engine build/distribution/AtelierEngine --tools "../Outils/Capella-7.0.1-ARM" --dmg "../Distribution/Atelier-MBSE-Mac-ARM.dmg"
```

Le workflow Windows télécharge les distributions officielles épinglées, vérifie
les empreintes et la signature Microsoft WebView2, fabrique l’EXE, exécute un
parcours de démo jusqu’aux exports puis vérifie l’installation et le raccourci.
Il produit un artifact de test, sans publication de release ni fusion dans main.
Il ne se lance qu’à la demande (onglet Actions, `workflow_dispatch`), jamais sur un push ;
les tests de l’équipe restent assurés par `tests.yml`.

L’interface sans dépendance distante se trouve dans `web/`. Le contrat du
serveur est documenté dans `API_CONTRACT.md`. Les mutations vérifient le
jeton local et les décisions portent la révision réellement affichée.
Le lanceur n’accepte les téléchargements que depuis les routes d’artefacts
de son serveur ; les fichiers sont publiés sans écraser un export existant.

## Recette du 30 novembre 2026

État historique de la 2.1. Depuis le 04/12, les diagrammes natifs sont activés dans la V2 avec réserve D5
(thème sombre), sans revendiquer une recette complète 8/8. Voir le
[kit de transmission du 11/12](../docs/soutenance_finale/313_kit_de_transmission.md).

- Après intégration de l’équipe : 556 tests Python passent sur Mac, un test propre
  à Windows est ignoré sur Mac ; Ruff passe. La fabrication et l’installation
  sont aussi vérifiées dans le workflow de distribution Windows.
- Parcours de démonstration testé dans le navigateur et fenêtre native affichée.
- Bundle final démarré hors dépôt avec un environnement minimal ; exports Word,
  Markdown, JSON, PNG et archive Capella vérifiés.
- Import/migration/validation Capella 7.0.1 ARM + Requirements 0.14 : aucune
  erreur, 38 avertissements pour la démo ; `REQ_Relation_02` non évaluée
  par le validateur en ligne de commande. L’interface indique une validation partielle.
- Le téléchargement natif initial a rencontré un blocage WebKit. Il utilise
  désormais URLSession ; transfert et absence d’écrasement vérifiés par un
  programme de recette Swift sur un document réel.
- Après autorisation macOS, le moteur embarqué démarre dans l’application native
  et le clic de téléchargement enregistre un DOCX valide dans Exports.
  Capella ouvre Workspace-V2 et affiche les projets. La revue visuelle complète
  des diagrammes natifs et de la règle Requirements reste à effectuer ; les
  diagrammes natifs sont donc désactivés par défaut depuis l’intégration de
  l’équipe du 30 novembre (recette D1-D8 incomplète, D5 en réserve).
- Le paquet 2.1 utilise le stockage standard macOS pour éviter un blocage SQLite
  sur le Bureau protégé. Lancement natif et écran des réglages vérifiés après ce
  changement ; aucune migration ni modification des anciens essais.

Les journaux et preuves sont conservés dans `../Validation`, dont
`tests-v2-final.log`, `recette-finale.json` et `preservation-v1.json`.
