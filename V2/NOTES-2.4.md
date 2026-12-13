# Atelier MBSE V2 — notes de la version 2.4.0

Version issue de la revue du tuteur Thales (13/12) : « si le contenu du Word, des exigences ou du Capella ne me
convient pas, que je puisse le mettre à jour ». Paquets : Windows (installeur), Docker poste et Docker serveur,
[release v2.4.0](https://github.com/Urazikk/agentic-mbse/releases/tag/v2.4.0). Les versions précédentes restent
téléchargeables ; le DMG Mac publié est le 2.1 et **ne contient pas** ces corrections.

## Ce qui change

- **Téléchargements Word et Markdown** : la spécification (`specification.docx`, `specification.md`) se télécharge une
  fois l'analyse terminée, y compris pendant que l'import Capella attend une validation.
- **Faire évoluer une analyse exportée** : bloc « Faire évoluer cette analyse » sous les livrables. L'ingénieur écrit sa
  demande ; une nouvelle analyse repart de la version approuvée, passe par les mêmes contrôles et la même validation
  humaine, puis exporte une nouvelle copie. L'analyse d'origine et ses fichiers ne changent pas. Refusé pour les exemples
  enregistrés et pour une analyse importée directement dans un projet.
- **Portée** : `modèle` (agents SA et Exigences relancés, défaut) ou `rédaction` (seule la spécification est réécrite ;
  modèle et exigences inchangés, nouvel accord requis, prose complète obligatoire).
- **Écarts affichés** à la validation : éléments ajoutés, modifiés, supprimés par rapport à la version approuvée.
- Version du moteur V2 : 2.4.0. Image Docker : `atelier-mbse-v2:2.4.0`.

## Limites connues

- Un Word retouché à la main n'est **pas** relu ni resynchronisé : la révision part de l'état approuvé, pas du fichier
  modifié. Les corrections se font par la demande de révision.
- Capella n'est pas dans le conteneur Docker : importer manuellement le ZIP du modèle dans
  Capella 7.0, migrer en 7.0.1 si demandé, valider le modèle.
- Les diagrammes natifs [SAB]/[SDFB] gardent la réserve de lisibilité en thème sombre de Capella.

## Mise à jour : les données sont gardées

Les volumes `atelier-mbse-v2-data` (poste) et `atelier-mbse-serveur-data` (serveur) et les noms de projet Compose ne
changent pas. Arrêter l'ancien lanceur (sans `-v`), extraire le nouveau paquet dans un autre dossier, lancer son
démarreur : il charge l'image 2.4.0 et recrée le service sur le même volume (historique, analyses, clé API et réglages
conservés). Détails : [`docker/LISEZMOI.md`](docker/LISEZMOI.md), [`../docker/LISEZMOI-serveur.md`](../docker/LISEZMOI-serveur.md).
Pour le paquet serveur, recopier aussi le fichier `mbse.env` de l'ancien dossier dans le nouveau avant de démarrer.

## Ce qui est vérifié, et comment

- Tests automatiques sans réseau ni clé API, avec faux LLM : aller-retour, portée rédaction, téléchargements,
  packaging. Ils prouvent la logique, pas la qualité des analyses d'un vrai LLM.
- Recettes Docker et navigateur de la branche de revue (environnement de l'équipe, exemples enregistrés).
- **Non fait à ce jour** : essai de la 2.4 par le tuteur ou un tiers sur un poste Windows réel, révision avec un vrai LLM
  mesurée, ouverture dans Capella d'une copie révisée. Ces points restent à confirmer.
