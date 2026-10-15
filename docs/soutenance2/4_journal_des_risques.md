# Agentic MBSE : journal des risques techniques

État au 15/10/2026. Gravité (G) et probabilité (P) : 1 faible, 3 forte. **Nouveau** = découvert en construisant.

## Risques actifs

| ID | Risque | G | P | Constat | Mitigation | Échéance | Resp. |
|---|---|---|---|---|---|---|---|
| R1 | Quota LLM gratuit épuisé ou API indisponible pendant la démo | 3 | 2 | Une seule clé Mistral ; 429 observés sur mistral-small | Plan B : faux LLM, même démo, 0 erreur Capella ; `ministral-14b` en secours ; 1 appel par seconde et 6 nouvelles tentatives | prêt, répété le 15/10 | Mathis (SF7) |
| R2 | **Nouveau** : qualité de la SA générée de bout en bout insuffisante pour un ingénieur | 3 | 3 | AIDA S2 : F1 fonctions 0,50, F1 liens 0,29 (contre 0,94 quand la SA est donnée) | Fixer un seuil cible avec le tuteur ; essais de prompts mesurés sur 5 runs + témoin | seuil validé le 06/11 | Hugo (SF2) |
| R3 | Installation hors ECE non prouvée (critère 4) | 3 | 2 | Scripts validés seulement en CI sur machines vierges | Installation par une personne hors équipe, poste Windows, chronométrée, compte rendu | 23/10 | Simon (SF8) |
| R4 | Connaissance concentrée sur deux membres | 3 | 3 | Commits : Simon et Oscar seulement ; le jury interroge chacun sur son SF | Une fiche d'une page par SF, relue par son responsable ; chacun présente son SF à la répétition | 20/10 | toute l'équipe |
| R5 | **Nouveau** : mesures bruitées, conclusions fausses | 2 | 3 | 06/10 : écart 0,64 contre 0,33 dû au bruit entre deux séries ; 3 runs insuffisants | Méthode fixée : 5 runs + témoin relancé dans la même session ; tableaux archivés dans `docs/` | appliqué depuis le 06/10 | Oscar |
| R6 | **Nouveau** : en S3, l'agent modifie ou renomme des éléments importés | 2 | 3 | IFE S3 : 25 `ELEMENT_IMPORTE_MODIFIE` sur 5 runs ; noms « [NOT DONE] » du modèle IFE qui coûtent des tours | Réparation sans ambiguïté des noms ; traitement des « [NOT DONE] » | 13/11 | Simon (SF3) |
| R7 | Import automatique Capella limité à Windows | 2 | 2 | `capellac` testé sous Windows seulement | Ne rien promettre d'autre ; procédure manuelle documentée pour macOS et Linux | assumé | Oscar (SF5) |
| R8 | Modèle sans diagramme : l'ingénieur doit créer ses vues | 1 | 3 | `.aird` non mis à jour par capellambse | Procédure de création des diagrammes SAB et SDFB ; piste : génération via capellambse | 27/11 | Oscar (SF5) |

## Risques fermés ou disparus

| Risque | Découvert | Fermé | Comment |
|---|---|---|---|
| **DCOM_20** : échange branché sur une fonction décomposée, copie refusée par Capella (Drone S2 codestral : 3/3 en échec) | 14/10 (nouveau) | 15/10 | Le message de SF3 nomme l'extrémité à changer et les sous-fonctions candidates : 5/5 validés, 0 erreur |
| SA démesurées (100 à 200 fonctions, 5 runs sur 13) quand l'agent SA devait lister les échanges des chaînes | 06/10 (nouveau) | 06/10 | Échanges des chaînes déduits par le code (PR #34, #36) : 0 sur 5 |
| 128 erreurs Capella déjà présentes dans le modèle IFE comptées comme nôtres | 07/10 (nouveau) | 07/10 | Le modèle d'origine est validé une fois, seules les erreurs ajoutées comptent (PR #37) |
| Copie Capella impossible si le nom du modèle contient un espace ou un accent | 29/09 (audit) | 29/09 | Noms encodés en URL gérés à la copie |
| Faux « workspace utilisé » lu dans la sortie de Capella | 29/09 | 29/09 | Verrou détecté avant la copie, sortie lue seulement en cas d'échec |
| Modèle d'exemple non ouvrable dans le Capella public (vue Thales « Diagram Styler ») | 26/09 | 26/09 | Vue retirée de la copie |
