# Benchmark codestral du 06/10/2026 (PR #33 à #36)

Mesures faites avec `python -m benchmark.graphe --fournisseurs codestral --runs N` (chaîne complète jusqu'à la
pause humaine, `codestral-latest`, offre gratuite Mistral). Copie des tableaux de `benchmark/resultats/` (dossier
exclu de git) ; l'état final de chaque passage (`*_details/`) est resté sur le poste d'Oscar.

## Séries de 5 runs (à citer)

| Fichiers | Code mesuré | Heure | Cas |
|---|---|---|---|
| `main_c29318c_*` | `main` avant la PR #33 (c29318c) | 16h57 | AIDA S2 |
| `branche_71637df_*` | PR #33 fusionnée (chaînes avec leurs échanges demandés à l'agent SA) | 21h19 | AIDA S2 |
| `deduits_a838539_*` | PR #34 : échanges des chaînes déduits par le code | 22h22 | AIDA S2, Drone S2 |
| `temoin_c29318c_soir_*` | `main` avant la PR #33, relancé comme témoin | 22h55 | AIDA S2 |
| `precedent_*` | PR #36 : échanges des chaînes retirés du prompt de correction (code livré) | 23h15 | AIDA S2, Drone S2 |
| `regression_d5f0f6b_*` | PR #36, non-régression | 23h51 | IFE S1, IFE S3, AIDA S1, aida_liens |

## Ce qu'on peut en dire

- **SA démesurées** (100 à 200 fonctions, colonne `nb_fonctions` des CSV) : 0 run sur 10 avant la PR #33
  (séries `main` et `temoin`), 5 sur 13 avec les versions intermédiaires de la PR #33 et la PR #34, 0 sur 5 avec
  la PR #36. Cause : depuis la PR #33, l'état renvoyé à l'agent SA pour correction contenait les échanges de chaque
  chaîne ; la PR #36 les retire.
- **Code livré (PR #36)** : 30 runs validés sur 30 sur les 6 cas. AIDA S2 : F1 fonctions 0,50, F1 liens 0,29.
  **aida_liens : F1 liens 0,94** (5/5), chiffre de l'agent Exigences seul à annoncer (les prompts des agents SA et
  Exigences n'ont pas changé depuis).
- **F1 d'AIDA S2 entre versions** : les écarts sont dans le bruit d'un run à l'autre (F1 liens de 0,15 à 0,56 pour
  une même version ; témoin 0,56 en F1 fonctions contre 0,50 pour le code livré). Le « 0,64 contre 0,33 » de la
  journée comparait deux séries lancées à 4 h d'écart : à ne pas citer.

## Séries de 3 runs (à ne pas citer)

`serie3runs_<heure>.*` : versions intermédiaires de la branche de la PR #33 pendant la journée, avant que la méthode
(5 runs et un témoin relancé le même soir) soit fixée. Le commit exact mesuré par chaque série n'a pas été consigné.
Gardées pour l'historique : elles ont conduit à conclure à tort, sur 3 runs, que la PR #33 ne dégradait pas AIDA S2.
