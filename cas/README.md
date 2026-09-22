# Cas d'usage

Un cas = une définition JSON dans `definitions/` :
`scenario` (S1/S2/S3), `besoin`, `exigences_fournies` (S2), `modele_entree` (S3), `reference` (optionnel).

| Cas | Scénario | Référence | Source |
|---|---|---|---|
| ife_s1 | S1 consigne seule | modèle IFE complet | Capella samples (GitHub dbinfrago/Capella-IFE-sample) |
| ife_s3 | S3 modèle troué (50 % des fonctions feuilles système retirées) | modèle IFE complet | idem |
| drone_s1_tuteur | S1, consigne du tuteur au cadrage | aucune, revue humaine | compte rendu cadrage |
| drone_s2_provisoire | S2, 5 exigences inventées | aucune | à remplacer |

Outils :
- `python -m cas.extracteur modele.aird cas/references/x.json "besoin"` : couche SA Capella vers état JSON
- `python -m cas.trouer ref.json cas/entrees/x_s3.json --part 0.5` : entrée S3 à compléter
- `cas/comparateur.py` : rappel / précision / F1 par similarité de noms (capacités, fonctions système, échanges)

## Ajouter un modèle officiel
Training Material Capella : AIDA (drone, IRT Saint Exupéry, sahara.irt-saintexupery.com/AIDA/AIDAArchitecture),
Level-crossing Traffic Control, Hubble, Alarm Clock (version française dispo). Télécharger, puis extracteur + trouer.

## Constats sur IFE
13 capacités, 43 fonctions, 41 échanges, 10 chaînes, 0 exigence. Le modèle est volontairement partiel :
SF3 relève 9 capacités vides, 5 chaînes [NOT DONE] et 11 fonctions orphelines.
Aucun modèle officiel ne contient d'exigences liées : pour S2 et pour mesurer l'agent Exigences,
il faut rédiger nous-mêmes une référence d'exigences (le cas drone de l'équipe).
