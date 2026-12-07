---
titre: Architecture fonctionnelle finale
numero: 101
date: 04/12/2026
---

**Problème (Thales).** Produire à la main l'analyse système ARCADIA d'un sujet (couche SA : capacités, fonctions,
échanges, chaînes, allocation), ses exigences et sa spécification prend plusieurs heures d'expert. **Solution livrée :**
une chaîne d'agents LLM propose la SA, les exigences reliées à leur fonction source et la spécification ; le code
contrôle et répare ; l'ingénieur relit et décide ; seul un accord écrit le modèle, dans une copie qu'il rouvre dans
Capella. Fil conducteur : *l'IA propose, le code vérifie, l'ingénieur décide, Capella juge.*

**Périmètre** (cadrage du tuteur du 28/09) : couche SA uniquement (jamais LA ni PA) ; trois scénarios d'entrée,
S1 consigne seule, S2 exigences seules (priorité), S3 modèle SA seul ; Capella 7.0 ; données publiques seulement
(IFE, AIDA, drone de l'équipe).

## Services fonctionnels : engagement initial et état réel au 03/12

| SF | Service (engagement de la phase 1) | Resp. / testeur | État réel | Preuve, et ce qui manque |
|---|---|---|---|---|
| SF1 | Importer et qualifier les entrées (S1, S2, S3) | Mathis / Hugo | **Livré** | Consigne, exigences tapées ou dictées, PDF, Word, projet Capella déposé (zip ou `.aird`) ; démo des 3 scénarios |
| SF2 | Proposer fonctions et exigences (agents SA et Exigences) | Hugo / Simon | **Livré** | 17 runs sur 17 jusqu'à la validation (gemini-lite, 29/11) ; liens justes (F1 0,92) ; qualité de la SA seule moyenne (F1 fonctions 0,58 sur AIDA S2) |
| SF3 | Contrôler liens et incohérences | Simon / Gautier | **Livré** | Niveaux 1 (structure, bloquant) et 2 (traçabilité) automatiques, réparation de forme ; le niveau 3 (sens métier) reste une revue humaine, par choix |
| SF4 | Faire valider les changements (pause humaine) | Gautier / Oscar | **Livré** | Aucun export sans accord ; refus commenté renvoyé aux agents ; reprise d'une analyse sans rappeler le LLM |
| SF5 | Exporter modèle et spécification | Oscar / Nicolas | **Partiellement livré** | Copie Capella, spécification `.md` et `.docx`, schémas, validation par `capellac`. Réserve : diagrammes Capella natifs activés dans la V2 seulement (04/12), libellés peu lisibles en thème sombre (point D5) ; import automatique testé sous Windows et Mac ARM seulement |
| SF6 | Orchestrer et journaliser (LangGraph) | Nicolas / Mathis | **Livré** | Graphe déterministe, correction bornée (3 tours), journal de chaque étape |
| SF7 | Configurer le LLM et suivre le budget | Mathis / Oscar | **Livré** | 7 plateformes au choix, consommation par appel, alerte de quota ; LLM par défaut gemini-lite depuis le 29/11 (fin de l'offre gratuite Mistral) |
| SF8 | Installer et exécuter hors ECE | Simon / Nicolas | **Partiellement livré** | Installation en une commande, lanceurs double-clic, application de bureau avec Capella inclus, web app Docker. Manque : installation chronométrée par une personne hors équipe (critère 4) |

**Externes (fournis par un tiers, utilisés tels quels) :** le LLM (Gemini, Mistral, ou LLM interne compatible
OpenAI), Capella 7.0.1 et son add-on Requirements, la bibliothèque `capellambse` 0.8 (écriture du modèle), LangGraph.

## Services ajoutés en cours de projet

| Ajout | Rattaché à | Pourquoi | État |
|---|---|---|---|
| Validation par le vrai Capella (`capellac`) après l'export | SF5 | Nos contrôles ne connaissent pas toutes les règles de Capella (4 règles découvertes le 29/09) | Livré |
| Agent documentaire (spécification rédigée) | SF5 | Livrable « spécification système » du sujet | Livré |
| Réparation de forme sans LLM | SF3 | Tous les échecs du benchmark du 06/10 étaient des écarts de forme corrigeables | Livré |
| Interface en conversation, historique, commandes `/sa` `/exigences` | SF4 | Retours du mentor (16/10) : utilisable sans terminal, agents paramétrables | Livré |
| Application de bureau V2, sans Python à installer (Hugo) | SF8 | Demande d'une installation « clé en main » | Livré (paquets de test non signés) |
| Mode démo sans clé sur les 3 scénarios | SF8 | Le professeur doit pouvoir essayer sans clé API | Livré (03/12) |
| Web app Docker, LLM interne imposé | SF8 | Déploiement Thales : rien à installer sur les postes, aucun texte vers un LLM public | Livré, testé hors Thales (03/12) |
| Génération pas à pas : analyse système validée avant les exigences (Oscar) | SF4 | L'ingénieur corrige la SA avant que les exigences s'y appuient | Livré (05/12, pas dans la release du 05/12) |
| Rapport d'usage anonyme et questionnaire | SF7 | Recueillir des données d'usage réelles du tuteur | Livré ; retours du tuteur attendus avant le 07/12 |

## Critères de réussite de la soutenance 1

| Critère | État au 03/12 |
|---|---|
| 1. Modèle SA rouvert sans erreur dans Capella | Tenu : 0 erreur nouvelle à la validation `capellac` (drone S2, 5 runs sur 5 ; AIDA S2, run du 29/11) |
| 2. Chaque exigence reliée à sa fonction source | Tenu : 100 % des exigences exportées liées (contrôle bloquant) |
| 3. Aucune écriture dans le modèle sans accord humain | Tenu : par construction (graphe), et testé |
| 4. Installation reproduite hors ECE par un tiers | **Non prouvé** : installeurs testés en CI et par l'équipe, pas encore par une personne extérieure |
