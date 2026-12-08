---
titre: Tableau des indicateurs de performance et des objectifs
numero: 311
date: 08/12/2026
---

Sept indicateurs : quatre de **qualité** (ce que vaut la proposition), trois de **performance** (ce qu'elle coûte).
Objectifs fixés en phase 2 (document 204, 04/11), avant les mesures du 29/11, sauf mention. Mesures : gemini-lite,
code du 29/11, poste d'Oscar ; méthode du 06/10 (5 runs, témoin) ; codestral rappelé pour comparaison.

| # | Indicateur | Définition et unité | Méthode de mesure | Objectif (source) | Mesuré | Écart |
|---|---|---|---|---|---|---|
| I1 | Taux de runs menés jusqu'à la validation humaine | runs sans anomalie bloquante restante / runs lancés, % | `python -m benchmark.graphe --runs 5`, 6 cas publics | 100 % (EF-01, EF-02) | 17/17 = 100 % (codestral : 30/30) | atteint |
| I2 | Acceptation par Capella | analyses exportées avec 0 erreur nouvelle à la validation `capellac` / analyses exportées, % | `orchestration.run` jusqu'à `capellac`, Capella 7.0.1 | 100 % sur 5 runs (EF-09, critère 1) | codestral drone S2 : 5/5. gemini-lite AIDA S2 : 1/2 (boucle, corrigée) | non atteint avec gemini-lite : à remesurer sur 5 runs |
| I3 | Justesse des liens exigence-fonction | F1 des liens face à la référence d'équipe, sans unité (0 à 1) | comparateur sur `aida_liens` (SA d'AIDA donnée, 27 exigences, 17 notées) | ≥ 0,90 (EF-05) | 0,92 (codestral : 0,94, de 0,88 à 0,98) | atteint |
| I4 | Qualité de la SA générée seule | F1 des fonctions face au modèle AIDA officiel (fonctions principales) | comparateur sur `aida_s2`, 5 runs | **pas d'objectif fixé** avant la mesure (seuil demandé au tuteur) | 0,58 (codestral : 0,50) | suivi sans seuil ; déclaré comme limite |
| I5 | Durée d'une analyse S2 | secondes, hors temps de décision humaine | chronométrage, drone S2 | < 180 s (ENF-01 : 10 min de démo) | 79 à 122 s jusqu'à `capellac` (codestral, 5 runs) ; 52 s jusqu'à l'export dans Docker (gemini-lite, 1 run) | atteint |
| I6 | Coût LLM d'une analyse | tokens (entrée + sortie) et € par run | `consommation.json` (`usage_metadata` du fournisseur) | 0 € (ENF-02, budget 200 €) | 12 900 (drone) à 68 300 (IFE S3) tokens ; 0 € | atteint |
| I7 | Installation par un tiers | minutes, de l'archive à la première démo, sans aide | tiers chronométré avec `docs/installation_tiers.md` | < 30 min (ENF-08, critère 4) | non mesuré | **non mesuré** |

## Ce que les indicateurs ne mesurent pas

- **I3 et I4** comparent à une référence : un lien juste absent de la référence compte comme faux. I3 ne porte que
  sur 17 exigences notées par l'équipe (aucun modèle public ne lie exigences et fonctions SA).
- **I4** apparie les fonctions par nom : une fonction bien pensée mais nommée autrement compte comme manquée. C'est un
  indicateur de tendance entre versions, pas une note de qualité métier ; le sens métier reste la relecture humaine.
- **I2** ne voit que les règles que Capella contrôle en ligne de commande (`REQ_Relation_02` non évaluée, V2).
- **I1** mesure la forme (contrôles SF3 passés), pas la justesse.

## Contrôle complémentaire

Le **nombre de corrections automatiques** par run (0,6 en moyenne sur AIDA S2) et les **anomalies restantes par
code** (`codes_anomalies` du benchmark) expliquent les écarts d'I1 et d'I2 : c'est par eux qu'ont été trouvés DCOM_20
(15/10) et la boucle DCOM_23 (29/11). Données brutes : CSV du benchmark (`benchmark/resultats/`), tableaux recopiés
dans `docs/benchmark_2026-10-06/` et `docs/benchmark_sans_mistral.md`.
