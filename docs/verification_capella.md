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
| 3 | Les fonctions d'acteur sont allouées aux bons acteurs | sélectionner un acteur (System Analysis > Structure), vue **Semantic Browser** > Allocated Functions | |
| 4 | Les capacités impliquent leurs fonctions | System Analysis > Capabilities, onglet des propriétés | |
| 5 | Les échanges fonctionnels relient les bonnes fonctions | sélectionner une fonction, vue **Semantic Browser** > Outgoing Functional Exchanges (l'explorateur n'affiche pas les échanges) | |
| 6 | Les chaînes fonctionnelles existent | propriétés d'une capacité : Involved Functional Chains ; chaînes aussi sous Root System Function | |
| 7 | Le module d'exigences est présent avec toutes les exigences | System Analysis > module « Exigences système (Agentic MBSE) » | |
| 8 | Chaque exigence est reliée à sa fonction source | double-clic sur une exigence, onglet **Requirements Allocation** : lien sortant « Fonction source » (le Semantic Browser ne montre pas ces liens) | |
| 9 | Rien n'a été créé en Logical ou Physical Architecture | seuls les éléments par défaut du modèle vide y figurent (contrôlé aussi par l'étape 2) | |
| 10 | Validation du modèle sans erreur bloquante | clic droit sur la racine du modèle > **Validation > Validate Model** | |

Par défaut, l'export n'écrit **aucun diagramme** dans le `.aird`. Ce n'est pas une erreur : les éléments sont dans
le modèle et on peut créer un diagramme à la main (clic droit sur System Analysis > New Representation). Les vues
de l'architecture et des chaînes sont dans `sorties/<run>/diagrammes/` (SVG, PNG) et dans `specification.docx`.
Avec `CAPELLA_DIAGRAMMES=1` (essai), la copie reçoit en plus un [SAB] et un [SDFB] disposés : section 6.

Workspace : un chemin court (`C:\Users\<nom>\capella-workspace-70`). Avec un chemin très long, la validation par
`capellac` échoue (`NullPointerException` sur la session, « rapport introuvable »).

## 5. Tracer le résultat

Faire une capture de l'écran après l'étape 4 et des points 2, 7 et 8, les ranger dans `docs/captures/capella/`,
et noter le résultat de chaque ligne de la grille dans la PR ou le compte rendu d'étape.

## 6. Diagrammes écrits par l'export (essai `CAPELLA_DIAGRAMMES=1`, recette du 21/11 : 6 points OK ; D4 vérifié le 29/11, D5 KO en thème sombre le 30/11)

Contexte et choix techniques : `docs/diagrammes_capella.md`. Tant que ces 8 points ne sont pas OK, l'essai reste
désactivé par défaut (critère 1 : le modèle doit se rouvrir sans erreur). Compter 15 minutes, sous Windows.

1. Dans `.env` : `CAPELLA_DIAGRAMMES=1` (et, pour l'import automatique, `CAPELLA_HOME`, `CAPELLA_WORKSPACE`).
2. Produire une copie (section 1, commande sans clé API). Le journal doit contenir
   « SF5 : diagrammes écrits dans la copie (essai) : [SAB] Architecture SA (Agentic MBSE), [SDFB] Fonctions et
   échanges (Agentic MBSE) ». « diagrammes non écrits » : noter la raison, la copie est alors sans diagramme.
3. `python -m sf5.verification <copie>.aird --origine cas/modeles/vide/empty.aird` : `[OK] ... diagrammes`.
4. Avec l'import automatique : validation `capellac` sans nouvelle erreur (le journal le dit) ; garder
   `sorties/<run>/capella_*.log`. Une exception Sirius ou GMF dans ces journaux est un échec de l'essai.

| # | Vérification dans Capella | Attendu | OK ? |
|---|---|---|---|
| D1 | Ouvrir `<copie>.aird` | aucune fenêtre d'erreur, **Error Log** sans exception Sirius / GMF / « unresolved proxy » | OK (21/11) |
| D2 | Project Explorer : le [SAB] sous System Analysis > Structure, le [SDFB] sous Root System Function | les deux diagrammes listés avec leur nom | OK (21/11) |
| D3 | Double-clic sur « [SAB] Architecture SA (Agentic MBSE) » | s'ouvre sans erreur ; Système au centre, acteurs à gauche (ceux qui alimentent le Système) et à droite, fonctions feuilles dans leur cadre, sans chevauchement | OK (21/11) |
| D4 | Échanges du [SAB] | chaque échange relie un port de sortie à un port d'entrée, tracés en équerre qui contournent les fonctions ; noms d'échanges à côté de leur trait, sans se chevaucher ni couvrir une fonction ; aucun échange en double après **F5** (Refresh) | réserve du 21/11, corrigée le 28/11 : à revérifier |
| D5 | Double-clic sur « [SDFB] Fonctions et échanges (Agentic MBSE) » | mêmes fonctions aux mêmes places, sans cadres, échanges reliés ; libellés lisibles (vert foncé) | réserve du 21/11, corrigée le 28/11 : à revérifier |
| D6 | Déplacer une fonction, enregistrer (Ctrl+S), fermer et rouvrir le diagramme | la modification est gardée, aucune erreur | OK (21/11) |
| D7 | Sélectionner un élément du diagramme, **Show in Project Explorer** | c'est le bon élément du modèle | OK (21/11) |
| D8 | Validation du modèle (Validate Model) | pas d'erreur de plus qu'avec la même copie produite sans `CAPELLA_DIAGRAMMES` | OK (21/11) |

À noter si D3 à D5 montrent des écarts de quelques pixels (fonctions décalées vers le bas dans leur cadre) : c'est
l'en-tête du cadre, estimé à 20 pixels (`DECALAGE_COMPARTIMENT` de `sf5/diagrammes_capella.py`), à ajuster.

Résultat du 21/11 (recette Windows, Capella 7.0.1) : D1, D2, D3, D6, D7 et D8 OK. Deux réserves, corrigées le 28/11 :
- D4 : noms d'échanges qui se chevauchent. L'export n'écrivait aucune position de nom : Capella posait chaque nom
  sur le trait, au milieu du trajet (estimation sur la géométrie calculée : drone S2 1 paire de noms superposés et 1
  nom sur une fonction, IFE 19 paires et 8 noms sur une fonction). Désormais chaque nom est posé à côté de son trait,
  à une place libre, et sa position est écrite dans le nœud GMF 6001 de l'échange (écart au milieu du trajet dans le
  repère du segment, relu par capellambse à 2 pixels près ; 0 paire et 0 nom sur une fonction pour le drone et IFE).
- D5 : contraste insuffisant. Les libellés (noms d'échanges et de fonctions) passent du vert de Capella 9,92,46
  (3,7:1 sur le bas du dégradé du Système) au vert foncé 0,60,30 (5,8:1 au pire, 10,9:1 sur une fonction), déclaré
  dans les `customFeatures` du style pour qu'un rafraîchissement Sirius ne remette pas la couleur du mapping. Traits
  et bords gardent le vert de Capella.

Recette des 29 et 30/11 (Windows, Capella 7.0.1, thème sombre) : D4 OK sur le drone, sans chevauchement, y compris
après F5 ; déplacement d'une fonction (D6) et copie IFE non revérifiés. D5 toujours KO : noms d'échanges presque
illisibles sur le fond sombre, même après F5 (le vert foncé 0,60,30 a été choisi pour un fond clair). Les
diagrammes restent désactivés par défaut. Une copie AIDA S2 avec `gemini-lite` est validée par Capella (0 erreur,
61 avertissements).

À revérifier dans Capella (D4, D5), avec la copie du drone et, si possible, une copie IFE (`cas/references/ife_sa.json`
exporté vers le modèle vide) : noms à côté de leur trait et non superposés à l'ouverture, puis après **F5** (Refresh)
et après déplacement d'une fonction (D6) ; libellés en vert foncé, gardés après **F5**. La position des noms suppose
que Capella place le nom comme capellambse le relit (point à mi-longueur du trajet, écart tourné avec le segment) :
un nom décalé ou retourné de l'autre côté du trait est à noter avec une capture. La taille des noms est estimée
(Segoe UI 8 pt, icône comprise) : un nom à peine plus long que prévu peut toucher son voisin.

Si tout est OK : passer la valeur par défaut de `actif()` à activé, mettre à jour CLAUDE.md et ranger les captures
dans `docs/captures/capella/` (`diagramme_sab.png`, `diagramme_sdfb.png`). Sinon : copier l'Error Log et le `.aird`
de la copie dans le compte rendu, l'essai reste désactivé.

## Résultat du 07/10/2026 (Drone S2, Windows 11, Capella 7.0.1, Requirements VP 0.14.0)

Copie produite par `python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json --llm faux --auto accord
--modele cas/modeles/vide/empty.aird` (chaînes avec leurs échanges, capacités impliquant le Système et les acteurs),
importée et validée automatiquement par `capellac`, puis ouverte dans Capella. Captures dans `docs/captures/capella/`.

| # | Résultat | Preuve |
|---|---|---|
| 1 | OK : aucune erreur liée au modèle (seulement l'information de migration 7.0.0 vers 7.0.1) | `point1_error_log.png` |
| 2 | OK : 9 fonctions et 2 chaînes sous Root System Function (scénario à un seul niveau) | `point2_fonctions_systeme.png` |
| 3 | OK par relecture automatique (`relire()`) ; pas de capture de l'Opérateur, allocation au Système visible | `point5_echanges.png` |
| 4 | OK : fonctions impliquées, composants impliqués « System, Opérateur » (DCOV_07) | `point4_6_capacite_chaine.png` |
| 5 | OK : « Position » va de « Déterminer la position » à « Suivre la trajectoire planifiée » | `point5_echanges.png` |
| 6 | OK : chaîne « Inspection » impliquée dans « Inspecter une ligne électrique » | `point4_6_capacite_chaine.png` |
| 7 | OK : module « Exigences système (Agentic MBSE) » avec les 5 exigences | `point7_exigences.png` |
| 8 | OK : lien « Fonction source » vers « Déterminer la position », vu des deux côtés | `point8_lien_exigence_fonction.png`, `point8_lien_vu_de_la_fonction.png` |
| 9 | OK : `python -m sf5.verification` donne `[OK] copie Capella cohérente` | sortie de commande |
| 10 | OK : validation `capellac` 0 erreur, 36 avertissements | sortie de `orchestration.run` |

Avertissements restants, sans erreur : réalisation en LA et missions (hors périmètre SA) ; DWF_DF_03 sur la chaîne
« Inspection », non continue (aucun échange entre « Suivre la trajectoire planifiée » et « Transmettre la vidéo » dans
la réponse enregistrée du faux LLM ; SF3 ne contrôle pas la continuité) ; DCOV_07 sur « Assurer la sécurité du vol »
(toutes ses fonctions sont au Système). DWF_CA_08 a disparu.

Non vérifié ici : une copie produite avec le vrai LLM, et IFE S3. Le modèle IFE a déjà 128 erreurs de validation
Capella avant tout export ; l'import les compte et donne `export_incomplet`.
