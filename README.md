# Agentic MBSE

> **Quatre façons de l'utiliser, même moteur :**
> - **Application clé en main** (Windows, Mac Apple Silicon ; Python, Capella et Requirements inclus) :
>   [téléchargements et installation](V2/README.md). « Explorer l'exemple » fonctionne **sans clé API**
>   (drone S2 dans les paquets 2.1 ; S1, S2 et S3 dans les paquets Windows/Docker de la
>   [release 2.4](https://github.com/Urazikk/agentic-mbse/releases/tag/v2.4.0), qui ajoute la révision d'une analyse exportée ;
>   les versions précédentes restent téléchargeables sur la page des releases ; notes : [`V2/NOTES-2.4.md`](V2/NOTES-2.4.md)).
> - **Docker sur le poste** (Docker Desktop, interface épurée, sans Python) : paquet [`V2/docker/`](V2/docker/LISEZMOI.md)
>   ou `docker compose up --build -d`, puis `http://127.0.0.1:18742`.
> - **Web app sur un serveur** (même image, navigateur seul, identifiants, LLM interne de l'entreprise) :
>   [`docker/README.md`](docker/README.md).
> - **Depuis les sources** (Python 3.11 à 3.13, interface Streamlit) : ci-dessous.
>
> Documentation de la soutenance finale (architecture, recette, indicateurs, transmission) :
> [`docs/soutenance_finale/`](docs/soutenance_finale/).

Chaîne d'agents LLM qui produit l'analyse système ARCADIA (couche SA), les exigences système et la
spécification système, sous le contrôle de l'ingénieur. PFE ECE Paris 2026, sujet proposé par Thales.

Le LLM propose un JSON, le code le contrôle, l'ingénieur valide, et seul l'état approuvé est exporté.
Le LLM ne touche jamais au modèle Capella.

## Démarrage rapide (sans terminal)

Fiche de prise en main sur 2 pages, avec captures : [`docs/fiche_prise_en_main.pdf`](docs/fiche_prise_en_main.pdf)
([version Markdown](docs/fiche_prise_en_main.md)).

1. Télécharger le projet (**Code** > **Download ZIP** sur GitHub) et l'extraire. Il faut Python 3.12
   (https://www.python.org/downloads/ ; Windows : cocher « Add python.exe to PATH »).
2. Double-cliquer sur **`Lancer Agentic MBSE.bat`** (Windows) ou **`Lancer Agentic MBSE.command`** (macOS) :
   le premier lancement installe tout (3 à 10 min, via `installer.ps1` / `installer.sh`), puis l'interface s'ouvre
   dans le navigateur. Garder la fenêtre du lanceur ouverte : la fermer arrête l'application.
3. Coller une clé API dans l'encart **Configurer l'accès au LLM** : Gemini (gratuit, LLM par défaut), Mistral
   (payant à l'usage, son offre gratuite « Experiment » n'existe plus) ou Groq (gratuit). Elle est testée par un petit appel
   puis enregistrée dans `.env` (« Continuer sans clé » garde le faux LLM ; « Configurer la clé API », ou
   « Changer de clé » une fois une clé enregistrée, dans le panneau de gauche).
4. Décrire le système ou coller ses exigences dans le chat, puis valider ou demander une correction.

Guide pas à pas : [`docs/guide_demarrage.md`](docs/guide_demarrage.md). Installation en ligne de commande
ci-dessous.

## Limites connues (version 1.0.0)

Cet état historique concerne la V1. Pour la V2 (Mac ARM, Windows, Docker, diagrammes natifs avec réserve),
voir [le kit de transmission actualisé](docs/soutenance_finale/313_kit_de_transmission.md).

- Couche SA seulement ; la SA générée seule reste éloignée d'une SA d'expert (F1 des fonctions 0,58 depuis les
  exigences, 0,53 depuis le besoin seul avec `gemini-lite` le 29/11 ; 0,50 et 0,32 avec `codestral` le 06/10) : la
  relecture de l'ingénieur est indispensable.
- S1 : SA à deux niveaux de fonctions demandée et contrôlée depuis le 28/11, pas encore revérifiée avec Mistral
  (un seul niveau au dernier essai).
- Import et validation automatiques dans Capella testés sous Windows seulement ; lanceur macOS pas encore essayé
  sur un vrai Mac.
- Diagrammes Capella natifs en essai, désactivés par défaut ; projet lié à une bibliothèque Capella non pris en
  charge.
- La dictée part chez Mistral, même avec un LLM local, et demande une clé Mistral facturée.

Liste complète et chiffres de référence : [`docs/notes_version_1.0.md`](docs/notes_version_1.0.md).

## Installation

Prérequis : Python 3.11, 3.12 ou 3.13 (3.12 recommandé, https://www.python.org/downloads/) et git.
Aucun droit administrateur nécessaire.

### En une commande (recommandé)

**Linux / macOS**
```
git clone https://github.com/Urazikk/agentic-mbse.git
cd agentic-mbse
bash installer.sh
```

**Windows (PowerShell)**
```
git clone https://github.com/Urazikk/agentic-mbse.git
cd agentic-mbse
powershell -ExecutionPolicy Bypass -File installer.ps1
```

Le script vérifie Python, crée `.venv`, installe `requirements.txt` aux versions figées de `constraints.txt`, crée `.env` depuis `.env.exemple`
(sans jamais écraser un `.env` existant), lance le diagnostic puis la démo S2 hors ligne (faux LLM). Il
s'arrête à la première erreur avec un message et peut être relancé sans risque. Il se termine par les
prochaines étapes : renseigner `MISTRAL_API_KEY` dans `.env`, activer `.venv`, lancer
`streamlit run interface/app.py`. Le workflow CI `installation` le vérifie sur Ubuntu, macOS et Windows.

### Pas à pas (alternative)

**Linux / macOS**
```
git clone https://github.com/Urazikk/agentic-mbse.git
cd agentic-mbse
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -c constraints.txt
```

**Windows (PowerShell)**
```
git clone https://github.com/Urazikk/agentic-mbse.git
cd agentic-mbse
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt -c constraints.txt
```
Si PowerShell refuse d'activer l'environnement : `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

**Vérifier l'installation**
```
python -m sf8.diagnostic
python -m pytest tests -q
```
Le diagnostic affiche `[OK]`, `[!!]` (avertissement) ou `[KO]` (à corriger) pour Python, chaque
dépendance et les clés API. Les tests ne demandent ni réseau ni clé.

## Clé API

Le plus simple : la coller dans l'interface (encart « Configurer l'accès au LLM » au premier lancement, puis
« Configurer la clé API » ou « Changer de clé » dans le panneau de gauche), qui la teste et l'écrit dans `.env`.
À la main :

```
cp .env.exemple .env        # Windows : copy .env.exemple .env
```
Renseigner au moins une clé :

- `GEMINI_API_KEY` (aistudio.google.com, offre gratuite sans carte) pour `gemini-lite` (gemini-3.5-flash-lite), le
  LLM par défaut depuis le 29/11 : mesuré au moins au niveau de codestral sur 17 analyses, avec 2 à 6 fois moins de
  tokens, et une analyse AIDA complète acceptée par Capella
  ([`docs/benchmark_sans_mistral.md`](docs/benchmark_sans_mistral.md)).
- `MISTRAL_API_KEY` (console.mistral.ai) pour `codestral`, le LLM mesuré jusqu'en octobre. L'offre gratuite
  « Experiment » n'existe plus (11/2026) : l'API est payante à l'usage et répond `402`
  (`billing_no_api_budget_configured`) tant que la facturation n'est pas activée (« Billing »). Ordre de grandeur
  au tarif affiché en 11/2026 (0,30 $ par million de tokens en entrée, 0,90 $ en sortie) : moins de 0,05 $ par
  analyse AIDA. La dictée vocale passe toujours par Mistral.
- `GROQ_API_KEY` (console.groq.com, `groq-gptoss`) : offre gratuite, pas encore mesurée sur nos cas.

L'interface choisit au lancement le premier LLM dont la clé est définie (Gemini, puis Mistral, puis Groq). Ollama (local, sans
clé) est aussi disponible, voir `benchmark/fournisseurs.py`. Le fichier `.env` n'est jamais commité.

Tester la clé avec un petit appel : `python -m sf8.diagnostic --appel gemini-lite` (ou `codestral`,
`groq-gptoss`). Le diagnostic affiche aussi les
en-têtes de limite renvoyés par le fournisseur (noms et valeurs des seuls en-têtes `ratelimit`, puis les noms des
autres en-têtes reçus ; jamais de clé) : à faire une fois avec une vraie clé pour vérifier les vrais noms.

Utilisation de l'offre : l'encart « Utilisation du LLM » du panneau de gauche montre les tokens consommés ce mois sur
ce poste (tous les runs : interface, `run.py`, benchmark de la chaîne) et, si une limite est connue, une jauge, le restant et sa
source : donnée par le fournisseur à un appel (en-têtes de limite mensuelle ou journalière), sinon
`LIMITE_TOKENS_MOIS` de `.env`, à relever dans la console Mistral (limites de l'offre ; aucune valeur par défaut).
Alerte à 80 % puis à 95 %. Rien n'est affiché avec le LLM « faux ». Les dernières valeurs vues et le compteur du mois
sont gardés dans `sorties/quota.json` (hors git, sans aucun secret).

Derrière un proxy d'entreprise, définir `HTTPS_PROXY` avant de lancer : il est pris en compte.

## Utilisation (scénario S2 : exigences fournies)

```
python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json
```
La chaîne propose capacités, fonctions, échanges, chaînes fonctionnelles, exigences et liens, les
contrôle, corrige si besoin, puis s'arrête pour demander `accord` ou `refus`. Un refus (avec
commentaire) relance les agents. Après accord, `sorties/<run>/` contient `etat_approuve.json` et
`specification.md`.

Pour écrire aussi le résultat dans Capella, ajouter `--modele chemin/vers/modele.aird` : l'état
approuvé est écrit dans une copie du projet (`sorties/<run>/<projet>/`), puis relu pour vérifier chaque
élément et chaque lien exigence-fonction. Le modèle d'origine n'est pas modifié. Import automatique :
ajouter `--en-place` pour écrire directement dans le projet après l'accord de l'ingénieur ; le projet est
d'abord sauvegardé dans `sorties/<run>/sauvegarde_<projet>_<date>/` (enregistrer et fermer le projet dans Capella
avant l'accord), puis, dans Capella : sélectionner le projet puis F5 (File > Refresh), fermer et rouvrir le `.aird`,
recharger sans enregistrer l'ancienne session (elle écraserait l'import), puis Validate Model. Les exigences non fonctionnelles (sûreté, masse,
performance...) deviennent des « Constraints » Capella allouées au système, aux capacités, chaînes ou
fonctions. Les éléments créés
n'apparaissent encore dans aucun diagramme : les ajouter depuis Capella. Les exigences utilisent le
viewpoint Requirements (version 0.14.0, celle de Capella 7.0) : l'add-on Requirements doit être présent
dans le Capella qui ouvre la copie.

Options utiles :
- `--llm faux` : démo sans réseau ni clé
- `--modele cas/modeles/vide/empty.aird` : essai de l'export Capella sur un modèle vide
- `--llm groq-gptoss` : autre fournisseur
- `--auto accord` : sans saisie
- `--max-corrections 3` : borne de la boucle de correction

## Scénario S1 : consigne seule

```
python -m orchestration.run --cas cas/definitions/ife_s1.json
```
Seul le besoin est fourni : l'agent SA en déduit capacités, fonctions, échanges et chaînes, puis
l'agent Exigences rédige les exigences et les relie aux fonctions. La SA sur deux niveaux de fonctions est demandée et
contrôlée depuis le 28/11, pas encore revérifiée avec Mistral.

Chaque run écrit aussi `consommation.json` (appels et tokens par agent) pour suivre les quotas et le coût.

## Scénario S3 : compléter un modèle existant

```
python -m orchestration.run --cas cas/definitions/ife_s3.json
```
Le cas fournit un modèle SA incomplet (`modele_entree`, en JSON ou en `.aird`). L'agent le complète sans
rien supprimer ; les défauts déjà présents dans le modèle d'entrée sont signalés à part. Si le cas a une
référence, `sorties/<run>/evaluation.json` donne rappel, précision et F1. Pour l'export Capella, passer
avec `--modele` le modèle d'où vient l'entrée.

## Lancer depuis GitHub, sans PC

1. Ajouter la clé dans *Settings > Secrets and variables > Actions* : `MISTRAL_API_KEY` (ou
   `GROQ_API_KEY`, `GEMINI_API_KEY`).
2. Onglet *Actions* > *démo LLM* > *Run workflow* : choisir le cas, le LLM et le modèle Capella.
3. La page du run affiche le journal, la spécification et, si possible, la comparaison à la référence.
   Le JSON approuvé et la copie Capella sont dans l'artefact `sorties`.

Dans ce mode, lancer le workflow vaut accord de l'ingénieur (`--auto accord`).

## Interface de validation (conversation)

```
streamlit run interface/app.py
```
S'ouvre dans le navigateur (http://localhost:8501). Écrivez le besoin (scénario S1) ou collez les exigences,
une par ligne (« - Le système doit ... », scénario S2), ou partez d'un cas prêt dans le panneau de gauche.
L'assistant répond avec la proposition : capacités, fonctions, échanges, chaînes, exigences et leurs fonctions
sources, anomalies SF3. Sous la proposition, **Valider et exporter** donne l'accord et propose les exports au
téléchargement ; **Demander une correction** ouvre un commentaire (obligatoire), transmis aux agents comme refus.
Le chat reste possible, au clavier ou au micro : un message fait seulement de mots d'accord (**ok**,
« Ok, c'est bon. », « Oui, je valide. ») vaut accord ; tout autre message est une demande de correction, sans
passer par le bouton (« ok mais ajoute... » reste une correction : dans le doute, rien n'est écrit).
Le message envoyé s'affiche tout de suite dans la conversation, avec la mention « dicté au micro » s'il a été dicté.
**Dictée** : le bouton micro de la barre de saisie remplace le clavier (besoin, exigences, réponse à une
proposition). L'audio est transcrit par Voxtral de Mistral (même clé `MISTRAL_API_KEY`, environ 1 s), une phrase
par ligne : dicter « Le système doit ... . Le système doit ... » donne deux exigences (S2). Le navigateur demande
l'accès au micro la première fois ; il ne l'accorde que sur http://localhost (ou en HTTPS). L'audio part chez
Mistral même si le LLM choisi est local (`ollama-qwen`) : ne rien dicter de confidentiel.
**Document** : le bouton **+** de la barre de saisie accepte un PDF, un Word (.docx) ou un texte (.txt, .md), 20 Mo
au plus ; l'analyse part aussitôt. Le texte est extrait en local (pypdf, python-docx) : les phrases avec
« doit », « devra », « shall », chaque puce d'une liste introduite par « ... doit ... : », les rangées de tableau
finies par un niveau (« Temps de réaction : < 3,5 s : Critique ») et les paragraphes commençant par un
identifiant (« EX-12 ... », gardé) deviennent les exigences (S2), le reste le besoin ; sans exigence, consigne seule (S1). Le texte extrait est visible sous le message.
Un PDF scanné (sans texte), un ancien .doc ou un document de plus de 60 000 caractères est refusé avec un
message clair. Le contenu part au LLM comme un message tapé : cas publics uniquement.
**Commandes `/`** (comme dans Claude Code) : `/aide` les liste ; `/sa`, `/exigences` et `/documentaire` montrent
le contexte de l'agent (rôle, réglages, prompt système et consignes dans un dépliant) ; `/sa ajoute : <consigne>`
ajoute une consigne personnalisée à la fin de son prompt système, `/sa reinitialiser` revient aux consignes par
défaut (de même pour `/exigences` et `/documentaire`). Les consignes sont gardées dans
`sorties/consignes_personnalisees.json` (hors git) et valent pour les analyses lancées depuis l'interface ;
`run.py` et le benchmark gardent les consignes par défaut : une consigne personnalisée n'est pas mesurée. Une
commande n'est jamais une analyse ni une réponse à une proposition en pause.
**Projet Capella (S3, compléter un modèle)** : déposer par le bouton **+** le zip du dossier du projet, ou ses
fichiers `.aird`, `.capella` et `.afm` ensemble (le `.aird` seul ne suffit pas : le modèle est dans le
`.capella`). Le projet est recopié dans `sorties/projets/` ; l'analyse part aussitôt, avec pour besoin le texte
tapé avec le dépôt (sinon « compléter l'analyse système » du projet). Après l'accord, l'export écrit une **copie**
du projet dans `sorties/<run>/` : votre projet n'est jamais modifié (pas d'import direct pour un projet déposé ;
pour cela, donner le chemin du `.aird` dans le panneau de gauche). Zip de 20 Mo au plus, 200 Mo une fois décompressé.
**Historique** : en haut du panneau de gauche, « Nouvelle analyse » et les 20 dernières analyses, par jour, avec
leur titre (titre du projet, sinon début du besoin) et leur statut (en pause, exporté, refusé, échec,
interrompu). Un clic rouvre l'analyse sans rappeler le LLM : conversation, proposition, décision et fichiers
produits ; une proposition en pause reste à valider. « Cette analyse » permet de la renommer ou de la supprimer
(après confirmation ; seuls ses fichiers dans `sorties/` sont effacés, une sauvegarde d'import direct est gardée).
Le LLM « faux » permet d'essayer sans clé. Captures de l'interface actuelle : fiche de prise en main
(`docs/fiche_prise_en_main/`).

## Import automatique dans Capella

Après **Valider et exporter**, le modèle peut arriver directement dans Capella, sans import manuel (demande du
tuteur). Capella n'a pas d'API : le code utilise sa ligne de commande (`capellac.exe`, sans fenêtre) pour
importer la copie dans votre workspace, la migrer si besoin, la **valider avec les règles de Capella**, puis
ouvrir Capella sur ce workspace. Le modèle d'origine n'est jamais modifié. Cet import concerne la copie ;
avec l'import direct (`--en-place`, case « Import direct dans ce projet »), le projet de l'ingénieur, déjà
dans son workspace, est modifié après sauvegarde : le fermer dans Capella avant l'accord, puis suivre la marche
affichée (F5, fermer et rouvrir le `.aird`, Validate Model). Sans cette configuration, tout
fonctionne aussi : la copie est écrite dans `sorties/<run>/`, à importer à la main (File > Import).

Installation, une fois par poste (testé sous Windows) :

1. **Capella 7.0.1**, la version de l'équipe :
   https://download.eclipse.org/capella/core/products/releases/7.0.1/capella-7.0.1.202503211540-win32-win32-x86_64.zip
   Extraire dans un **chemin court**, par exemple `C:\Capella70`. Dans un chemin long (Téléchargements),
   Windows abandonne les fichiers trop profonds sans prévenir : Capella ne démarre pas.
2. **Add-on Requirements Viewpoint** (sans lui, Capella refuse tout modèle qui contient des exigences) :
   télécharger `Requirements-dropins-0.14.0.202407170938.zip` sur
   https://download.eclipse.org/capella/addons/requirements/dropins/releases/0.14.0/ et le dézipper dans
   `C:\Capella70\capella\dropins` (on obtient `dropins\Requirements\eclipse\plugins`).
   Attention : le zip « Code » de GitHub contient les sources, pas l'add-on utilisable.
3. Dans `.env`, les chemins **de votre poste** :
   ```
   CAPELLA_HOME=C:\Capella70\capella
   CAPELLA_WORKSPACE=C:\Users\<vous>\capella-workspace-70
   ```
   `CAPELLA_OUVRIR=0` pour ne pas ouvrir Capella après l'import.
4. Vérifier : `python -m sf8.diagnostic` (Capella complet, version 7.0, add-on présent, workspace libre).

À l'usage : **fermer Capella avant d'exporter** (un Capella ouvert verrouille le workspace ; l'export le signale).
Dans l'interface, choisir « modèle Capella vide » avant d'envoyer la demande. Le projet porte le nom de la
demande et du run (`drone_surveillance_autonome_<run>`). Les diagrammes ne sont pas générés : clic droit sur
**Root System Function** > **New Diagram / Table** > **System Data Flow Blank**, puis glisser les fonctions
depuis l'explorateur. Le journal du run affiche le résultat de la validation Capella (erreurs et avertissements) ;
une erreur arrête l'export avant l'ouverture de Capella (statut `export_incomplet`).

## Comparer les LLM

```
python -m benchmark.graphe --fournisseurs ministral-14b groq-gptoss gemini-lite --runs 2
```
Chaque LLM passe par la chaîne complète jusqu'à la pause humaine, sans rien valider ni écrire. Le tableau
compare taux de succès, appels, tokens, corrections, réparations, anomalies restantes, exigences liées
et F1. Depuis GitHub : onglet *Actions* > *benchmark LLM*. `--fournisseurs faux` vérifie l'outil sans clé.
Sans offre gratuite Mistral, procédure et quotas à prévoir : [`docs/benchmark_sans_mistral.md`](docs/benchmark_sans_mistral.md).

Tout modèle proposé par une plateforme se teste sans modifier le code, avec `plateforme:modele` :
```
python -m sf8.diagnostic --modeles groq          # liste des modèles (mistral, groq, gemini)
python -m benchmark.graphe --fournisseurs groq:qwen/qwen3.8-27b mistral:magistral-small-latest
```

## Modèles locaux (Ollama)

```
ollama pull qwen2.5:7b
python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json --llm ollama-qwen
```
La chaîne parle à Ollama par son API native et fixe la taille de contexte à 16 384 tokens
(`OLLAMA_NUM_CTX` pour la changer ; `OLLAMA_URL` si Ollama n'est pas sur `localhost:11434`). C'est
nécessaire : par défaut Ollama coupe sans prévenir les prompts longs (un appel S3 envoie environ
5 000 tokens et en reçoit près de 3 000). Si un prompt risque malgré tout de dépasser, le journal
affiche `SF7 : alerte : ... risque de troncature`. Prévoir assez de mémoire pour ce contexte.

## Rapport d'usage

Pour renvoyer à l'équipe des mesures sur vos analyses (durées, corrections, anomalies, validation Capella) sans
aucun contenu par défaut (texte des demandes de correction seulement sur option) : barre latérale de l'interface, « Rapport d'usage pour l'équipe », ou

```bash
python -m sf8.rapport_usage            # écrit sorties/rapport_usage_<date>.json (à renvoyer) et .md
python -m sf8.rapport_usage --commentaires   # ajoute le texte des demandes de correction
```

## Valider plus tard

`--differer` (ou la réponse « plus tard » à la question accord / refus) arrête le run à la validation
humaine. L'état est gardé dans `sorties/reprise.sqlite` ; on reprend sans rappeler les agents :
```
python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json --differer
python -m orchestration.run --reprendre <identifiant affiché>
```
Avec le faux LLM, les réponses repartent du début si un refus relance les agents après la reprise.

## Tester sans clé API

Le faux LLM rejoue des réponses enregistrées : c'est le chemin de test de l'équipe en attendant les clés.
Quatre scénarios du cas drone S2 sont prêts dans `orchestration/reponses_faux_llm/scenarios/` (réponse
valide, erreurs de forme réparées automatiquement, exigence orpheline corrigée par la boucle SF3, refus
de l'ingénieur puis correction). Commandes et résultats attendus : voir le `README.md` de ce dossier.
`--decisions "refus:commentaire,accord"` rejoue une suite de décisions humaines sans saisie. Chaque run
se termine par un bilan : tours de correction et nombre de réparations automatiques.

## Essai d'écriture sur le modèle IFE

Le modèle public In-Flight Entertainment System (19 Mo, Capella 7.0) n'est pas dans le dépôt :
```
git clone --depth 1 https://github.com/dbinfrago/Capella-IFE-sample.git ife
```
Résultats du 23 septembre 2026 (capellambse 0.8.1, commit IFE `739641d`) :

| Essai | Commande | Résultat |
|---|---|---|
| Spike | `python -m spikes.spike_capellambse "ife/In-Flight Entertainment System.aird"` | 2 fonctions, 1 échange, 1 capacité écrits dans une copie et relus ; types SA corrects (`SystemFunction`, `Capability`) ; lien exigence non testé (IFE n'a pas de module d'exigences) ; `.aird` inchangé ; original intact |
| Export S2 | `python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json --llm faux --auto accord --modele "ife/In-Flight Entertainment System.aird"` | 24 éléments créés dont 5 exigences et 7 liens (module d'exigences créé), relecture OK |
| Export S3 | idem avec `cas/definitions/ife_s3.json` | 43 éléments créés, 78 repris sans doublon, relecture OK |

Copies du modèle vide ouvertes et validées par Capella 7.0.1 le 29/09 (voir Import automatique dans Capella).

## Organisation

| Dossier | Rôle |
|---|---|
| `orchestration/` | graphe LangGraph (SF6), nœuds, prompts des agents (SF2), choix du LLM (SF7) |
| `sf3/` | état partagé `EtatSRD` et contrôles automatiques |
| `sf5/` | export de l'état approuvé dans une copie du modèle Capella, import automatique dans Capella |
| `sf8/` | diagnostic d'installation |
| `cas/` | cas d'usage, extracteur Capella, comparateur face à une référence |
| `benchmark/` | comparaison des LLM |
| `spikes/` | essais techniques (écriture capellambse) |

Détails : `CLAUDE.md` (contexte projet), `README_sf3_spike.md`, `cas/README.md`.

## Problèmes fréquents

| Symptôme | Solution |
|---|---|
| `variable MISTRAL_API_KEY absente` | créer `.env` depuis `.env.exemple` |
| `ModuleNotFoundError` | relancer le script d'installation, ou activer `.venv` puis `pip install -r requirements.txt -c constraints.txt` |
| Délai dépassé, erreur de connexion | vérifier `HTTPS_PROXY`, ou tester `--llm faux` |
| `402`, `billing_no_api_budget_configured` | Mistral : l'offre gratuite « Experiment » n'existe plus ; activer la facturation à l'usage (console Mistral, « Billing »), ou choisir `gemini-lite` ou `groq-gptoss` avec leur clé, ou `faux` |
| `429 Too Many Requests` | quota atteint (offres gratuites : aussi par jour) : attendre ou changer de fournisseur |
| `export_incomplet`, « utilisé par un autre Capella » | fermer Capella (vérifier aussi qu'aucun `capella.exe` ou `capellac.exe` ne reste dans le gestionnaire des tâches), puis « Réessayer l'import dans Capella » dans l'interface, ou `python -m sf5.import_capella sorties/<run>/<projet> <projet>` ; la sortie de Capella est dans `sorties/<run>/capella_migration.log` et `capella_validation.log` |
| « Some viewpoints are missing », « Requirements Viewpoint » | installer l'add-on compilé (Import automatique dans Capella, étape 2) |
| Capella ne démarre pas, dossier de quelques Mo | zip extrait dans un chemin trop long : réextraire dans `C:\Capella70` |
| `validation Capella : <règle> : ...` dans le journal | erreur de modélisation relevée par Capella : copier le journal à l'équipe (SF3/SF5) |
