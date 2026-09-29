# Vérifier qu'une copie exportée se rouvre dans Capella (étape 3, critère de soutenance 1)

But : prouver que le modèle SA écrit par l'outil s'ouvre sans erreur dans Capella 7.0 et que ses éléments
(fonctions, capacités, échanges, chaînes, exigences et leurs liens) y sont visibles. Compter 20 minutes.

## 1. Produire une copie

Depuis le dossier du projet, environnement installé (`installer.sh` ou `installer.ps1`) :

```
# sans clé API (réponses enregistrées) :
python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json --llm faux --auto accord --modele cas/modeles/vide/empty.aird

# avec le vrai LLM (clé Mistral dans .env) :
python -m orchestration.run --cas cas/definitions/aida_s2.json --auto accord --modele cas/modeles/vide/empty.aird
```

La dernière ligne « Fichier : ... » donne le chemin de la copie, nommée d'après la demande et le run, par exemple
`sorties/1b43538e/drone_surveillance_autonome_1b43538e/drone_surveillance_autonome_1b43538e.aird` (noté
`<copie>.aird` ci-dessous).
Le modèle d'origine `cas/modeles/vide/` n'est jamais modifié.

## 2. Contrôle automatique

```
python -m sf5.verification <copie>.aird --origine cas/modeles/vide/empty.aird
```

Attendu : `[OK] copie Capella cohérente`. Sinon, noter les lignes `[!!]` : inutile d'ouvrir Capella avant de
les avoir corrigées.

## 3. Ouverture dans Capella 7.0

1. Installer Capella 7.0.x depuis https://eclipse.dev/capella/download.html (Java est inclus). Sur Mac, si macOS
   bloque l'application : clic droit sur Capella, Ouvrir.
2. Lancer Capella et choisir un espace de travail vide (par exemple `~/capella-verif`).
3. Menu **File > Import > General > Existing Projects into Workspace**, bouton **Browse**, choisir le dossier
   de la copie (`sorties/<id>/<projet>`). Le projet apparaît sous le nom `<projet>` : cocher, laisser « Copy projects
   into workspace » décoché, **Finish**. Avec `CAPELLA_HOME` et `CAPELLA_WORKSPACE` dans `.env`, cette étape est
   faite par l'export (import automatique, voir README).
   Ne pas importer `cas/modeles/vide` (le modèle vide d'origine, sans aucun élément exporté).
4. Dans le **Project Explorer**, déplier le projet et double-cliquer sur `<copie>.aird`.

Prérequis et cas particuliers :
- **Add-on Requirements** (viewpoints `org.polarsys.capella.vp.requirements` et `org.polarsys.kitalpha.vp.requirements`,
  0.14.x) : sans lui, « Some viewpoints are missing ». Installer le zip du site de mise à jour par Help > Install New
  Software > Add > Archive, ou décompresser ses dossiers `features` et `plugins` dans `Capella.app/Contents/Eclipse/dropins/requirements/`
  (sur Mac, la barre de menus est en haut de l'écran), puis redémarrer Capella.
- **Capella 7.1** : le modèle est au format 7.0, Capella demande une migration (clic droit sur le projet > Migration >
  Migrate Project toward current version). La faire sur la copie et noter « ouvert en 7.1 après migration ».
- « Some extensions are missing … diagramstyler » : copie produite avant le 26/09 (le modèle vide référence un plugin
  Thales absent du Capella public). L'export retire désormais cette vue ; refaire l'export.

## 4. Grille de vérification

| # | Vérification | Où regarder | OK ? |
|---|---|---|---|
| 1 | Aucune fenêtre d'erreur à l'ouverture | à l'écran, et vue **Error Log** (Window > Show View) | |
| 2 | Les fonctions système sont là, avec leur décomposition | Project Explorer : System Analysis > System Functions | |
| 3 | Les fonctions d'acteur sont allouées aux bons acteurs | System Analysis > Structure > chaque acteur | |
| 4 | Les capacités impliquent leurs fonctions | System Analysis > Capabilities, onglet des propriétés | |
| 5 | Les échanges fonctionnels relient les bonnes fonctions | propriétés d'un échange : Source, Target | |
| 6 | Les chaînes fonctionnelles existent | System Analysis > Capabilities > chaque capacité | |
| 7 | Le module d'exigences est présent avec toutes les exigences | System Analysis > module « Exigences système (Agentic MBSE) » | |
| 8 | Chaque exigence est reliée à sa fonction source | sélectionner une exigence, vue **Semantic Browser** | |
| 9 | Rien n'a été créé en Logical ou Physical Architecture | seuls les éléments par défaut du modèle vide y figurent (contrôlé aussi par l'étape 2) | |
| 10 | Validation du modèle sans erreur bloquante | clic droit sur la racine du modèle > **Validation > Validate Model** | |

Limite connue : le fichier `.aird` n'est pas mis à jour par l'export, il n'y a donc **aucun diagramme**. Ce n'est
pas une erreur : les éléments sont dans le modèle et on peut créer un diagramme à la main (clic droit sur
System Analysis > New Representation).

## 5. Tracer le résultat

Faire une capture de l'écran après l'étape 4 et des points 2, 7 et 8, les ranger dans `docs/captures/capella/`,
et noter le résultat de chaque ligne de la grille dans la PR ou le compte rendu d'étape.
