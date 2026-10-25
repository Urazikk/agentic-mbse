# Guide de démarrage : Agentic MBSE en 4 étapes, sans terminal

Pour l'ingénieur ou l'architecte système qui veut essayer l'outil. Comptez 15 minutes la première fois, dont 3 à
10 minutes d'installation automatique. Aucun droit administrateur, aucune commande à taper.

Ce qu'il faut : un PC Windows 10/11 ou un Mac, une connexion Internet, et **Python 3.12**
(Windows : https://www.python.org/downloads/windows/ en cochant **« Add python.exe to PATH »** ;
macOS : https://www.python.org/downloads/macos/, installateur officiel). Si Python manque, le lanceur le dit et
ouvre la page de téléchargement.

Version courte à imprimer (2 pages, avec captures) : [`fiche_prise_en_main.pdf`](fiche_prise_en_main.pdf)
([Markdown](fiche_prise_en_main.md)).

## 1. Télécharger le projet

Sur la page GitHub du projet (dépôt privé : acceptez d'abord l'invitation reçue par e-mail), bouton vert
**Code** > **Download ZIP**. Ou utilisez le ZIP envoyé par l'équipe.

[Capture : page GitHub, menu « Code » ouvert, « Download ZIP » entouré]

Extraire le ZIP dans un dossier à chemin court, par exemple `Documents\agentic-mbse` (Windows : clic droit >
**Extraire tout**).

[Capture : dossier extrait, les deux lanceurs « Lancer Agentic MBSE » visibles]

## 2. Double-cliquer sur le lanceur

| Système | Fichier à double-cliquer |
|---|---|
| Windows | `Lancer Agentic MBSE.bat` |
| macOS | `Lancer Agentic MBSE.command` |

Au premier lancement, une fenêtre noire installe l'outil (environnement Python isolé dans le dossier `.venv`,
dépendances, vérification, démonstration hors ligne). Les fois suivantes, l'interface s'ouvre en quelques secondes.
Le navigateur s'ouvre tout seul sur l'interface ; sinon, ouvrir http://localhost:8501.

[Capture : fenêtre du lanceur pendant l'installation, puis « Agentic MBSE démarre »]

**Garder cette fenêtre ouverte** pendant l'utilisation : la fermer arrête l'application.

Premier lancement bloqué par le système (fichier téléchargé d'Internet) :
- Windows, « Windows a protégé votre ordinateur » : **Informations complémentaires** > **Exécuter quand même**.
- macOS, « impossible de vérifier le développeur » : clic droit sur le fichier > **Ouvrir** > **Ouvrir** ; sur
  macOS 15 et suivants, **Réglages Système** > **Confidentialité et sécurité** > **Ouvrir quand même**.

[Capture : avertissement Windows SmartScreen avec « Exécuter quand même » entouré]

## 3. Coller sa clé Mistral

Les agents utilisent le LLM Mistral, gratuit (offre « Experiment »). Au premier lancement, l'interface affiche
l'encart **Configurer l'accès au LLM** :

1. Cliquer sur **Ouvrir la console Mistral** et se connecter (compte gratuit, adresse e-mail ou Google).
2. Choisir l'offre gratuite « Experiment » si elle est demandée, puis **API Keys** > **Create new key**.
3. Copier la clé affichée (Mistral ne la montre qu'une fois), la coller dans le champ, puis
   **Tester et enregistrer**.

[Capture : encart « Configurer l'accès au LLM », champ masqué et bouton « Tester et enregistrer »]

[Capture : console Mistral, page « API Keys », bouton « Create new key » entouré]

L'interface fait un petit appel de test : si Mistral répond, la clé est enregistrée dans le fichier `.env` du
dossier (jamais affichée, jamais envoyée ailleurs qu'à Mistral) et le LLM `codestral` est choisi. Si la clé est
refusée, le message dit pourquoi (clé incomplète, quota momentané, réseau) et rien n'est enregistré.

Sans clé, **Continuer sans clé (faux LLM)** permet de découvrir l'outil avec des réponses enregistrées.
La clé se change plus tard depuis le panneau de gauche : **Changer de clé**.

## 4. Lancer une première analyse

Dans la zone de saisie en bas, coller par exemple :

```
Drone d'inspection de ponts.
- Le système doit voler 30 minutes sans recharge.
- Le système doit transmettre la vidéo à l'opérateur en temps réel.
- Le système doit revenir à son point de départ si la liaison est perdue.
```

et appuyer sur Entrée. Les agents proposent en 1 à 3 minutes la SA (capacités, fonctions, échanges, chaînes),
les exigences reliées à leurs fonctions sources et les anomalies détectées.

[Capture : proposition affichée, onglet « Schéma »]

Ensuite :
- **Valider et exporter** : la SA, la spécification (Markdown et Word) et, si un modèle Capella est choisi dans le
  panneau de gauche, une copie Capella sont produites et téléchargeables.
- **Demander une correction** : décrire ce qui ne va pas ; les agents reprennent la proposition.

Rien n'est écrit dans un modèle sans votre accord. On peut aussi partir d'un cas prêt (panneau de gauche, **Lancer
ce cas**) ou déposer un PDF ou un Word qui contient les exigences (trombone de la zone de saisie).

[Capture : export réussi, boutons de téléchargement]

## En cas de problème

| Message | Que faire |
|---|---|
| Python est introuvable | Installer Python 3.12 (lien ci-dessus, Windows : cocher « Add python.exe to PATH »), puis double-cliquer de nouveau |
| L'installation n'a pas abouti | Vérifier la connexion Internet (derrière un proxy d'entreprise, la variable `HTTPS_PROXY` doit être définie), puis relancer : l'installation reprend là où elle s'est arrêtée |
| Module absent au lancement | Supprimer le dossier `.venv` du projet, puis double-cliquer de nouveau (installation refaite) |
| Clé refusée par Mistral (401) | Recopier la clé en entier, ou en créer une autre dans la console |
| Quota atteint (429) | Offre gratuite : attendre une minute et réessayer |
| Le navigateur ne s'ouvre pas | Ouvrir http://localhost:8501 (ou l'adresse affichée dans la fenêtre du lanceur) |

Installation détaillée, import automatique dans Capella et options avancées : `README.md`.
