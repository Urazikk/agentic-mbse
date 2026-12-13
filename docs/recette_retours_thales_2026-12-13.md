# Retours Thales du 13 décembre 2026 — vérification des corrections

## Objet et périmètre

Rémy Drouin signale que le modèle Capella semble être produit correctement, mais que les téléchargements
Word et Markdown ne fonctionnent pas. Il souhaite pouvoir faire évoluer les exigences, le modèle et la
spécification après un premier export.

Cette correction complète la [PR #72](https://github.com/Urazikk/agentic-mbse/pull/72), relue au commit
`16bc7804beb750a3bcbb99a037aacbce4a751936`. Le travail est isolé sur une autre branche : la branche de Simon,
`main`, l'installation existante et ses données ne sont pas modifiées. Les changements du moteur commun
sont limités aux révisions ; les prompts des analyses ordinaires sont conservés.

Claude Opus a participé à la revue ; Claude Sonnet a réalisé les corrections du moteur et des téléchargements.
Le raccordement HTTP et interface, les contrôles d'intégration et la recette navigateur ont été vérifiés séparément.

## Défauts reproduits et traitement

| Constat | Correction et preuve attendue |
|---|---|
| Après l'accord SA en révision pas à pas, l'agent Exigences pouvait recevoir des listes vides. | Conserver les exigences, liens et contraintes de la proposition courante ; vérifier aussi un refus suivi d'une deuxième proposition. |
| Une révision ultérieure réinjectait les textes S2 initiaux, devenus obsolètes. | Utiliser les identifiants et textes de la version révisée, sans renumérotation ni restauration des anciennes exigences. |
| Après un refus dans la même révision, les prompts pouvaient encore imposer une ancienne exigence. | Les deux agents reçoivent la dernière proposition, la demande initiale et la correction suivante ; le test inspecte les prompts entiers. |
| Une demande concernant seulement la prose rappelait les agents du modèle. | Choix explicite « rédaction seulement » : aucun appel SA ou Exigences, modèle conservé, nouvel accord avant export. |
| La liste des modifications ne montrait pas leur contenu. | Afficher les champs avant/après, y compris les fonctions sources d'une exigence. Les UUID techniques ne créent pas de faux écarts. |
| Une opération Capella rendait indisponibles des fichiers déjà terminés. | Garder les téléchargements disponibles si le graphe est terminé. Refuser les fichiers pendant leur écriture ou après une interruption non reprise. |
| Une panne documentaire pouvait laisser le statut « exporté », sans fichiers accessibles ni reprise proposée. | Statut interrompu fondé sur le checkpoint ; reprise HTTP vérifiée jusqu'aux téléchargements Word et Markdown. |
| En rédaction seule, une erreur du fournisseur ou une réponse vide pouvait être annoncée comme un succès sans prose. | Exiger introduction, contexte et descriptions des capacités utilisables ; sinon interruption récupérable et téléchargements fermés. Une vraie exception du LLM est testée via HTTP. |
| Le Markdown était rangé dans « Fichiers avancés ». | Word, Markdown et ZIP Capella sont présentés directement dans les livrables. Un Word absent est signalé. |
| Un nouveau défaut de traçabilité pouvait être confondu avec un défaut déjà accepté, sur le même élément. | En révision, comparer aussi le niveau et le message ; les défauts de structure restent bloquants. |
| Des décisions JSON mal formées pouvaient provoquer une exception technique. | Valider le schéma avant de lire l'accord enregistré ; erreur lisible, aucun contournement de l'accord humain. |

Le défaut exact sur le poste du tuteur reste à confirmer : son mode d'exécution, ses journaux et la version
installée n'ont pas été fournis. Les défauts ci-dessus sont reproduits localement ; ils ne prouvent pas à eux
seuls la cause de son incident.

## Vérification

La base de la PR #72 passe **643 tests, avec 1 test ignoré sur macOS**. Ce résultat initial ne couvrait pas les
défauts ci-dessus. Les nouvelles régressions sont dans `tests/test_revision_review.py`,
`tests/test_downloads_review.py` et `tests/test_thales_revision_api.py`.

Résultat final sur macOS / Python 3.11 : **691 tests réussis, 1 ignoré, 78,31 secondes**. Les 48 cas ajoutés
incluent les variantes paramétrées. `ruff check .`, `node --check studio/web/app.js` et `git diff --check`
passent. La suite complète a aussi détecté une régression sur un ancien appel direct de l'agent documentaire
sans `cas` ; elle est corrigée et le test existant passe. Les refus successifs en rédaction sont conservés
jusqu'au premier appel du rédacteur, afin de ne pas perdre une consigne intermédiaire.

La recette navigateur utilise Chrome sans interface, un serveur HTTP réel et des réponses LLM déterministes :
téléchargements Word/Markdown/ZIP identiques aux fichiers servis, nouvelle proposition, accord explicite,
révision de rédaction, rechargement pendant la relecture, empreintes des fichiers d'origine inchangées.
Aucune erreur JavaScript relevée, aucun débordement horizontal à 390 pixels. Les captures bureau et mobile
ont été inspectées. Ces vérifications n'évaluent pas la pertinence métier d'un vrai LLM.

Image Docker de validation construite en **Linux/amd64**, puis recette `V2/docker/smoke_docker.py` réussie :
santé, contrôles Host/Origin/CSRF, démo et accord humain, téléchargements Word/Markdown/ZIP/JSON/diagrammes,
rapport d'usage, arrêt et redémarrage avec historique conservé. Conteneur non root, système de fichiers en
lecture seule, volume de test isolé et supprimé après la recette. Image testée :
`sha256:b83c4b3b2b7acede9f03cb2fc4dc1d9148384e6ce5a1e06c076c9a271188fdbe`.
L'image locale est une candidate de vérification, pas une nouvelle release envoyée au tuteur.

Pour reproduire les contrôles du code après installation des dépendances du dépôt :

```sh
python -m pytest tests -q
ruff check .
node --check studio/web/app.js
```

Pour Docker, utiliser le script de recette avec un fichier Compose pointant vers l'image de la branche et
un nom distinct de l'installation en service. Le script crée son propre volume et choisit un port libre.

## Utilisation et limites à transmettre au tuteur

1. Après export, télécharger les fichiers dans **Livrables**. Dans l'application Windows, regarder aussi
   **Mes exports** ; dans le navigateur, le téléchargement suit les réglages du navigateur.
2. Choisir **Demander une modification**, préciser l'élément et le changement, puis sélectionner la portée.
3. **Modèle et exigences** : relire les différences proposées et les anomalies, puis approuver ou demander
   une correction. Chaque révision produit une nouvelle analyse ; l'ancienne reste consultable.
4. **Rédaction seulement** : introduction, contexte et descriptions des capacités peuvent être reformulés.
   Fonctions, échanges, exigences, liens, contraintes, titre et besoin sont conservés. Le rédacteur intervient
   après l'accord : la prose finale doit donc être relue dans les livrables. Pour changer le texte d'une
   exigence, choisir la portée modèle et exigences.
5. Un Word téléchargé puis retouché n'est pas réimporté automatiquement. Un projet Capella modifié à la main
   doit être déposé comme nouvelle entrée S3. Il ne faut pas attendre une fusion automatique des fichiers.
   En S3, les éléments importés restent protégés par les contrôles du projet : les révisions ne permettent
   pas de contourner cette protection pour les supprimer ou les réécrire. Les changements manuels de ces
   éléments se font dans Capella avant de redéposer le projet.

La rédaction reçoit le `specification.md` du dossier de l'analyse d'origine, entier jusqu'à 40 000 caractères.
Au-delà, ou s'il manque, la rédaction seule est refusée avec un message ; la révision du modèle reste possible.
Une modification manuelle de ce Markdown dans le dossier de données serait lue, contrairement au Word
téléchargé. Aucun chemin arbitraire n'est demandé au LLM.

La recette finale sur le vrai PC Windows et dans Capella, ainsi qu'un essai avec le fournisseur du tuteur,
restent nécessaires avant de déclarer la livraison validée chez Thales. Docker Linux/amd64 teste le runtime
destiné à Docker Desktop Windows ; il ne valide pas l'installateur natif ni WebView2.
