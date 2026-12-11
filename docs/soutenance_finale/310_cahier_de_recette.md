---
titre: Cahier de recette et matrice de conformité
numero: 310
date: 11/12/2026
---

Les 24 exigences initiales du document 204 sont conservées ; ENF-11/12 sont des ajouts. **D** : indispensable ; **S** : souhaitable. Cette relecture qualifie prudemment la configuration **V2 / gemini-lite** à partir des preuves disponibles, sans nouvelle campagne d'essais. Une preuve historique seule ne qualifie pas un comportement dépendant du LLM actuel.

**Satisfaite** : critère couvert par les preuves citées ; **Partielle** : couverture incomplète ou transposition à la V2 restant à vérifier ; **Non testée** : aucun essai adéquat documenté. Les mesures Gemini sont des synthèses déclarées du 29/11 (PR 59) ; les CSV bruts ne sont pas dans le dépôt. Codestral : campagnes d'octobre, sur un autre code. « Tests verts » désigne les résultats historiques rapportés, pas une exécution du 11/12.

## Exigences fonctionnelles

| ID | Exigence (abrégée) | Prio. | Critère d'acceptation | Méthode | Résultat obtenu | Statut | Preuve |
|---|---|---|---|---|---|---|---|
| EF-01 | SA depuis des exigences (S2) | D | 5/5 runs atteignent la validation, drone S2 et AIDA S2 | benchmark 5 runs | AIDA S2 5/5, drone 1/1 (gemini-lite) ; 5/5 et 5/5 (codestral) | Partielle | `docs/benchmark_sans_mistral.md`, `docs/benchmark_2026-10-06/` |
| EF-02 | SA depuis une consigne (S1) | S | 5/5 sur IFE S1 et AIDA S1 | benchmark | 5/5 et 5/5 (codestral) ; 2/2 et 2/2 (gemini-lite) | Partielle | idem |
| EF-03 | Compléter un modèle (S3) sans supprimer d'élément importé | S | 0 `ELEMENT_IMPORTE_SUPPRIME` ; 0 erreur Capella nouvelle | benchmark IFE S3, `capellac` | Conservation contrôlée ; 0 erreur nouvelle Capella le 07/10 (historique). Validation native du S3 Gemini non documentée | Partielle | `sf3/controles.py`, `tests/test_sf3.py` |
| EF-04 | Chaque exigence reliée à une fonction source | D | 100 % des exigences exportées liées | colonne « exigences liées », contrôle de traçabilité non bloquant | 100 % (codestral, 30 essais). Gemini : couverture brute à récupérer ; ne prouve pas la justesse | Partielle | `benchmark/graphe.py`, `tests/test_sf3.py` |
| EF-05 | Liens exigence-fonction justes | D | F1 liens ≥ 0,90 sur `aida_liens` (17 exigences, 21 liens notés) | comparateur, moyenne de 5 runs | 0,92 (gemini-lite) ; 0,94 (codestral) | Satisfaite | `cas/references/aida_s2_liens.json`, `docs/benchmark_sans_mistral.md` |
| EF-06 | Exigences non fonctionnelles en Constraints allouées | S | 100 % des CTR avec un élément contraint | tests export + `relire()` | tests verts | Satisfaite | `tests/test_sf5.py` |
| EF-07 | Aucune écriture sans accord explicite | D | aucun chemin du graphe vers l'export sans accord | revue du graphe, tests, démo | Interface : accord explicite ; scripts de démo autorisés sur copies ; accord scripté refusé en import direct | Satisfaite | `orchestration/graphe.py`, `tests/test_orchestration.py` |
| EF-08 | Copie par défaut, sauvegarde avant import direct | D | original identique octet pour octet ; sauvegarde présente | tests (empreinte du modèle) | tests verts ; import direct validé sur le modèle vide et IFE | Satisfaite | `tests/test_sf5.py` |
| EF-09 | Modèle rouvert sans erreur dans Capella | D | 0 erreur nouvelle `capellac`, 5 runs | validation `capellac` (Capella 7.0.1) | codestral drone S2 : 5/5 (15/10). gemini-lite AIDA S2 : échec avant correctif ; 1 réussite après (0 erreur). Pas de série homogène de 5 | Partielle | `docs/benchmark_sans_mistral.md` |
| EF-10 | Aucun élément LA ou PA | D | 0 élément ajouté hors SA | `python -m sf5.verification` | 0 sur toutes les copies vérifiées | Satisfaite | `sf5/verification.py` |
| EF-11 | Spécification depuis l'état approuvé, exigences mot pour mot | D | `.md` et `.docx` produits même si le LLM échoue | tests de l'agent documentaire | tests verts | Satisfaite | `tests/test_documentaire.py` |
| EF-12 | Correction automatique bornée | D | ≤ 3 tours de correction par cycle | journal du benchmark | 0 à 3 (moyenne 0,6 sur AIDA S2) | Satisfaite | `docs/benchmark_sans_mistral.md` |
| EF-13 | Schémas de la SA dans la spécification | S | 1 schéma d'architecture + 1 par chaîne, `.md` et `.docx` | tests | tests verts ; présents dans les 3 démos | Satisfaite | `tests/test_diagrammes.py` |
| EF-14 | Diagrammes natifs [SAB] et [SDFB] dans la copie | S | 8/8 points dans Capella 7.0 | recette manuelle Windows | 7/8 cumulés sur deux versions ; D4 revu sur drone le 29/11, D6 non revérifié ; D5 KO en thème sombre | Partielle | `docs/verification_capella.md` §6 |

## Exigences non fonctionnelles

| ID | Exigence (abrégée) | Prio. | Critère d'acceptation | Méthode | Résultat obtenu | Statut | Preuve |
|---|---|---|---|---|---|---|---|
| ENF-01 | Durée d'un run S2 | D | < 3 min hors décision humaine | chronométrage | 79 à 122 s jusqu'à `capellac` (codestral) ; 52 s jusqu'à l'export dans Docker (gemini-lite, 03/12) | Partielle | `docs/demo_soutenance.md`, `docker/README.md` |
| ENF-02 | Coût | D | 0 € de LLM ; budget ≤ 200 € | consommation par appel | 0 € de LLM déclaré sur les essais gratuits du 29/11 ; 6 600 à 68 300 tokens moyens selon le cas | Satisfaite | `docs/benchmark_sans_mistral.md` (synthèse ; bruts à récupérer) |
| ENF-03 | Aucun flux sortant hors LLM | D | 0 autre requête réseau | revue Streamlit (29/09) | Google Fonts retiré, statistiques désactivées ; aucun comptage réseau archivé. Mesure V2 à réaliser ; dictée et WebView2 distincts | Partielle | `docs/audit_2026-09-29.md` |
| ENF-04 | Seulement des cas publics envoyés au LLM | D | 100 % des cas publics | revue des cas et licences | IFE, AIDA (CC BY-SA), drone de l'équipe | Satisfaite | `cas/references/LICENCE-*` |
| ENF-05 | Compatible Capella 7.0 + Requirements | D | pas de viewpoint manquant | ouverture dans Capella 7.0.1 + Requirements 0.14 | OK (07/10, recette du 21/11) | Satisfaite | `docs/verification_capella.md` |
| ENF-06 | Démontrable sans réseau | D | démo complète sans clé, 0 erreur Capella | faux LLM jusqu'à `capellac` | 0 erreur (15/10) ; 3 scénarios dans la V2 et Docker (03/12) | Satisfaite | `tests/test_studio_serveur.py` |
| ENF-07 | Reprise sans perte | S | reprise sans nouvel appel au LLM | tests | tests verts | Satisfaite | `tests/test_orchestration.py` |
| ENF-08 | Installation par un tiers hors ECE | D | `installer.ps1` / `installer.sh`, < 30 min, sans aide | tiers chronométré, fiche `docs/installation_tiers.md` | pas encore fait ; CI sur machines vierges et recette Windows de l'équipe | Non testée | `.github/workflows/installation.yml` |
| ENF-09 | Poste standard | D | Python 3.11 à 3.13, sans GPU | CI (Ubuntu 3.11 à 3.13, Windows 3.12) | 619 réussites + 1 ignoré rapportés sous Linux le 05/12 ; matrice CI configurée, sans GPU | Satisfaite | `.github/workflows/tests.yml` |
| ENF-10 | Alerte avant blocage du quota | S | limite affichée, alertes 80 % et 95 % | tests (en-têtes simulés) | tests verts ; Réponses Gemini observées sans en-tête : limite saisie seulement | Partielle | `tests/test_quota.py` |
| ENF-11 *(ajoutée)* | Application clé en main, sans Python ni clé pour la démo | S | installation en 3 actions ; démo sans clé jusqu'aux livrables | workflow Windows (installe et rejoue la démo), essai Mac ARM | Windows : workflow prévu ; essais équipe Mac ARM. Parcours en 3 actions par un tiers non mesuré ; paquets non signés | Partielle | `V2/README.md`, `studio/README.md` |
| ENF-12 *(ajoutée)* | Web app sans installation poste, LLM interne imposé | S | conteneur sain ; 401 sans identifiants ; analyse réelle exportée | essais Docker des 03–04/12 | `healthy`, 401, S2 réel exporté en 52 s ; non essayé chez Thales | Satisfaite | `docker/README.md` |

## Taux de couverture des critères par les preuves disponibles

| Périmètre | Satisfaites | Partielles | Non testées |
|---|---|---|---|
| Initial, 24 exigences | 14 (58,3 %) | 9 | 1 (ENF-08) |
| Initial, 17 indispensables | 11 (64,7 %) | 5 (EF-01, EF-04, EF-09, ENF-01, ENF-03) | 1 (ENF-08) |
| Modifié, 26 exigences | 15 (57,7 %) | 10 | 1 |

**Interprétation.** Ces taux portent sur la preuve du respect des critères, pas sur un taux de fonctions qui marchent. Le précédent bilan (20/24) mélangeait les qualifications historiques et actuelles. La baisse résulte de la relecture documentaire, sans nouvel échec mesuré : EF-01/02 (effectifs Gemini incomplets), EF-04 (couverture Gemini non archivée), EF-03 (Capella S3 actuel), ENF-01 (52 s ne comprend pas Capella) et ENF-03 (audit réseau V2 non documenté) deviennent partiels.

## Écarts et validations à terminer

**Points conservés du plan 205.** Qualité SA et liens bout en bout : pas de seuil métier (I4). Ouverture manuelle : grille 10/10 sur la copie du faux LLM le 07/10 ; grille complète sur la copie du LLM actuel à refaire. Les notes donnent 61 ou 67 avertissements pour AIDA S2 : récupérer le journal original avant de retenir un nombre. La présence d'un accord n'efface pas les anomalies de traçabilité (`EXIGENCE_ORPHELINE`, `BOUCLE`) : elles ne bloquent pas toutes l'export, et Capella peut ensuite refuser la copie.

- **EF-01/02/03/09** : compléter les effectifs par cas et la validation native sur le même code/LLM ; conserver le commit, le modèle, les CSV et les rapports Capella. Pour DCOM_23, le run réussi après correctif ne contenait aucune boucle : il ne prouve pas l'efficacité du nouveau message sur ce défaut.
- **ENF-01/03** : mesurer jusqu'à la validation Capella, hors décision humaine ; instrumenter le chargement de la V2 et distinguer installation, dictée optionnelle et analyse.
- **EF-14 / ENF-10** : refaire les 8 points des diagrammes dans les deux thèmes ; les alertes Gemini reposent sur une limite saisie, faute d'en-têtes dans les réponses observées.
- **ENF-08/11** : tester les scripts pour ENF-08 ; tester la V2 séparément avec le protocole du 313 (ENF-11) ; recueillir durée, aide reçue, blocages et rapport d'usage. La CI et l'essai de l'équipe ne remplissent pas le critère 4.

Les preuves historiques restent utiles et sont conservées. Aucune absence de preuve n'est présentée comme un échec du logiciel ; aucune case n'est validée par une simple absence d'anomalie connue.
