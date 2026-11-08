# Agentic MBSE 1.0.0 : notes de version

Version livrée au tuteur Thales (novembre 2026). Elle s'affiche en première ligne de `python -m sf8.diagnostic`.

## Ce que fait la version 1.0

- **Trois entrées** : un besoin seul (S1), des exigences tapées, collées ou dans un document PDF ou Word (S2), un
  modèle SA Capella à compléter, déposé dans le chat (S3).
- **Trois agents** sous un graphe LangGraph déterministe : agent SA (capacités, fonctions sur deux niveaux,
  échanges, chaînes, allocation), agent Exigences (liens vers la fonction source, contraintes), agent documentaire
  (spécification).
- **Contrôles et réparation par le code** avant toute validation, avec correction ciblée bornée à 3 tours.
- **Validation humaine obligatoire** : accord, ou refus commenté en français qui relance les agents.
- **Export par le code** (capellambse) dans une copie du modèle, validée par les règles de Capella (`capellac`,
  Windows) ; import direct dans le projet de l'ingénieur seulement sur demande, après sauvegarde.
- **Spécification système** en Markdown et Word, avec matrice de traçabilité et schémas de la SA en images.
- **Clés en main** : lanceurs double-clic (Windows, macOS), clé API saisie et testée dans l'interface, fiche de
  prise en main, vidéo.
- **Dans le chat** : commandes `/aide`, `/sa`, `/exigences`, `/documentaire` ; historique des analyses ; dictée.
- **Suivi** : consommation et limite de l'offre du LLM ; rapport d'usage anonyme à renvoyer à l'équipe.

## Nouveautés de la livraison au tuteur

- Rapport d'usage (`python -m sf8.rapport_usage`, ou barre latérale de l'interface) : durées de travail des agents
  et de relecture par l'ingénieur, corrections, anomalies restantes, validation Capella, sans aucun contenu.
- Avertissement dans l'interface : avec un LLM distant, le texte saisi sort du poste ; LLM local conseillé pour
  des données internes.
- Interface joignable depuis ce poste seulement (audit du 08/11), dépendances à jour des correctifs de sécurité
  disponibles.
- Note de livraison (`docs/livraison_tuteur.md`) et questionnaire de retour (`docs/questionnaire_tuteur.docx`).

## Chiffres de référence (codestral, offre gratuite Mistral)

| Mesure | Résultat | Date |
|---|---|---|
| Analyses menées jusqu'à la validation, 6 cas | 30 / 30 | 06/10 |
| F1 des liens exigence-fonction, SA donnée (`aida_liens`) | 0,94 | 06/10 |
| Copies acceptées par les règles de Capella (Drone S2) | 5 / 5, 0 erreur | 15/10 |
| Durée d'une analyse S2 jusqu'à la validation Capella | 79 à 122 s | 15/10 |
| F1 des fonctions, SA générée depuis les exigences (AIDA S2) | 0,50 | 06/10 |
| Tests automatiques sans réseau | 427 | 08/11 |

## Limites connues

- Couche SA seulement ; qualité de la SA générée seule encore éloignée d'une SA d'expert (F1 0,50).
- Import et validation automatiques dans Capella sous Windows seulement.
- Projet lié à une bibliothèque Capella : refusé avec un message clair, pas encore pris en charge.
- Diagrammes Capella natifs en essai, désactivés par défaut (`CAPELLA_DIAGRAMMES=1`).
- En S3, l'agent modifie parfois des éléments importés : signalé, jamais appliqué à l'export.
- Offre gratuite Mistral : 1 appel par seconde, quota mensuel ; noms des en-têtes de limite de Mistral à confirmer.
