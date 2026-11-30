# Diagrammes lisibles dès l'ouverture de la copie Capella (retour du mentor, 25/10)

Demande : quand l'ingénieur ouvre la copie produite par l'outil, il voit directement des diagrammes lisibles,
sans les créer ni les arranger. Jusqu'ici l'export écrivait tous les éléments SA (capellambse 0.8.1) mais pas le
`.aird` : aucun diagramme ; un diagramme créé à la main dans Capella puis rempli (« Insert » des fonctions et
échanges) est « pas bien ajusté » : éléments empilés, traits qui se croisent.

## 1. Ce que permet l'outillage (constats du 25/10)

### capellambse 0.8.1 (installé, figé dans `constraints.txt`)

- **Lecture** des diagrammes : `model.diagrams`, `DRepresentationDescriptor` (`capellambse/model/diagram.py`), avec
  leurs éléments (`.nodes`) ; parseur du `.aird` dans `capellambse/aird/` (notation GMF : positions, tailles,
  ports, trajets).
- **Rendu** d'un diagramme existant : `diagram.render("svg")` (SVG aux couleurs de Capella, `capellambse/svg/`),
  `render("png")` seulement si `cairosvg` est installé (DLL Cairo sous Windows : pas retenu).
- **Création : aucune.** Pas d'API pour ajouter une représentation Sirius au `.aird` (aucun `create` côté
  `aird`, les descripteurs sont en lecture). Il faut écrire le XML Sirius et GMF soi-même.
- Modèle de référence : le paquet source de capellambse 0.8.1 (PyPI) contient `tests/data/models/test7_0`
  (Apache-2.0), enregistré par Capella 7.0, avec un `[SAB] Main` et un `[SDFB]` : structure exacte d'un diagramme
  SA (DSemanticDiagram, DNodeContainer, DNode, ports en `ownedBorderedNodes`, DEdge, notation GMF, types de
  vues 2002 / 7001 / 3007 / 3001 / 3012 / 4001).
- Noms des mappings Sirius : `context.odesign` du dépôt eclipse-capella/capella
  (`core/plugins/org.polarsys.capella.core.sirius.analysis/description/`, branche master ; 7.0 a les mêmes noms) :
  SAB = conteneurs `System Actors` et `System System` (ce dernier réutilise les sous-mappings du premier :
  fonction `CA System Function`, port `CA Flow Port on System Function`), arête
  `CA DataFlow between Function` ; SDFB = conteneur `SDFB_Function`, port `SDFB_Pin`, arête `SDFB_Exchange`.
  Presque tous ont `createElements="false"` (diagrammes « Blank ») : Sirius garde ce qu'on écrit et n'ajoute
  rien de lui-même, sauf le cadre du Système (`synchronizationLock`).

### Écosystème

- **capellambse-context-diagrams** 0.8.6 (DB InfraGO, Apache-2.0, PyPI) : diagrammes de contexte calculés
  (architecture, flux, chaînes) et rendus en SVG, avec disposition ELK. **Écarté** : la disposition passe par un
  binaire elk.js **téléchargé depuis GitHub à l'exécution** (`_elkjs.py`, `download_binary`), donc un second appel
  sortant (l'architecture n'autorise que le LLM), impossible hors ligne et bloqué dans certains réseaux ; et il
  produit des images, pas des diagrammes Capella.
- **Graphviz** : l'interface l'utilise via `st.graphviz_chart` (rendu dans le navigateur) ; il n'y a pas de
  binaire `dot` sur le poste de l'ingénieur ni en CI : inutilisable pour produire des fichiers.
- **Capella** lui-même (« Arrange All », outils d'initialisation des diagrammes) : seulement depuis l'application
  (pas d'API REST ; `capellac` sait importer, migrer, valider, pas créer de diagramme).

D'où le choix : une **disposition calculée par notre code** (`sf5/disposition.py`, sans dépendance), utilisée deux
fois.

## 2. Ce qui est livré

### Option B, toujours active : images des vues (`sf5/images.py`)

À l'export, depuis l'état approuvé : `sorties/<run>/diagrammes/architecture_sa.svg|png` (Système, acteurs,
fonctions feuilles, échanges) et `chaine_<CHN>.svg|png` (une par chaîne fonctionnelle), à côté de la copie
Capella, même sans copie. SVG écrit à la main, PNG dessiné avec Pillow (déjà installé avec Streamlit) et la police
Open Sans fournie par capellambse. La spécification les reprend (section « 4.3 Vues de l'architecture ») : liens
SVG dans `specification.md`, PNG dans `specification.docx`. Le PNG de l'architecture est téléchargeable dans
l'interface.

### Option A, essai désactivé par défaut : diagrammes natifs (`sf5/diagrammes_capella.py`)

Avec `CAPELLA_DIAGRAMMES=1` dans `.env`, la **copie** (jamais le modèle d'origine, jamais l'import direct
`--en-place`) reçoit :
- **[SAB] Architecture SA (Agentic MBSE)** (cible : paquet Structure) : cadres du Système et des acteurs (leurs
  `Part`), fonctions feuilles allouées, ports réels de chaque échange, échanges ;
- **[SDFB] Fonctions et échanges (Agentic MBSE)** (cible : Root System Function) : mêmes fonctions aux mêmes
  places, sans cadres.

Positions, tailles, ports et trajets (points de passage GMF) viennent de `sf5/disposition.py`. Les éléments sont
résolus dans la copie relue par capellambse (une fonction non allouée, une fonction mère, un échange rebranché
ailleurs ne sont pas dessinés). Un nouvel export du même modèle remplace ces deux diagrammes au lieu de les
dupliquer. Après écriture, `controler()` relit le `.aird` (descripteurs, identifiants uniques, notation GMF,
arêtes, cibles dans le `.capella`, relecture et rendu par capellambse) ; toute erreur rend au `.aird` son contenu
d'avant : l'export reste valable, sans diagramme, avec une note au journal. `python -m sf5.verification` fait le
même contrôle (point 9).

### Disposition (`sf5/disposition.py`)

- Système au centre ; ses fonctions en colonnes par couches selon les échanges (une fonction après celles qui
  l'alimentent, cycles rompus), 5 colonnes au plus, ordre dans chaque colonne par barycentre (moins de croisements).
- Acteurs qui alimentent surtout le Système à gauche, les autres à droite (équilibrés), fonctions empilées dans
  leur cadre dans l'ordre des fonctions du Système qu'elles touchent.
- Ports sur le côté tourné vers l'autre extrémité, répartis le long du côté.
- Trajets : droit s'il ne traverse aucune fonction et qu'il est horizontal ou vertical ; sinon en Z par le
  milieu de l'espace entre les deux ; sinon par un couloir libre entre deux rangées ; les échanges qui partagent
  un couloir sont décalés de 6 pixels.

## 3. Ce qui a été vérifié ici (Linux, sans Capella)

- Tests `tests/test_diagrammes.py` (sans réseau, modèle vide, faux LLM) : aucune fonction ni cadre ne se
  chevauche, aucun trajet ne traverse une fonction, ports sur les bords ; images SVG/PNG valides ; Word avec les
  images ; copie avec diagrammes vérifiée par `sf5.verification` ; capellambse relit les deux diagrammes, y
  retrouve chaque fonction feuille, chaque échange, le Système et les acteurs, et dessine le SAB avec la fonction
  de l'Opérateur à gauche du Système et celle du Centre de maintenance à droite ; nouvel export sans doublon ;
  modèle d'origine inchangé ; `.aird` restauré si un défaut est détecté.
- Rendu par capellambse du SAB et du SDFB écrits (SVG converti en PNG pour relecture) : conforme à la disposition
  calculée, traits en équerre conservés.

## 4. Ce qui ne l'est pas, risques

- **Ouvert une seule fois dans le vrai Capella** (recette Windows du 21/11, Capella 7.0.1 : 6 points sur 8 OK,
  réserves D4 et D5 corrigées le 28/11, à revérifier). capellambse lit la même structure que Sirius mais ne l'exécute pas.
  Risques : style ou mapping refusé par Sirius à l'ouverture, actualisation (F5) qui recalcule les styles (sans
  gravité) ou qui ajoute des éléments, en-tête des cadres mal estimé (fonctions décalées de quelques pixels),
  validation `capellac` qui signale les diagrammes. Le pire cas (session Sirius qui ne s'ouvre pas) toucherait le
  critère 1 : c'est pourquoi l'essai est désactivé par défaut. Procédure : `docs/verification_capella.md`,
  section 6 (8 points, 15 minutes, sous Windows).
- Noms d'échanges (28/11, réserve D4) : posés par `disposition.etiquettes` à côté de leur trait, hors des fonctions
  et des autres noms, position écrite dans le nœud GMF 6001 telle que capellambse la relit ; la taille des noms est
  estimée (Segoe UI 8 pt) et le placement de Capella supposé identique à celui relu par capellambse : à revérifier.
  Libellés en vert foncé 0,60,30 déclarés dans `customFeatures` (réserve D5).
- Pas de diagramme de chaîne fonctionnelle natif ([SFCD]) ni de diagramme de capacité ([CC], [MCB]) : les chaînes
  ont leurs images. Pas de diagramme sur le modèle d'origine ni en import direct.
- Grand modèle (plus de 30 fonctions feuilles) : la vue reste lisible mais large ; aucun repli automatique
  sur les fonctions principales (l'interface le fait, pas l'export).

## Sources

- py-capellambse 0.8.1 : https://github.com/dbinfrago/py-capellambse (paquet PyPI `capellambse`, sources et
  `tests/data/models/test7_0`).
- capellambse-context-diagrams 0.8.6 : https://github.com/dbinfrago/capellambse-context-diagrams (PyPI).
- Capella, `context.odesign` : https://github.com/eclipse-capella/capella (core/plugins/org.polarsys.capella.core.sirius.analysis).
- Sirius (format DRepresentationDescriptor / DSemanticDiagram, notation GMF) : https://eclipse.dev/sirius/.
