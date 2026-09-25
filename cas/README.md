# Cas d'usage

Un cas = une définition JSON dans `definitions/` :
`scenario` (S1/S2/S3), `besoin`, `exigences_fournies` (S2), `modele_entree` (S3), `reference` (optionnel).

| Cas | Scénario | Référence | Source |
|---|---|---|---|
| ife_s1 | S1 consigne seule | modèle IFE complet | Capella samples (GitHub dbinfrago/Capella-IFE-sample) |
| ife_s3 | S3 modèle troué (50 % des fonctions feuilles système retirées) | modèle IFE complet | idem |
| drone_s1_tuteur | S1, consigne du tuteur au cadrage | aucune, revue humaine | compte rendu cadrage |
| drone_s2_provisoire | S2, 5 exigences inventées | aucune | à remplacer |
| aida_s1 | S1 consigne seule | SA du modèle AIDA | AIDA, IRT Saint Exupéry (CC BY-SA 4.0, voir `references/LICENCE-AIDA.md`) |
| aida_s2 | S2, 27 exigences système d'AIDA (REQ-001 à REQ-027, traduites en français) | SA AIDA + liens exigence-fonction (`aida_s2_liens.json`, validée par Simon, SF3, le 25/09) | idem |
| aida_s3 | S3 modèle troué (3 des 7 fonctions feuilles système retirées) | SA du modèle AIDA | idem |

Outils :
- `python -m cas.extracteur modele.aird cas/references/x.json "besoin"` : couche SA Capella vers état JSON
- `python -m cas.trouer ref.json cas/entrees/x_s3.json --part 0.5` : entrée S3 à compléter
- `cas/comparateur.py` : rappel / précision / F1 par similarité de noms (capacités, fonctions système, échanges) ;
  liens exigence-fonction si la référence en contient (exigences appariées par identifiant, seules celles qui
  ont un lien de référence sont notées)

## Ajouter un modèle officiel
Training Material Capella : AIDA (drone, IRT Saint Exupéry, sahara.irt-saintexupery.com/AIDA/AIDAArchitecture),
Level-crossing Traffic Control, Hubble, Alarm Clock (version française dispo). Télécharger, puis extracteur + trouer.

## Constats sur AIDA
12 capacités, 22 fonctions (7 système, 15 d'acteurs), 42 échanges, 3 chaînes, 118 exigences.
Référence et cas traduits en français (public cible français, agents qui nomment en français). Les exigences
sont liées aux composants physiques (couche PA), jamais aux fonctions SA : aucun lien exigence-fonction à reprendre.
SF3 relève 3 capacités vides, 2 fonctions orphelines et 1 chaîne courte. Modèle source (80 Mo, non versionné) :
dépôt STARIONGROUP/Auriga, `TestData/aida-single-model/AIDA.aird`.

## Constats sur IFE
13 capacités, 43 fonctions, 41 échanges, 10 chaînes, 0 exigence. Le modèle est volontairement partiel :
SF3 relève 9 capacités vides, 5 chaînes [NOT DONE] et 11 fonctions orphelines.
Aucun modèle officiel ne contient d'exigences liées : pour S2 et pour mesurer l'agent Exigences,
il faut rédiger nous-mêmes une référence d'exigences (le cas drone de l'équipe).
