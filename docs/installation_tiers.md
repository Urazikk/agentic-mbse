# Installer Agentic MBSE sur votre PC : fiche pour un testeur extérieur

Merci de nous aider. Nous devons prouver qu'une personne **hors de l'équipe** installe et lance le projet seule,
en suivant cette fiche (critère 4 de notre soutenance). Comptez 20 à 30 minutes. Ne nous demandez de l'aide qu'en
cas de blocage : notez alors où et pourquoi, c'est précisément ce que nous voulons savoir.

## Ce qu'il faut

- Un PC Windows 10 ou 11, sans droits administrateur nécessaires, et une connexion Internet.
- **Python 3.12** : https://www.python.org/downloads/windows/ ; à l'installation, cocher
  **« Add python.exe to PATH »**. Python 3.11 ou 3.13 conviennent aussi.
- **L'accès au projet** : le dépôt GitHub est privé. Soit l'équipe vous a invité sur GitHub (acceptez l'invitation
  reçue par e-mail) et il vous faut **git** (https://git-scm.com/download/win), soit l'équipe vous a envoyé le
  projet en ZIP.

## 1. Récupérer le projet

Ouvrir **PowerShell** (menu Démarrer, taper « PowerShell »), puis :

```
cd $HOME\Documents
git clone https://github.com/Urazikk/agentic-mbse.git
cd agentic-mbse
```

Git demande de vous connecter à GitHub la première fois : une fenêtre s'ouvre, suivez-la.

Avec le ZIP envoyé par l'équipe : l'extraire dans `Documents`, puis dans PowerShell
`cd $HOME\Documents\agentic-mbse-main` (adapter au nom du dossier extrait).

## 2. Installer

```
powershell -ExecutionPolicy Bypass -File installer.ps1
```

Le script cherche Python, crée un environnement isolé (`.venv`), installe les dépendances, puis lance un diagnostic
et une démonstration hors ligne. Il peut être relancé sans risque.

**Réussi si** la fin affiche « Installation terminée. », que les lignes du diagnostic commencent par `[OK]`
(les lignes Capella peuvent être des avertissements) et que la démonstration se termine par `Statut : exporte`.

## 3. Essayer l'interface, sans clé ni réseau

```
.venv\Scripts\python -m streamlit run interface/app.py
```

Le navigateur s'ouvre. Dans la barre de gauche, laisser LLM sur **faux** (réponses enregistrées), choisir le cas
prêt `drone_s2_provisoire` et cliquer sur **Lancer ce cas**. Quand la proposition s'affiche, cliquer sur
**Valider et exporter**, puis télécharger `specification.docx` et l'ouvrir.

**Réussi si** la proposition s'affiche (capacités, fonctions, exigences, onglet « Schéma ») et que la spécification
Word s'ouvre. Fermer ensuite l'interface avec Ctrl+C dans PowerShell.

## 4. Facultatif : avec un vrai LLM

Créer **votre propre** clé (ne nous demandez pas la nôtre) : Gemini (gratuit, https://aistudio.google.com/apikey,
`GEMINI_API_KEY=...`) ou Groq (gratuit, https://console.groq.com/keys, `GROQ_API_KEY=...`) ; Mistral
(https://console.mistral.ai, `MISTRAL_API_KEY=...`) n'a plus d'offre gratuite et demande d'activer la facturation à
l'usage. L'écrire dans le fichier `.env` du dossier, puis (avec le nom du LLM de la clé) :

```
.venv\Scripts\python -m sf8.diagnostic --appel gemini-lite
```

**Réussi si** la dernière ligne est `[OK] gemini-lite répond en ... s`. Relancer alors l'interface (étape 3) avec LLM `gemini-lite`.

## 5. Facultatif : avec Capella

Seulement si vous avez Capella 7.0 et l'add-on Requirements Viewpoint : voir la section « Import automatique dans
Capella » du `README.md`.

## Votre retour

Merci de nous renvoyer ce tableau rempli, avec la sortie de
`.venv\Scripts\python -m sf8.diagnostic` (copier-coller) et, en cas de problème, une capture d'écran.

| Question | Réponse |
|---|---|
| Nom, et lien avec le projet (aucun, autre équipe, enseignant...) | |
| Windows (10 ou 11) et version de Python (`python --version`) | |
| Projet récupéré par git (invitation GitHub) ou par ZIP | |
| Étape 2 réussie du premier coup ? Sinon, quel message ? | |
| Étape 3 réussie ? | |
| Étape 4 faite et réussie ? (facultatif) | |
| Durée totale | |
| Aide demandée à l'équipe ? Pour quoi ? | |
| Ce qui était difficile ou peu clair dans cette fiche | |
