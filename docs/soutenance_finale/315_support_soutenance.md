---
titre: Support de soutenance finale
numero: 315
date: 04/12/2026
---

## Agentic MBSE

L'analyse système ARCADIA proposée par des agents LLM, décidée par l'ingénieur

**L'IA propose, le code vérifie, l'ingénieur décide, Capella juge.**

PFE ECE Paris 2026 · sujet Thales · soutenance finale du 16/12/2026

Mathis Leitao · Hugo Bassaget · Simon Gallais · Gautier Deplanque · Oscar Schwartz · Nicolas Cottez

---slide---

## Problème, engagements, périmètre livré

- **Besoin** : l'analyse système (couche SA d'ARCADIA), ses exigences et sa spécification prennent des heures d'expert.
- **Périmètre** : couche SA seule ; entrées S1 consigne, S2 exigences, S3 modèle SA ; Capella 7.0 ; cas publics.

| Critère de réussite (soutenance 1) | État au 03/12 |
|---|---|
| 1. Modèle rouvert sans erreur dans Capella | tenu (0 erreur nouvelle `capellac`) |
| 2. Chaque exigence reliée à sa fonction source | tenu (100 %, contrôle bloquant) |
| 3. Aucune écriture sans accord humain | tenu (par construction, testé) |
| 4. Installation reproduite par un tiers | **non prouvé** |

Services : SF1 à SF4, SF6, SF7 **livrés** ; SF5 et SF8 **partiellement** (diagrammes natifs illisibles en thème sombre ; essai par un tiers à faire).

---slide---

## Architecture effectivement construite

![Architecture finale](architecture_finale.png)

---slide---

## Ce que l'équipe a construit, et ce qui vient de tiers

| Construit par l'équipe | Problème résolu | Preuve |
|---|---|---|
| Graphe LangGraph avec pause humaine et correction bornée | aucun agent ne peut exporter sans accord | tests, démo |
| Réparation de forme et contrôles SF3 (niveaux 1 et 2) | sorties de LLM inutilisables telles quelles | 17/17 runs validés |
| Export capellambse sur copie, 4 contournements, règles Capella | capellambse 0.8 écrivait du LA dans la SA | 0 erreur `capellac` |
| Validation par le vrai Capella en ligne de commande | nos contrôles ignoraient 4 règles | DCOM_20 : 0/3 puis 5/5 |
| Benchmark et comparateur F1 (5 runs + témoin) | conclusions fausses sur du bruit | méthode depuis le 06/10 |
| Génération pas à pas (option) | l'ingénieur corrige la SA avant que les exigences s'y appuient | tests, démo |
| Interface, application de bureau, web app Docker | utilisable sans terminal, ni Python, ni LLM public | installeurs, conteneur |

**Tiers, utilisés tels quels** : LLM (Gemini, Mistral), Capella 7.0.1 + Requirements, capellambse, LangGraph. Code écrit avec un assistant de programmation, relu par PR.

---slide---

## Démonstration

| # | Scénario | Statut |
|---|---|---|
| D1 | 5 exigences de drone : proposition, accord, export, validation et ouverture dans Capella | réel |
| D2 | Refus commenté, nouvelle proposition ; rien d'écrit avant l'accord | réel |
| D3 | Anomalies SF3, réparation, correction ciblée ; règle Capella révélée | réel + extrait |
| D4 | Projet Capella déposé (S3) : éléments importés conservés | réel |
| D5 | Sans clé ni réseau : S1, S2, S3 jusqu'aux livrables | préenregistré |
| D6 | Web app Docker : identifiants, LLM interne imposé | réel |
| D7 | Mesure en direct : durée et tokens de D1 | réel |
| D8 | Vos exigences, votre document | réel |

---slide---

## Résultats mesurés face aux objectifs

| Indicateur | Objectif (fixé le 04/11) | Mesuré (gemini-lite, 29/11) |
|---|---|---|
| I1 Runs menés jusqu'à la validation | 100 % | 17/17 |
| I2 Analyses acceptées par Capella | 100 % sur 5 runs | codestral 5/5 ; gemini-lite 1/2 (corrigé, à remesurer) |
| I3 F1 des liens exigence-fonction | ≥ 0,90 | 0,92 |
| I4 F1 des fonctions de la SA générée | aucun seuil fixé | 0,58 |
| I5 Durée d'une analyse S2 | < 180 s | 52 à 122 s |
| I6 Coût LLM | 0 € | 0 € ; 13 000 à 68 000 tokens |
| I7 Installation par un tiers | < 30 min | non mesuré |

Méthode : 5 runs par mesure et un témoin, depuis qu'une série de 3 nous a trompés (06/10).

---slide---

## Conformité et écarts

- **88 %** des exigences indispensables satisfaites (15 sur 17) ; **83 %** du périmètre initial (20 sur 24).
- **EF-09, partielle** : avec le nouveau LLM, 2 échanges en boucle non corrigés, refusés par Capella. Cause : message SF3 trop vague. Corrigé le 29/11 ; un seul run depuis.
- **ENF-08, non testée** : aucun tiers n'a encore installé seul. Recette de l'équipe sous Windows : 6 défauts bloquants trouvés et corrigés.
- **EF-14, partielle** : diagrammes natifs à 7 points sur 8 ; illisibles en thème sombre : activés dans la V2 seulement.
- **Périmètre ajouté** : application clé en main (partielle : non signée) ; web app Docker (satisfaite hors Thales).

Matrice complète, preuve par exigence : document 310.

---slide---

## Remplacer un composant : le LLM, le 29/11

- **Événement** : l'offre gratuite Mistral ferme ; codestral répond 402.
- **Touché** : une ligne de configuration. Graphe, prompts, contrôles, export inchangés : tous les LLM passent par la même interface (API compatible OpenAI, JSON validé par `EtatSRD`).
- **Vérifié** : 17 runs sur 6 cas (au moins équivalent à codestral, 2 à 6 fois moins de tokens), puis une analyse jusqu'à Capella, qui a révélé un défaut corrigé dans SF3.
- **Réutilisé** pour Thales : le LLM interne se branche par 3 variables d'environnement du conteneur.

---slide---

## Limites assumées et risques ouverts

- La SA générée seule reste une **proposition à relire** (F1 fonctions 0,58) : d'où la validation humaine obligatoire.
- Modèle gratuit retirable sans préavis ; aucun quota publié par Gemini.
- En S3, les modifications d'éléments importés sont refusées, même voulues.
- Import automatique dans Capella : Windows et Mac ARM seulement ; pas dans Docker.
- Web app : historique commun à tous les utilisateurs (pilote d'équipe).
- Données Thales : seulement avec le LLM interne (Docker) ou local.

---slide---

## Transmission et retour d'expérience

- **Un moteur, plusieurs accès** : application clé en main (démo sans clé), Docker sur le poste ou en web app serveur, sources (620 tests).
- **Kit** : README, document 313, `CLAUDE.md` (état et preuve de chaque décision), procédures de recette.
- **Priorités pour un repreneur** : essai par un tiers ; remesurer Capella sur 5 runs ; seuil de qualité avec Thales.
- **RETEX** : mesurer avant de conclure (le bruit nous a trompés) ; Capella est le seul juge fiable de ses règles ; le LLM se remplace, les contrôles restent ; un tiers trouve des défauts que l'équipe ne voit pas (6 bloquants en recette Windows).
