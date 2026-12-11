---
titre: Plan de validation et protocole de test
numero: 205
date: 11/12/2026
---

Plan issu de la séquence 2 (04/11/2026), avec des annotations de suivi datées des 11, 18 et 25/11 conservées ci-dessous. Une ligne par exigence du document 204 ; bilan à jour dans le 310. LLM mesuré : `codestral-latest` (offre gratuite Mistral d'alors). Un run = chaîne complète jusqu'à la
pause humaine (`python -m benchmark.graphe --fournisseurs codestral --runs 5`), ou jusqu'à la validation `capellac`
pour Drone S2. Tableaux bruts : `docs/benchmark_2026-10-06/`.

**Méthode de mesure (leçon du 06/10).** Une série de 3 runs nous a fait conclure à tort qu'une PR ne dégradait rien,
puis deux séries lancées à 4 h d'écart ont fait croire à une chute du F1 (0,64 contre 0,33) qui était du bruit. Depuis :
5 runs par mesure et un **témoin** (version précédente) relancé dans la même session.

| Exigence | Méthode de vérification | Critère de succès | Résultat | Statut |
|---|---|---|---|---|
| EF-01 SA depuis exigences (S2) | benchmark 5 runs, Drone S2 et AIDA S2 | 5/5 atteignent la validation | 5/5 et 5/5 (06/10) | validé |
| EF-01 qualité de la SA | comparateur face au modèle AIDA officiel (F1 fonctions) | pas de seuil fixé | F1 fonctions 0,50 en S2, 0,32 en S1 | non concluant |
| EF-02 S1 | benchmark 5 runs IFE S1, AIDA S1 | 5/5 | 5/5 et 5/5 | validé |
| EF-03 S3 | benchmark IFE S3 + contrôle `controler_conservation` + `capellac` | 5/5, 0 élément supprimé, 0 erreur nouvelle | 5/5 ; 0 erreur Capella nouvelle (07/10) | validé |
| EF-04 chaque exigence liée | colonne « exigences liées » du benchmark ; relecture Capella | 100 % | 100 % sur les 6 cas | validé |
| EF-05 justesse des liens | F1 liens sur `aida_liens` face à la référence d'équipe (17 exigences notées) | ≥ 0,90 | **0,94** (5/5, 06/10) | validé |
| EF-05 liens sur SA générée | F1 liens sur AIDA S2 bout en bout | pas de seuil | 0,29 (de 0,15 à 0,56 selon le run) | non concluant |
| EF-06 contraintes | tests unitaires export + relecture `relire()` | CTR exportées avec éléments contraints | tests verts | validé |
| EF-07 accord humain | revue du graphe + tests (accord scripté refusé en `--en-place`, question « oui ? » non prise pour un accord) | aucun chemin sans accord | tests verts ; démontré en direct | validé |
| EF-08 copie, sauvegarde | tests : hash du modèle d'origine ; sauvegarde avant import direct ; refus sur `cas/` | origine inchangée | tests verts ; import direct validé sur le modèle vide et IFE | validé |
| EF-09 réouverture dans Capella | validation `capellac` (règles Capella 7.0.1) sur Drone S2 codestral, 5 runs | 0 erreur | **5/5, 0 erreur** (70 à 78 avertissements) le 15/10 ; 0/3 le matin avant correction DCOM_20 | validé |
| EF-09 ouverture manuelle | grille de 10 points (`docs/verification_capella.md`) avec captures | 10/10 | 10/10 sur la copie du faux LLM (07/10) ; copie codestral à refaire | en cours |
| EF-10 pas de LA/PA | `python -m sf5.verification` sur chaque copie | 0 élément ajouté | OK sur toutes les copies vérifiées | validé |
| EF-11 spécification | tests de l'agent documentaire (LLM en échec : document sans prose) | .md et .docx toujours produits | tests verts | validé |
| EF-12 correction bornée | journal du benchmark (colonne corrections) | ≤ 3 par cycle | 0 à 3 ; 0 ou 1 sur Drone S2 (15/10) | validé |
| EF-13 schémas | tests `test_diagrammes` (disposition, SVG, PNG, section 4.3 de la spécification) | schémas présents dans `.md` et `.docx` | tests verts | validé |
| EF-14 diagrammes natifs | ouverture de la copie dans Capella sous Windows, 8 points (`verification_capella.md` §6) | 8/8, 0 erreur | relus par capellambse seulement ; désactivés par défaut | **à faire** (25/11) |
| ENF-01 durée | chronométrage, Drone S2 codestral jusqu'à `capellac` | < 3 min | 79 à 122 s (15/10) | validé |
| ENF-02 coût | consommation enregistrée par appel (`consommation.json`) | 0 € | 0 € (offre gratuite) ; 3 à 5 appels par run | validé |
| ENF-03 flux sortants | contrôle réseau prévu ; revue du 29/09 | 0 requête hors LLM | Google Fonts retiré ; aucun comptage réseau archivé | preuve à compléter (relecture 11/12) |
| ENF-04 confidentialité | revue des cas de `cas/definitions/` et de leurs licences (`cas/references/LICENCE-*`) | 100 % des cas envoyés au LLM sont publics | IFE (Capella), AIDA (CC BY-SA), drone de l'équipe | validé |
| ENF-05 Capella + Requirements | ouverture dans Capella 7.0.1 + Requirements VP 0.14.0 | pas de viewpoint manquant | OK (07/10) | validé |
| ENF-06 démo hors ligne | démo faux LLM jusqu'à `capellac` | 0 erreur | 0 erreur (15/10) | validé |
| ENF-07 reprise | tests `--differer` / `--reprendre` | aucun appel LLM à la reprise | tests verts | validé |
| ENF-08 installation par un tiers | personne hors équipe, poste Windows vierge, chronomètre, sans aide, avec `docs/fiche_prise_en_main.pdf` | < 30 min | CI sur machines vierges ; lanceurs testés sous Linux seulement | **à faire** (18/11) |
| ENF-09 plateformes | CI Python 3.11, 3.12, 3.13 Ubuntu + 3.12 Windows | tests verts | 406 tests verts ; `capellac` testé sous Windows seulement | validé |
| ENF-10 quota | tests `test_quota` (en-têtes simulés) ; appel réel `sf8.diagnostic --appel codestral` | limite lue, alerte à 80 % | tests verts ; noms des en-têtes Mistral non vérifiés | en cours (11/11) |

Contrôle continu (au 04/11) : CI GitHub (ruff, 406 tests sans réseau, démos S1, S2, S3 avec le faux LLM).

## Priorités jusqu'à décembre (exigences les plus risquées d'abord)

1. ENF-08 : installation par un tiers sous Windows et sur Mac avec la fiche de prise en main, temps noté (critère 4, seul critère non prouvé).
2. EF-14 : diagrammes Capella natifs ouverts dans le vrai Capella (`docs/verification_capella.md` section 6) avant de les activer (25/11).
3. EF-09 : grille d'ouverture manuelle sur une copie produite par codestral.
4. EF-01 et EF-05 en bout de chaîne : fixer un seuil réaliste de F1 fonctions et liens sur AIDA S2 et l'améliorer.
5. EF-03 : réduire les modifications d'éléments importés en S3 (`ELEMENT_IMPORTE_MODIFIE`, 25 sur 5 runs IFE S3).

**Suite (mise à jour du 11/12, détail dans le 310).** ENF-08 : toujours non testée par un tiers. EF-14 : partielle,
7 points sur 8 (D5 en échec en thème sombre, 30/11). EF-09 : partielle avec le LLM par défaut depuis le 29/11
(gemini-lite), à remesurer sur 5 runs. ENF-10 : partielle.
