# Atelier MBSE V2 — installer et tester

## Nouvelle interface et paquet Docker pour le professeur

**[Télécharger la version 2.4 (paquets Docker et installeur Windows)](https://github.com/Urazikk/agentic-mbse/releases/tag/v2.4.0)** · [notes de la version](NOTES-2.4.md)

Les versions précédentes (2.3, 2.1) restent téléchargeables sur la page des releases. Le DMG Mac publié est le 2.1 :
il **ne contient pas** les corrections et fonctions de la 2.4.

| Pour | Fichier | Guide |
|---|---|---|
| PC Windows avec Docker Desktop (professeur) | `Atelier-MBSE-V2-Docker-Windows-x64.zip` | [docker/LISEZMOI.md](docker/LISEZMOI.md) |
| Serveur Linux de l'entreprise (web app, Thales) | `Atelier-MBSE-Serveur-Docker-linux-amd64.zip` | [../docker/README.md](../docker/README.md) |
| PC Windows sans Docker (application de bureau) | `Atelier-MBSE-Windows-x64-Setup.exe` | ci-dessous |

Mode d'emploi pour tous : [guide papier (PDF, 10 pages)](../docs/guide_utilisation/guide_utilisation.pdf) et
[vidéo de 1 min 43](../docs/videos/atelier_mbse_guide.mp4).

Pour un PC Windows x64 disposant déjà de Docker Desktop en mode conteneurs Linux :
extraire le ZIP puis double-cliquer sur **Demarrer-Atelier-MBSE-Docker.cmd**.
Le lanceur charge l'image fournie et ouvre l'application dans le navigateur.
Pas de Git, de Python ou de compilation à prévoir. Choisir **Nouvelle analyse** puis **Explorer**
pour un premier essai sans clé API : trois analyses enregistrées, une par scénario
d'entrée (S2 exigences de drone, S1 consigne seule et S3 modèle à compléter).

La version serveur utilise la même image : une seule installation sur un serveur,
les ingénieurs l'ouvrent dans leur navigateur avec des identifiants, et l'IA est
le LLM interne de l'entreprise, fixé par l'administrateur.

La nouvelle interface suit **Décrire → Relire → Exporter**, avec des aides sur les
termes métier et les réglages avancés regroupés. Le rapport d'usage se trouve dans
**Plus**. Les données Docker sont conservées dans un volume V2 séparé.

Le conteneur produit le ZIP Capella, Word et les autres livrables ; Capella reste
à ouvrir sur le PC pour la vérification graphique du modèle.
[Guide Docker et dépannage](docker/LISEZMOI.md).

## Installateurs natifs précédents

Les paquets 2.1 ci-dessous restent disponibles comme version de secours. Ils
précèdent la refonte du 4 décembre ; pour tester la nouvelle interface, utiliser
les paquets Windows/Docker 2.4 ci-dessus ou construire les sources actuelles.

**[Télécharger la version de test 2.1](https://github.com/Urazikk/agentic-mbse/releases/tag/v2.1.0-preview.2)**

Cette page est le point d'entrée de l'application V2. Le code de la branche
`feat/studio-v2-plug-and-play` a été intégré par l'équipe à `main` ; l'interface est dans
[`studio`](../studio). Les accès V1 et V2 restent distincts, sur le même moteur.
Il n'est pas nécessaire de cloner le dépôt, de télécharger le code source ou
d'installer Python pour essayer les paquets ci-dessous.

## Choisir son téléchargement

| Ordinateur | Fichier à télécharger | État |
|---|---|---|
| Windows 10/11, processeur x64 Intel ou AMD | [Atelier-MBSE-Windows-x64-Setup.exe](https://github.com/Urazikk/agentic-mbse/releases/download/v2.1.0-preview.2/Atelier-MBSE-Windows-x64-Setup.exe) — environ 731 Mo | Installation et moteur installé vérifiés automatiquement sur Windows ; essai utilisateur attendu |
| Mac à puce Apple M1, M2, M3 ou ultérieure | [Atelier-MBSE-Mac-ARM.dmg](https://github.com/Urazikk/agentic-mbse/releases/download/v2.1.0-preview.2/Atelier-MBSE-Mac-ARM.dmg) — environ 828 Mo | Application native et moteur essayés sur le Mac de développement |
| Ancien Mac Intel ou Windows ARM | Pas de paquet validé dans cette livraison | Ne pas utiliser le paquet d'une autre architecture comme preuve de compatibilité |

Se connecter à GitHub avec un compte autorisé sur ce dépôt si les liens affichent
une page introuvable. Choisir l'EXE ou le DMG dans **Assets** ; les fichiers
**Source code** ne sont pas les installateurs.

## Installer puis ouvrir

**Windows**

1. Télécharger puis ouvrir le fichier `Setup.exe`.
2. Suivre l'installation dans son compte utilisateur.
3. Ouvrir **Atelier MBSE** depuis le raccourci Bureau ou le menu Démarrer.

**Mac Apple Silicon**

1. Télécharger puis ouvrir le fichier `.dmg`.
2. Glisser **Atelier MBSE** dans **Applications**.
3. Ouvrir **Atelier MBSE** depuis Applications ; un raccourci Bureau est créé.

Python, le moteur, Capella 7.0.1 et Requirements sont inclus. Le premier démarrage
prépare les outils et peut prendre plus de temps que les suivants. Windows peut
avoir besoin d'Internet pour installer le composant Microsoft WebView2.
Ollama est facultatif et n'est pas inclus.

Ce sont des **paquets de test** : Windows n'a pas de signature éditeur et le Mac
n'est pas notarié par Apple. Le système ou la politique d'un PC d'entreprise peut
donc afficher une alerte ou bloquer l'ouverture. Signaler le message exact ;
l'installation en trois actions n'est pas encore validée sur tous les postes.

## Premier essai, sans clé API

1. Choisir **Explorer l'exemple** : il rejoue une analyse enregistrée sans appel LLM
   (drone S2 ; S1 et S3 à partir de la version 2.3).
2. Relire les exigences, les fonctions et leurs liens.
3. Donner l'accord explicite avec **Approuver et créer la copie**.
4. Télécharger les cinq livrables : Word, Markdown, image, état JSON et archive Capella.
5. Fermer puis rouvrir l'application et retrouver l'analyse dans l'historique.

Pour un nouveau besoin, ouvrir **Réglages**, choisir le fournisseur et le modèle,
saisir sa propre clé, puis **Tester la connexion** et **Enregistrer**. Aucun compte,
crédit ni clé API n'est partagé avec l'application. Ne pas envoyer les clés dans
une issue ou un compte rendu. Les consignes de l'écran **Agents** s'appliquent à
toute cette V2 ; l'option limitée à une session n'est pas encore disponible.

## Capella et limites des paquets 2.1

**Depuis la V2 2.3**, les diagrammes natifs sont activés avec une réserve de lisibilité en thème sombre ;
la recette complète doit être renouvelée. L’état ci-dessous décrit les paquets 2.1 de secours.
Le [kit du 11/12](../docs/soutenance_finale/313_kit_de_transmission.md) distingue les versions publiées.

L'action **Vérifier et ouvrir dans Capella**, dans les livrables, travaille dans
un espace V2 distinct. Fermer Capella avant de relancer une vérification.
Les modèles d'origine ne sont pas modifiés.

Les nouveaux exports contiennent le modèle SA, mais les diagrammes natifs
SAB/SDFB sont désactivés en attendant leur recette visuelle. Les images dans
l'application et les documents sont conservées. La recette locale de validation
Capella reste partielle : zéro erreur parmi les règles exécutées, 38 avertissements
sur le cas de démonstration, et `REQ_Relation_02` non évaluée.
L'affichage des quotas reste à compléter. L'écran **Rapport d'usage** permet de
prévisualiser puis télécharger les mesures ; les commentaires sont exclus par défaut.
Ce rapport est inclus à partir de la préversion 2 ; les anciens installateurs
de la préversion 1 ne le proposent pas. Une démonstration enregistrée ne prouve pas la qualité
d'une analyse produite par un fournisseur réel.

Les données et réglages restent dans le compte utilisateur :
`%LOCALAPPDATA%\Atelier MBSE V2` sur Windows et
`~/Library/Application Support/Atelier MBSE V2` sur Mac.
Les raccourcis **Dossier de l'atelier** et **Mes exports** permettent de les retrouver.

## Retour de test utile

Indiquer le système et son architecture, le temps d'installation et de premier
lancement, les étapes ci-dessus réussies, et le texte exact d'une erreur avec
une capture si nécessaire. Tester aussi l'ouverture de la copie dans Capella.
Ne pas joindre de clé API ni de modèle confidentiel.

Le paquet Windows provient du [workflow vérifié](https://github.com/Urazikk/agentic-mbse/actions/runs/46449003358) :
594 tests réussis, un ignoré, installation réelle, raccourci contrôlé et cinq
exports générés depuis le moteur installé. Les tests Mac comptent également
594 réussites et un test Windows ignoré. La recette graphique sur un autre PC
et l'installation autonome par un tiers restent précisément l'objet de cet essai.

Pour la recette sur un PC extérieur et le passage à une version stable :
[fiche à compléter](RECETTE-PC.md).
