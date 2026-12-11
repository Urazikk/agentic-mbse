---
titre: Indicateurs de performance et objectifs
numero: 311
date: 11/12/2026
---

**Périmètre des preuves.** Objectifs : document 204 (04/11), après les séries Codestral d’octobre et avant Gemini. Gemini : synthèse du 29/11, poste d'Oscar, code de la PR 59 ; Codestral : historique du 06/10 (PR 36) ou du 15/10 pour Capella. Effectifs variables, codes différents et absence de témoin contemporain : la comparaison est exploratoire, sans preuve d'équivalence entre fournisseurs. Aucun nouvel essai n'est revendiqué au 11/12.

| # | Indicateur / unité | Objectif | Mesure, effectif et méthode | Conclusion |
|---|---|---|---|---|
| I1 | Parcours jusqu'à la pause humaine, % | 100 % ; 5 essais par cas requis pour EF-01/02 | Gemini : **17/17**, soit drone S2 1/1 ; AIDA S2 5/5 ; liens AIDA 5/5 ; IFE S3, AIDA S1 et IFE S1 2/2 chacun. `benchmark.graphe`. Codestral historique : 30/30. | 100 % sur les essais faits ; effectifs incomplets pour qualifier EF-01/02. Mesure la forme, pas la justesse métier. |
| I2 | Acceptation par les règles Capella, % | 0 erreur nouvelle sur 5 essais (EF-09) | Codestral drone : 5/5 (15/10). Gemini AIDA S2 : échec DCOM_23 avant correctif ; **1 réussite après** (0 erreur ; avertissements présents, nombre à confirmer par le log). Deux versions différentes. | Campagne actuelle incomplète. Ne pas interpréter « 1/2 » comme un taux sur une version unique. |
| I3 | Justesse des liens, F1 [0–1] | ≥ 0,90 (EF-05) | SA fournie, cas `aida_liens` : 27 exigences dont **17 notées, 21 liens**, 5 essais ; moyenne Gemini **0,92**, Codestral **0,94**. Comparateur face à la référence d'équipe. | Seuil atteint dans la synthèse. Ne pas étendre le résultat à une SA générée seule. |
| I4 | SA générée, F1 fonctions [0–1] | Aucun seuil fixé | AIDA S2, 7 fonctions Système de référence, 5 essais : Gemini **0,58**, Codestral **0,50**. Comparaison des noms aux fonctions du modèle de référence. | Tendance seulement ; un expert doit fixer le niveau acceptable. F1 liens bout en bout : 0,47 avec Gemini. |
| I5 | Durée S2, secondes hors relecture | < 180 s jusqu'à Capella (ENF-01) | Drone Codestral : **79–122 s jusqu'à Capella**, 5 essais du 15/10. Docker Gemini : **52 s jusqu'à l'export seulement**, 1 essai du 03/12. | Historique conforme ; durée complète actuelle non qualifiée. Les deux points d'arrêt ne sont pas comparables. |
| I6 | Consommation, tokens et €/analyse | 0 € LLM ; budget projet ≤ 200 € (ENF-02) | Gemini : **6 600–68 300 tokens moyens selon le cas**, effectifs d'I1 ; coût LLM déclaré nul sur le compte gratuit lors des essais. Métadonnées de consommation du fournisseur. | Observation datée, pas garantie de gratuité future ; ne constitue pas un bilan financier de tout le projet. |
| I7 | Installation autonome, minutes | < 30 min, sans aide (ENF-08) | Scripts `installer.*` pour ENF-08 ; tiers hors équipe. Essai V2 suivi séparément (313, ENF-11). | **Non mesuré.** Les durées estimées du guide ne sont pas des résultats. |

## Lecture et reproductibilité

- **F1** = moyenne harmonique de la précision et du rappel. Référence d'équipe, vocabulaire et appariement par nom influencent I3/I4 ; une proposition différente peut être pertinente. Aucun de ces scores ne remplace la revue métier.
- **Capella** vérifie ses règles évaluées par `capellac`, pas toute la justesse du système. Compter séparément erreurs nouvelles, avertissements et règles non évaluées. La relance réussie sans boucle ne démontre pas à elle seule que le message `BOUCLE` corrige ce défaut.
- **Bruts** : CSV Codestral conservés dans `docs/benchmark_2026-10-06/`. Pour Gemini, `docs/benchmark_sans_mistral.md` ne contient que les synthèses ; CSV et détails restés sur le poste d'Oscar, à archiver avec commit, modèle exact, dates et rapports Capella.
- **Prochaine campagne** : cinq essais par cas et version, témoin contemporain si accessible, mêmes paramètres et points d'arrêt. Conserver aussi échecs, anomalies et nombre de corrections ; ne pas sélectionner uniquement les réussites.
