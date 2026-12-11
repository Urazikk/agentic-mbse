---
titre: Architecture fonctionnelle finale et état de l’art global
numero: 101
date: 11/12/2026
---

**Besoin Thales.** Assister l'ingénieur dans la production d'une analyse système ARCADIA (SA), de ses exigences et de sa spécification. La solution propose ; l'ingénieur reste responsable de la justesse métier. Aucun gain de temps face à un expert n'a encore été mesuré en situation comparable.

**Périmètre.** S1 : consigne seule ; S2 : exigences seules, tranche prioritaire ; S3 : modèle SA à compléter. Capacités, fonctions décomposées, échanges, chaînes, allocation au système ou aux acteurs ; contraintes non fonctionnelles. Capella 7.0 ; ni LA ni PA. Essais sur des cas publics : IFE, AIDA et drone de l'équipe.

![Architecture fonctionnelle finale](architecture_fonctionnelle.svg)

## Services engagés et état documenté au 11/12

*Livré* signifie implémenté et intégré ; cela ne signifie pas que tous les critères de recette sont satisfaits. Les preuves et réserves sont détaillées dans les documents 310 et 311.

| SF | Service et responsable / testeur | État | Preuve et réserve principale |
|---|---|---|---|
| SF1 | Importer et qualifier — Mathis / Hugo | Livré | S1/S2/S3 ; textes, PDF, Word et copie de projet Capella ; qualification du scénario. |
| SF2 | Proposer SA et exigences — Hugo / Simon | Livré | 17/17 essais Gemini atteignent la pause humaine ; effectifs inégaux selon les cas. F1 liens 0,92 avec SA donnée, F1 fonctions 0,58 sur AIDA S2 : relecture métier nécessaire. |
| SF3 | Contrôler liens et incohérences — Simon / Gautier | Livré | Structure et traçabilité contrôlées par le code ; réparations journalisées. Le sens métier reste humain. |
| SF4 | Faire valider — Gautier / Oscar | Livré | Accord explicite dans l'interface, refus commenté, reprise ; génération pas à pas dans les sources, absente de la release du 05/12. |
| SF5 | Exporter modèle et spécification — Oscar / Nicolas | Partiel | Copie Capella, Word, Markdown et schémas. Acceptation Capella à requalifier avec le LLM actuel ; diagrammes natifs peu lisibles en thème sombre. |
| SF6 | Orchestrer et journaliser — Nicolas / Mathis | Livré | Graphe explicite, état partagé, correction bornée et journal ; aucun agent ne choisit seul d'exporter. |
| SF7 | Configurer et suivre le budget — Mathis / Oscar | Partiel | Fournisseur sélectionnable, consommation enregistrée, rapport d'usage. Avec Gemini, alertes seulement sur une limite saisie (ENF-10). |
| SF8 | Installer hors ECE — Simon / Nicolas | Partiel | Sources, application V2 et Docker disponibles ; installation autonome par un tiers non mesurée (ENF-08). |

**Ajouts au périmètre initial.** Réparation sans LLM (SF3), validation par `capellac` et agent documentaire (SF5), interface et génération pas à pas (SF4), V2 native et Docker (SF8), rapport d'usage et questionnaire (SF7). Les exigences initiales restent visibles ; les ajouts ENF-11/12 sont comptés séparément dans le 310.

## État de l'art global et positionnement

| Approche | Apport établi par la source | Positionnement du PFE et limite de comparaison |
|---|---|---|
| Capella / ARCADIA [1] | Modélisation des capacités, fonctions, échanges et allocations, avec vues dédiées. | Outil cible et référentiel de travail ; le projet automatise une proposition de SA, sans remplacer la méthode ni l'expert. |
| Obeo AI for Capella [2] | Connexion des agents à Capella par MCP ; interactions contrôlées et traçables. | Notre PoC assemble un graphe SA/exigences, des contrôles et un export sur copie. Pas de benchmark direct : aucune supériorité revendiquée. |
| MARE [3] | Collaboration de cinq agents pour l'ingénierie des exigences, évaluée sur ses propres cas. | Intérêt du découpage des rôles ; ses résultats ne prouvent pas la qualité de notre SA ni la validité d'un modèle Capella. |

**Apport de l'équipe.** Une chaîne explicite reliant proposition SA, exigences traçables, contrôles, décision et export ; un banc d'essai et des livrables reproductibles. LLM, Capella, LangGraph et capellambse restent des composants tiers. Le multi-agents n'a pas été comparé à un agent unique sur les mêmes cas.

## Quatre critères de réussite initiaux

1. **Réouverture Capella : partiellement prouvée.** Drone codestral : 5/5 le 15/10. Gemini AIDA S2 : un échec avant correction puis une réussite après ; campagne homogène de cinq essais encore requise.
2. **Chaque exigence liée : partiellement prouvée.** Historique Codestral : 100 % ; couverture Gemini à archiver, contrôle non bloquant. Distinguer couverture et F1 (311).
3. **Accord avant écriture : contrôlé dans l'usage interactif.** Les scripts de test peuvent fournir un accord automatique sur une copie ; l'import direct l'interdit.
4. **Installation par un tiers : non prouvée.** Les essais de l'équipe et la CI ne remplacent pas ce test.

**Sources consultées le 11/12/2026 :** [1] [Capella, Features](https://mbse-capella.org/features.html) ; [2] [Obeo, AI for Capella](https://www.obeosoft.com/fr/produits/ai-for-capella/) ; [3] [Jin et al., MARE, 2024](https://arxiv.org/abs/2405.03256). État de l'art détaillé historique : `docs/soutenance2/0b_etat_de_l_art.md` ; ses références marquées « à vérifier » ne sont pas reprises comme preuves ici.
