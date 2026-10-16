# Retours du mentor (point du 16/10/2026) et feuille de route

Le mentor est très satisfait du résultat. Sa priorité pour la suite : que l'ingénieur système reçoive la
solution **clés en main**, sans passer de temps à l'installer ni à la configurer.

## 1. Clés en main (priorité 1)

| Demande | Existant | À faire |
|---|---|---|
| Installer sans effort | `installer.ps1` / `installer.sh` en une commande ; `docs/installation_tiers.md` | Un lancement par double-clic (raccourci ou exécutable qui installe au premier lancement puis ouvre l'interface), sans terminal ; tester avec une personne hors équipe (critère 4) |
| Créer une clé API facilement | `.env.exemple`, section « Clé API » du README | Guide pas à pas avec captures (compte Mistral, création de la clé, où la coller) ; saisie de la clé directement dans l'interface au premier lancement, enregistrée dans `.env`, avec un test d'appel |
| Comprendre l'outil sans lire de doc | README, check-list de démo | **Vidéo courte en motion design** : installer, créer la clé, lancer une analyse, valider, ouvrir dans Capella |

## 2. Paramétrer les agents depuis le chat (commandes `/`)

Sur le modèle de Claude Code : des commandes tapées dans le chat de l'interface.

| Commande | Comportement attendu |
|---|---|
| `/sa` | Affiche le contexte de l'agent SA : son rôle, ses consignes (prompt système), les réglages (niveaux de décomposition, nombre de fonctions, LLM). Permet de les modifier pour la session ou de façon durable |
| `/exigences` | Même chose pour l'agent Exigences (méthode de liaison, exigences ajoutées depuis le besoin, contraintes) |
| `/documentaire` (proposé) | Même chose pour l'agent documentaire |
| `/aide` (proposé) | Liste des commandes |

Existant : les consignes sont dans `orchestration/prompts.py`, le LLM se choisit dans la barre latérale. À faire : lire
les consignes depuis un fichier modifiable par l'ingénieur (une version par défaut, une version personnalisée),
reconnaître les commandes dans `interface/session.py` avant le choix du scénario, revenir aux consignes par défaut
en une commande. Garde-fou : toute consigne modifiée est mesurée sur le benchmark avant d'être livrée par défaut.

## 3. Historique des conversations

Existant : chaque run est conservé (`sorties/reprise.sqlite`, `sorties/reprise/<id>.json`) et un run en pause se
reprend (`?run=` dans l'adresse). À faire : une liste des analyses passées dans la barre latérale (date, titre du
projet, statut), un clic pour la rouvrir et relire la proposition, la décision et les fichiers produits.

## 4. Diagrammes directement dans Capella (plus long terme)

Existant : la copie Capella contient tous les éléments, mais aucun diagramme (`.aird` non mis à jour par
capellambse). Une création de diagramme est possible mais la mise en page n'est pas ajustée. À faire : générer au
moins le diagramme d'architecture SA (SAB) et les chaînes fonctionnelles avec une disposition lisible, pour que
l'ingénieur ouvre le projet et voie directement le schéma.

## Ordre proposé

1. Clés en main : clé API dans l'interface, lancement par double-clic, guide illustré, test par un tiers.
2. Commandes `/sa` et `/exigences` (lecture du contexte d'abord, modification ensuite).
3. Historique des analyses.
4. Vidéo de présentation (une fois l'installation simplifiée, pour ne pas la refaire).
5. Diagrammes dans Capella.
