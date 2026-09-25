# Modèle AIDA : licence et attribution

`aida_sa.json` (référence) et `../entrees/aida_s3_troue.json` sont dérivés de la couche SA du modèle Capella AIDA
(drone d'inspection d'avion avant vol) :

- Copyright (c) 2016-2026 IRT AESE (IRT Saint Exupéry). Contributeurs : Pierre Virelizier, Tatiana Prosvirnova,
  Estelle Saez (contribution initiale), Romaric Demachy (versions système 4.4 et 4.5).
- Licence : Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0),
  https://creativecommons.org/licenses/by-sa/4.0/
- Source utilisée : dépôt public STARIONGROUP/Auriga, `TestData/aida-single-model` (Apache-2.0 pour le dépôt,
  CC BY-SA 4.0 pour le modèle AIDA).
- Transformation : extraction de la SA par `cas/extracteur.py` ; les 27 exigences de niveau système
  (REQ-001 à REQ-027) sont reprises, nettoyées du HTML, dans `../definitions/aida_s2.json`.

- Traduction : le projet s'adresse à un public français et ses agents nomment les éléments en français ;
  les noms (capacités, fonctions, acteurs, chaînes, échanges) et les 27 exigences ont été traduits en français
  par l'équipe (25/09/2026), étiquettes de modélisation ([SysFun_1], [OP]...) retirées. Sans cela, le comparateur
  par similarité de noms donnait un F1 proche de 0 quel que soit le modèle.

Ces fichiers dérivés restent sous CC BY-SA 4.0.
