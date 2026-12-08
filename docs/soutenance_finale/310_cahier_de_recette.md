---
titre: Cahier de recette et matrice de conformité
numero: 310
date: 08/12/2026
---

Exigences du document 204 (phase 2), **toutes reprises**, plus deux exigences ajoutées depuis (périmètre modifié).
Priorité : **D** indispensable, **S** souhaitable. Statut : **Satisfaite**, **Partielle**, **Non satisfaite**,
**Non testée**. LLM : gemini-lite (29/11) sauf mention ; codestral = séries du 06/10 et du 15/10, avant la fin de
l'offre gratuite Mistral. Preuves dans le dépôt, chemins relatifs.

## Exigences fonctionnelles

| ID | Exigence (abrégée) | Prio. | Critère d'acceptation | Méthode | Résultat obtenu | Statut | Preuve |
|---|---|---|---|---|---|---|---|
| EF-01 | SA depuis des exigences (S2) | D | 5/5 runs atteignent la validation, drone S2 et AIDA S2 | benchmark 5 runs | AIDA S2 5/5, drone 1/1 (gemini-lite) ; 5/5 et 5/5 (codestral) | Satisfaite | `docs/benchmark_sans_mistral.md`, `docs/benchmark_2026-10-06/` |
| EF-02 | SA depuis une consigne (S1) | S | 5/5 sur IFE S1 et AIDA S1 | benchmark | 5/5 et 5/5 (codestral) ; 2/2 et 2/2 (gemini-lite) | Satisfaite | idem |
| EF-03 | Compléter un modèle (S3) sans supprimer d'élément importé | S | 0 `ELEMENT_IMPORTE_SUPPRIME` ; 0 erreur Capella nouvelle | benchmark IFE S3, `capellac` | 0 supprimé ; 0 erreur nouvelle (07/10) ; modifications signalées, non appliquées | Satisfaite | `sf3/controles.py`, `tests/test_sf3.py` |
| EF-04 | Chaque exigence reliée à une fonction source | D | 100 % des exigences exportées liées | colonne « exigences liées », contrôle bloquant | 100 % sur tous les cas | Satisfaite | `benchmark/graphe.py`, `tests/test_sf3.py` |
| EF-05 | Liens exigence-fonction justes | D | F1 liens ≥ 0,90 sur `aida_liens` (17 exigences notées) | comparateur, 5 runs | 0,92 (gemini-lite) ; 0,94 (codestral) | Satisfaite | `cas/references/aida_s2_liens.json` |
| EF-06 | Exigences non fonctionnelles en Constraints allouées | S | 100 % des CTR avec un élément contraint | tests export + `relire()` | tests verts | Satisfaite | `tests/test_sf5.py` |
| EF-07 | Aucune écriture sans accord explicite | D | aucun chemin du graphe vers l'export sans accord | revue du graphe, tests, démo | tests verts ; « oui ? » jamais pris pour un accord ; accord scripté refusé en import direct | Satisfaite | `orchestration/graphe.py`, `tests/test_orchestration.py` |
| EF-08 | Copie par défaut, sauvegarde avant import direct | D | original identique octet pour octet ; sauvegarde présente | tests (empreinte du modèle) | tests verts ; import direct validé sur le modèle vide et IFE | Satisfaite | `tests/test_sf5.py` |
| EF-09 | Modèle rouvert sans erreur dans Capella | D | 0 erreur nouvelle `capellac`, 5 runs | validation `capellac` (Capella 7.0.1) | codestral drone S2 : 5/5 (15/10). gemini-lite AIDA S2 : 1er run refusé (boucle, DCOM_23), 2e après correctif : 0 erreur | Partielle | `docs/benchmark_sans_mistral.md` |
| EF-10 | Aucun élément LA ou PA | D | 0 élément ajouté hors SA | `python -m sf5.verification` | 0 sur toutes les copies vérifiées | Satisfaite | `sf5/verification.py` |
| EF-11 | Spécification depuis l'état approuvé, exigences mot pour mot | D | `.md` et `.docx` produits même si le LLM échoue | tests de l'agent documentaire | tests verts | Satisfaite | `tests/test_documentaire.py` |
| EF-12 | Correction automatique bornée | D | ≤ 3 tours de correction par cycle | journal du benchmark | 0 à 3 (moyenne 0,6 sur AIDA S2) | Satisfaite | `docs/benchmark_sans_mistral.md` |
| EF-13 | Schémas de la SA dans la spécification | S | 1 schéma d'architecture + 1 par chaîne, `.md` et `.docx` | tests | tests verts ; présents dans les 3 démos | Satisfaite | `tests/test_diagrammes.py` |
| EF-14 | Diagrammes natifs [SAB] et [SDFB] dans la copie | S | 8/8 points dans Capella 7.0 | recette manuelle Windows | 7/8 (D4 OK le 29/11) ; D5 KO en thème sombre | Partielle | `docs/verification_capella.md` §6 |

## Exigences non fonctionnelles

| ID | Exigence (abrégée) | Prio. | Critère d'acceptation | Méthode | Résultat obtenu | Statut | Preuve |
|---|---|---|---|---|---|---|---|
| ENF-01 | Durée d'un run S2 | D | < 3 min hors décision humaine | chronométrage | 79 à 122 s jusqu'à `capellac` (codestral) ; 52 s jusqu'à l'export dans Docker (gemini-lite, 03/12) | Satisfaite | `docker/README.md` |
| ENF-02 | Coût | D | 0 € de LLM ; budget ≤ 200 € | consommation par appel | 0 € (offre gratuite Gemini) ; 13 000 à 68 000 tokens par run | Satisfaite | `consommation.json` de chaque run |
| ENF-03 | Aucun flux sortant hors LLM | D | 0 autre requête réseau | navigateur instrumenté (29/09) | 0 ; exceptions déclarées : dictée (Mistral, optionnelle), WebView2 à l'installation Windows | Satisfaite | `docs/audit_2026-09-29.md` |
| ENF-04 | Seulement des cas publics envoyés au LLM | D | 100 % des cas publics | revue des cas et licences | IFE, AIDA (CC BY-SA), drone de l'équipe | Satisfaite | `cas/references/LICENCE-*` |
| ENF-05 | Compatible Capella 7.0 + Requirements | D | pas de viewpoint manquant | ouverture dans Capella 7.0.1 + Requirements 0.14 | OK (07/10, recette du 21/11) | Satisfaite | `docs/verification_capella.md` |
| ENF-06 | Démontrable sans réseau | D | démo complète sans clé, 0 erreur Capella | faux LLM jusqu'à `capellac` | 0 erreur (15/10) ; 3 scénarios dans la V2 et Docker (03/12) | Satisfaite | `tests/test_studio_serveur.py` |
| ENF-07 | Reprise sans perte | S | reprise sans nouvel appel au LLM | tests | tests verts | Satisfaite | `tests/test_orchestration.py` |
| ENF-08 | Installation par un tiers hors ECE | D | une commande, < 30 min, sans aide | tiers chronométré, fiche `docs/installation_tiers.md` | pas encore fait ; CI sur machines vierges et recette Windows de l'équipe | Non testée | `.github/workflows/installation.yml` |
| ENF-09 | Poste standard | D | Python 3.11 à 3.13, sans GPU | CI (Ubuntu 3.11 à 3.13, Windows 3.12) | 619 tests verts et 1 ignoré hors Windows (Linux, 05/12) ; aucun GPU | Satisfaite | `.github/workflows/tests.yml` |
| ENF-10 | Alerte avant blocage du quota | S | limite affichée, alertes 80 % et 95 % | tests (en-têtes simulés) | tests verts ; Gemini n'envoie aucun en-tête : alerte sur limite saisie seulement | Partielle | `tests/test_quota.py` |
| ENF-11 *(ajoutée)* | Application clé en main, sans Python ni clé pour la démo | S | installation en 3 actions ; démo sans clé jusqu'aux livrables | workflow Windows (installe et rejoue la démo), essai Mac ARM | Windows : vérifié en CI ; Mac ARM : poste de Hugo ; paquets non signés | Partielle | `V2/README.md`, `studio/README.md` |
| ENF-12 *(ajoutée)* | Web app sans installation poste, LLM interne imposé | S | conteneur sain ; 401 sans identifiants ; analyse réelle exportée | essai Docker du 03/12 | `healthy`, 401, S2 réel exporté en 52 s ; non essayé chez Thales | Satisfaite | `docker/README.md` |

## Taux de conformité

| Périmètre | Satisfaites | Partielles | Non testées |
|---|---|---|---|
| Initial, 24 exigences | 20 (83 %) | 3 (EF-09, EF-14, ENF-10) | 1 (ENF-08) |
| Initial, 17 indispensables | 15 (88 %) | 1 (EF-09) | 1 (ENF-08) |
| Modifié, 26 exigences | 21 (81 %) | 4 | 1 |

**Écarts.** EF-09 : cause avérée, échanges en boucle non corrigés par le LLM en 4 tours (message SF3 trop vague) ;
message corrigé le 29/11, un seul run depuis : à remesurer sur 5 runs. EF-14 : couleur des libellés choisie pour le
thème clair ; conséquence : diagrammes activés dans la V2 seulement, avec cette réserve ; schémas aussi livrés en images. ENF-10 : Gemini ne publie pas ses
quotas dans les réponses. ENF-08 : faute de temps d'un testeur extérieur ; c'est le premier essai à faire.
