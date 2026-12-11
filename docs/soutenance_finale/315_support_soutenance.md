---
titre: Support de soutenance finale
numero: 315
date: 11/12/2026
---

## Agentic MBSE

Une proposition d'analyse système, une décision d'ingénieur.

**L'IA propose · le code contrôle · l'ingénieur décide**

PFE ECE Paris · sujet Thales · 16 décembre 2026

Mathis Leitao · Hugo Bassaget · Simon Gallais

Gautier Deplanque · Oscar Schwartz · Nicolas Cottez

---slide---

## Ce que nous livrons, ce qui reste à prouver

Couche **SA d'ARCADIA** : capacités, fonctions, échanges, chaînes, exigences et spécification. Entrées S1 consigne, S2 exigences, S3 modèle SA.

| Engagement initial | Preuve disponible |
|---|---|
| Modèle accepté par Capella | Historique 5/5 ; qualification du LLM actuel **partielle** |
| Chaque exigence reliée | Historique 100 % ; couverture Gemini à archiver, contrôle non bloquant |
| Accord avant écriture | Explicite dans l'interface ; accords scriptés de test sur copies |
| Installation autonome par un tiers | **Non mesurée** |

SF1–4 et SF6 intégrés ; SF5, SF7 et SF8 avec réserves. Les résultats décrivent les cas testés, pas une garantie sur toute entrée.

---slide---

## Un flux explicite, une décision humaine

![Architecture fonctionnelle](architecture_fonctionnelle.svg)

**Un même moteur** : interface Python, application V2, Docker poste ou serveur.

Le LLM produit du JSON. Le code écrit une **copie** Capella après accord. Docker exporte un ZIP ; Capella s'exécute sur le poste.

Architecture technique détaillée et frontières : document 208.

---slide---

## Notre contribution autour des composants tiers

| Travail de l'équipe | Pourquoi il est nécessaire |
|---|---|
| Graphe, pause et reprise (SF6 Nicolas, SF4 Gautier) | Garder le contrôle de l'ordre des étapes et de la décision |
| Agents et contrôles (SF2 Hugo, SF3 Simon) | Traiter les erreurs de forme et de traçabilité, avec un journal |
| Export et vérification Capella (SF5 Oscar) | Transformer un état approuvé en modèle et spécification |
| Banc d'essai et comparateur | Mesurer validité, liens, variabilité et consommation |
| V2, installation et fournisseurs (Hugo, SF8 Simon, SF7 Mathis) | Donner accès au moteur sans terminal pour l'utilisateur |

Responsabilités de SF ; elles ne mesurent pas la part de code écrite par chacun. Tiers : LLM, Capella, LangGraph, capellambse. Développement assisté par IA ; choix, relecture et recettes par l'équipe. Pas à pas : présent dans les sources, absent du paquet publié le 05/12.

---slide---

## Démonstration : du besoin à la copie exportée

| Parcours | Ce que le jury observe |
|---|---|
| S2 réel + refus commenté | Proposition, relecture, correction, accord et export |
| Journal et règle Capella | Contrôles en direct ; refus historique clairement identifié |
| S3 sur copie publique | Conservation des éléments importés, limites affichées |
| Démo hors réseau | Moteur réel, **réponses LLM enregistrées** |
| Docker serveur local | Authentification et fournisseur imposé (non essayé chez Thales) |

Mesure pendant S2 : génération, décision humaine, export et Capella séparés ; tokens et rapport d'usage conservés. Une entrée du jury est possible selon le temps et le quota. Plans B : document 314.

---slide---

## Résultats : toujours préciser le périmètre

| Indicateur | Résultat et limite |
|---|---|
| Pause humaine atteinte | Gemini **17/17**, avec 1, 2 ou 5 essais selon le cas |
| Capella | Codestral **5/5** ; Gemini : échec avant correctif, une réussite après |
| F1 liens, SA fournie | **0,92**, cinq essais, 17 exigences notées |
| F1 fonctions, SA générée | **0,58**, cinq essais AIDA S2 ; aucun seuil métier fixé |
| Durée S2 | **79–122 s jusqu'à Capella** (historique) ; **52 s jusqu'à l'export** (Docker) |
| Tokens / coût LLM | **6 600–68 300** moyens selon le cas ; 0 € déclaré lors des essais |
| Installation par un tiers | **Non mesurée** |

Codes et effectifs différents : comparaison exploratoire. Définitions, objectifs et sources : document 311.

---slide---

## Conformité : ce qui est prouvé aujourd'hui

**14/24 critères initiaux satisfaits sur les preuves de la V2 actuelle (58 %)**, dont 11/17 indispensables.

**5 autres satisfaits avec codestral en octobre** (EF-01, EF-02, EF-03, EF-04, ENF-01) : à remesurer avec Gemini sur 5 runs.

- Écarts ouverts : acceptation Capella sur 5 runs (EF-09), diagrammes en thème sombre (EF-14), quota sans en-têtes chez Gemini (ENF-10), mesure réseau de la V2 (ENF-03).
- Installation par un tiers : preuve encore manquante (ENF-08).

Critères inchangés depuis le 204 ; statut de chaque exigence et sa preuve : document 310.

---slide---

## Changer de LLM : une interface stable, une recette à refaire

- **Déclencheur constaté le 29/11** : codestral renvoie 402 sur le compte de l'équipe, sans budget de facturation disponible.
- **Réponse** : fournisseur sélectionnable ; Gemini retenu après les essais documentés.
- **Découverte en bout de chaîne** : boucle DCOM_23 refusée par Capella ; message SF3 corrigé.
- **Limite de la preuve** : une relance réussie sans boucle ; efficacité du correctif encore à confirmer sur ce défaut.

Même interface ne signifie pas même qualité. Comparer à configuration égale, archiver les essais et requalifier le modèle exporté.

---slide---

## Limites d'usage et frontières de confiance

- Une SA générée reste une **proposition à relire**, même lorsque les contrôles passent.
- Cas publics avec une API distante ; données Thales seulement via l'infrastructure autorisée. La dictée Mistral est un flux séparé.
- Docker ne contient pas Capella : ouverture et validation natives sur le poste.
- Serveur partagé : historique commun ; HTTPS et authentification à déployer, pilote d'équipe.
- Paquets non signés, release encore « preview » ; validation sur le poste du destinataire à obtenir.

Un écart observé est montré et consigné. Une démonstration enregistrée est annoncée comme telle.

---slide---

## Transmettre un projet que l'on peut reprendre

**Un moteur, plusieurs accès :** application clé en main (démo sans clé), Docker sur le poste ou en web app serveur, sources (635 tests).

**Kit :** installation, configuration, points d'entrée, limites et maintenance (313), `CLAUDE.md` (état et preuve de chaque décision), guide et vidéo.

**Priorités pour un repreneur :** installation par un tiers ; campagne Capella homogène sur 5 runs avec le LLM actuel ; seuil de qualité avec Thales ; release alignée sur les sources.

**Retour d'expérience :** mesurer avec le même protocole avant de conclure ; Capella est le seul juge fiable de ses règles ; le LLM se remplace, les contrôles restent ; un tiers trouve des défauts que l'équipe ne voit pas (6 bloquants en recette Windows).
