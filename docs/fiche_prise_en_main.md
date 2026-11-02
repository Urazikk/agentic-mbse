# Agentic MBSE : fiche de prise en main

**À quoi sert l'outil.** Vous donnez un besoin ou une liste d'exigences ; des agents d'IA proposent l'analyse
système ARCADIA (capacités, fonctions, échanges, chaînes) et relient chaque exigence à sa fonction source. Vous
relisez et validez : vous obtenez une spécification Word et une copie de modèle Capella. Rien n'est écrit sans
votre accord.

**Ce qu'il faut.** Un PC Windows 10 ou 11, ou un Mac récent ; une connexion Internet ; environ 15 minutes la
première fois ; aucun droit administrateur. **Python 3.12** s'il n'est pas déjà installé :
Windows https://www.python.org/downloads/windows/ (cocher **« Add python.exe to PATH »** au début de
l'installation), Mac https://www.python.org/downloads/macos/ (installateur officiel).

## 1. Télécharger le projet

Sur la page GitHub du projet, bouton **Code** > **Download ZIP** (dépôt privé : acceptez d'abord l'invitation reçue
par e-mail), ou utilisez le lien ou le ZIP fourni par l'équipe. Extrayez le ZIP dans un dossier à chemin court.

![Schéma : bouton Code > Download ZIP, extraction du ZIP, dossier avec les deux lanceurs](fiche_prise_en_main/etape1_telecharger.png)

## 2. Double-cliquer sur le lanceur

| Windows | Mac |
|---|---|
| Double-cliquer sur **`Lancer Agentic MBSE.bat`** | Double-cliquer sur **`Lancer Agentic MBSE.command`** |
| Message « Windows a protégé votre ordinateur » : **Informations complémentaires** > **Exécuter quand même** | Message « impossible de vérifier le développeur » : clic droit sur le fichier > **Ouvrir** > **Ouvrir** (macOS 15 et suivants : **Réglages Système** > **Confidentialité et sécurité** > **Ouvrir quand même**) |

Le premier lancement installe l'outil (3 à 10 minutes), puis le navigateur s'ouvre sur l'interface ; les fois
suivantes, quelques secondes suffisent. **Gardez la fenêtre du lanceur ouverte** : la fermer arrête l'application.

![Schéma : double-clic sur le lanceur, puis fenêtre du lanceur et ses messages](fiche_prise_en_main/etape2_lanceur.png)

## 3. Coller sa clé Mistral gratuite

Au premier lancement, l'interface affiche l'encart **Configurer l'accès au LLM**. Cliquez sur **Ouvrir la console
Mistral**, connectez-vous (compte gratuit), choisissez l'offre gratuite « Experiment » si elle est demandée, puis
**API Keys** > **Create new key**. Copiez la clé (Mistral ne la montre qu'une fois), collez-la dans le champ, puis
**Tester et enregistrer**. Un petit appel de test est fait ; si Mistral répond, la clé est enregistrée sur votre
poste (fichier `.env` du dossier) et n'est envoyée qu'à Mistral. Sans clé, **Continuer sans clé (faux LLM)** fait
découvrir l'outil avec des réponses enregistrées. Pour changer de clé plus tard : panneau de gauche,
**Changer de clé**.

![Capture : encart Configurer l'accès au LLM, puis message Clé testée et enregistrée](fiche_prise_en_main/etape3_cle.png)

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

3. L'outil répond « J'ai compris : 5 exigences, scénario S2. » ; les agents travaillent 1 à 3 minutes. Relisez
   la proposition : chiffres clés, anomalies détectées, onglets **Schéma**, **Fonctions**, **Exigences**...
4. **Valider et exporter**, ou **Demander une correction** en décrivant ce qui ne va pas (les agents reprennent).
5. Après l'export : **Télécharger specification.docx** (la spécification Word) et **Télécharger la copie Capella
   (.zip)** (à ouvrir dans Capella 7.0 avec l'add-on Requirements).

![Capture : proposition à valider, boutons Valider et exporter et Demander une correction](fiche_prise_en_main/etape4_proposition.png)
![Capture : export réussi et boutons de téléchargement](fiche_prise_en_main/etape4_export.png)

*Captures prises en mode démonstration (faux LLM) ; avec votre clé, les agents analysent votre propre texte.*

## Pour aller plus loin

- **Compléter votre projet Capella** : déposez le zip du dossier du projet (ou ses fichiers `.aird`, `.capella` et
  `.afm` ensemble) avec le **+** de la zone de saisie. L'outil complète une copie ; votre projet n'est pas modifié.
  Vidéo `capsule_projet_capella.mp4`.
- **Commandes du chat** : `/aide` liste les commandes ; `/sa` montre le rôle et les consignes de l'agent SA ;
  `/sa ajoute : <consigne>` lui ajoute une consigne. Vidéo `capsule_commandes.mp4`.
- **Historique** : panneau de gauche, vos analyses récentes ; un clic en rouvre une, **Nouvelle analyse** en
  commence une autre ; renommer ou supprimer dans **Cette analyse**. Vidéo `capsule_historique.mp4`.
- Vidéos (dossier `docs/videos/`) : `agentic_mbse_presentation.mp4` (présentation et démarrage, 1 min 30) et
  `capsule_cle_api.mp4` (clé API).

## En cas de problème

| Ce que vous voyez | Que faire |
|---|---|
| « Python est introuvable », ou l'installation n'aboutit pas | Installer Python 3.12 (lien ci-dessus ; Windows : cocher « Add python.exe to PATH ») ; vérifier la connexion (proxy d'entreprise : définir `HTTPS_PROXY`) ; double-cliquer de nouveau : l'installation reprend |
| La page ne répond plus, la fenêtre du lanceur s'est fermée | L'application est arrêtée : double-cliquer de nouveau sur le lanceur. Message « module absent » : supprimer le dossier `.venv` du projet, puis relancer |
| « Clé non enregistrée : clé refusée par Mistral (401) » | Recopier la clé en entier, ou en créer une autre dans la console Mistral |
| « quota momentanément atteint (429) » | Attendre une à quelques minutes et réessayer ; vérifier que l'offre gratuite « Experiment » est activée. En attendant : LLM **faux** dans le panneau de gauche |
| Le navigateur ne s'ouvre pas, ou le port 8501 est déjà pris | Ouvrir l'adresse « Local URL » affichée dans la fenêtre du lanceur (http://localhost:8501, ou 8502 si 8501 est occupé) |
| Import automatique dans Capella refusé : « utilisé par un Capella ouvert » | Concerne l'import automatique (option du `README.md`). Fermer Capella, puis **Réessayer l'import dans Capella** (les agents ne sont pas rappelés) |

Guide détaillé : `docs/guide_demarrage.md`. Installation en ligne de commande et options avancées : `README.md`.
