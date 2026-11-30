# Guide de démarrage : Agentic MBSE en 4 étapes, sans terminal

Pour l'ingénieur ou l'architecte système qui veut essayer l'outil. Comptez environ 15 minutes la première fois, dont
3 à 10 minutes d'installation automatique. Aucune commande à taper : l'outil s'installe dans son propre dossier
(environnement Python `.venv`).

Ce qu'il faut : un PC Windows 10/11 ou un Mac (lanceur Mac pas encore essayé sur un vrai Mac), une connexion
Internet, et **Python 3.12** (Windows : https://www.python.org/downloads/windows/ en cochant **« Add python.exe to
PATH »** ; macOS : https://www.python.org/downloads/macos/, installateur officiel). Si Python manque, le lanceur le
dit et ouvre la page de téléchargement.

Version courte à imprimer (2 pages, avec captures) : [`fiche_prise_en_main.pdf`](fiche_prise_en_main.pdf)
([Markdown](fiche_prise_en_main.md)).

## 1. Télécharger le projet

Sur la page GitHub du projet (dépôt privé : acceptez d'abord l'invitation reçue par e-mail), bouton vert
**Code** > **Download ZIP**. Ou utilisez le ZIP envoyé par l'équipe.

Extraire le ZIP dans un dossier à chemin court, par exemple `Documents\agentic-mbse` (Windows : clic droit >
**Extraire tout**). Ne pas lancer l'outil depuis l'intérieur du ZIP.

![Schéma : bouton Code > Download ZIP, extraction du ZIP, dossier avec les deux lanceurs](fiche_prise_en_main/etape1_telecharger.png)

## 2. Double-cliquer sur le lanceur

| Système | Fichier à double-cliquer |
|---|---|
| Windows | `Lancer Agentic MBSE.bat` |
| macOS | `Lancer Agentic MBSE.command` |

Au premier lancement, une fenêtre noire installe l'outil (environnement Python isolé dans le dossier `.venv`,
dépendances, vérification, démonstration hors ligne). Les fois suivantes, l'interface s'ouvre en quelques secondes.
Le navigateur s'ouvre tout seul sur l'interface ; sinon, ouvrir http://localhost:8501.

![Schéma : double-clic sur le lanceur, puis fenêtre du lanceur et ses messages](fiche_prise_en_main/etape2_lanceur.png)

**Garder cette fenêtre ouverte** pendant l'utilisation : la fermer arrête l'application.

Premier lancement bloqué par le système (fichier téléchargé d'Internet) :
- Windows, « Windows a protégé votre ordinateur » : **Informations complémentaires** > **Exécuter quand même**.
- macOS, « impossible de vérifier le développeur » : clic droit sur le fichier > **Ouvrir** > **Ouvrir** ; sur
  macOS 15 et suivants, **Réglages Système** > **Confidentialité et sécurité** > **Ouvrir quand même**.

## 3. Coller une clé API

Les agents ont besoin d'un LLM en ligne. Au premier lancement, l'interface affiche l'encart **Configurer l'accès au
LLM**, qui propose trois fournisseurs :

- **Gemini** (`gemini-lite`, choix recommandé, proposé en premier) : gratuit, sans carte, avec des quotas par
  minute et par jour ; mesuré le 29/11 au moins au niveau de codestral sur nos cas.
- **Mistral** (`codestral`) : **payant à l'usage**. Son offre gratuite « Experiment » n'existe plus (11/2026) ;
  sans facturation activée, l'API répond 402. Quelques centimes par analyse.
- **Groq** (`groq-gptoss`) : gratuit, pas encore mesuré sur nos cas.

1. Choisir le fournisseur (Gemini par défaut), puis cliquer sur **Ouvrir la console** et se connecter.
2. Créer une clé en suivant les étapes affichées (Mistral : activer « Billing », puis **API Keys** >
   **Create new key**).
3. Copier la clé affichée (elle n'est souvent montrée qu'une fois), la coller dans le champ, puis
   **Tester et enregistrer**.

![Capture : encart Configurer l'accès au LLM, Gemini choisi parmi les trois fournisseurs](fiche_prise_en_main/etape3_cle.png)

L'interface fait un petit appel de test : si le fournisseur répond, la clé est enregistrée dans le fichier `.env` du
dossier (jamais affichée, jamais envoyée ailleurs qu'à ce fournisseur) et son LLM est choisi. Si la clé est
refusée, le message dit pourquoi (clé incomplète, facturation Mistral non activée, quota momentané, réseau) et rien
n'est enregistré.

Sans clé, **Continuer sans clé (faux LLM)** permet de découvrir l'outil avec des réponses enregistrées.
Pour saisir la clé plus tard : panneau de gauche, **Configurer la clé API** (**Changer de clé** une fois une clé
enregistrée).

**Vos données.** Avec un LLM en ligne (Gemini par défaut, Mistral ou Groq), ce que vous saisissez ou déposez part
chez son fournisseur : aucune donnée confidentielle. Pour des données internes, choisir le LLM local `ollama-qwen`
(README, « Modèles locaux (Ollama) »). La **dictée** (micro de la zone de saisie) est transcrite chez Mistral, quel
que soit le LLM choisi, même local : elle demande une clé Mistral facturée, en plus de celle du LLM (sans elle, le
micro n'apparaît pas et le panneau de gauche le dit). Ne rien dicter de confidentiel.

## 4. Lancer une première analyse

1. Dans le panneau de gauche, **Modèle Capella** : choisir **modèle Capella vide** (sinon, pas de copie Capella).
2. Coller ce texte dans la zone de saisie en bas, puis appuyer sur Entrée :

    ```
    Drone de surveillance autonome pour l'inspection de lignes électriques.
    - Le système doit déterminer sa position avec une précision inférieure à 2 m.
    - Le système doit suivre une trajectoire planifiée de façon autonome.
    - Le système doit détecter un obstacle à plus de 20 m et l'éviter.
    - Le système doit transmettre la vidéo à la station sol en temps réel.
    - Le système doit revenir à son point de départ si la batterie passe sous 20 %.
    ```

3. L'outil répond « J'ai compris : 5 exigences, scénario S2. » ; les agents proposent en 1 à 3 minutes la SA
   (capacités, fonctions, échanges, chaînes), les exigences reliées à leurs fonctions sources et les anomalies
   détectées. Onglets **Schéma**, **Fonctions**, **Exigences**...

![Capture : proposition à valider, boutons Valider et exporter et Demander une correction](fiche_prise_en_main/etape4_proposition.png)

Ensuite :
- **Valider et exporter** : la SA, la spécification (Markdown et Word) et, si un modèle Capella est choisi dans le
  panneau de gauche, une copie Capella sont produites. **Télécharger la spécification (Word)** et **Télécharger la
  copie Capella (.zip)** ; les autres fichiers sont dans **Autres fichiers**.
- **Demander une correction** : décrire ce qui ne va pas dans **Ce qu'il faut corriger**, puis **Envoyer la
  correction** ; les agents reprennent la proposition. Le chat marche aussi ; une question (« oui ? ») n'est
  jamais prise pour un accord.

![Capture : export réussi et boutons de téléchargement](fiche_prise_en_main/etape4_export.png)

Ouvrir la copie dans Capella 7.0.1 (add-on Requirements Viewpoint 0.14.0) : **File** > **Import** > **General** >
**Existing Projects into Workspace** > **Select archive file**, choisir le zip téléchargé. L'import automatique dans
Capella (Windows) est décrit dans le `README.md`.

Rien n'est écrit dans un modèle sans votre accord. On peut aussi partir d'un cas prêt (panneau de gauche, **Lancer
ce cas**), ou déposer avec le **+** de la zone de saisie un PDF ou un Word qui contient les exigences, ou le zip d'un
projet Capella à compléter (l'outil en complète une copie).

**Import direct dans votre projet** (option) : panneau de gauche, chemin du `.aird` dans **Ou votre projet Capella
(.aird)**, puis case **Import direct dans ce projet**. Enregistrez et fermez d'abord le projet dans Capella. Après
votre accord, le projet est sauvegardé (`sorties/<analyse>/sauvegarde_<projet>_<date>`) puis modifié ; la réponse
affiche « Votre projet modifié », la sauvegarde et la marche à suivre : dans Capella, sélectionner le projet puis F5
(File > Refresh), fermer et rouvrir le `.aird` ; si Capella propose de recharger, accepter, sans enregistrer
l'ancienne session ; puis Validate Model.

## En cas de problème

Voir le tableau « En cas de problème » de la [fiche de prise en main](fiche_prise_en_main.md) (Python introuvable,
installation interrompue, clé refusée, quota, navigateur, import dans Capella). Diagnostic, dans le dossier du
projet : `.venv\Scripts\python -m sf8.diagnostic` (Mac : `.venv/bin/python -m sf8.diagnostic`). Installation
détaillée, import automatique dans Capella et options avancées : `README.md`, section « Problèmes fréquents ».
