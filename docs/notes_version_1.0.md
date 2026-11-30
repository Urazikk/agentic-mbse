# Agentic MBSE 1.0.0 : notes de version

Version destinée au tuteur Thales, en recette sous Windows du 17 au 28/11/2026 ; pas encore remise. Le tag
`v1.0.0` sera créé à la remise. La version s'affiche en première ligne du diagnostic
(`.venv\Scripts\python -m sf8.diagnostic`, Mac : `.venv/bin/python -m sf8.diagnostic`).

## Ce que fait la version 1.0.0

- **Trois entrées** : un besoin seul (S1), des exigences tapées, collées ou dans un document PDF ou Word (S2), un
  modèle SA Capella à compléter, déposé dans le chat (S3). En S1, la SA sur deux niveaux de fonctions est
  demandée et contrôlée depuis le 28/11 (ci-dessous).
- **Trois agents** sous un graphe LangGraph déterministe : agent SA (capacités, fonctions sur deux niveaux,
  échanges, chaînes, allocation), agent Exigences (liens vers la fonction source, contraintes), agent documentaire
  (spécification).
- **Contrôles et réparation par le code** avant toute validation, avec correction ciblée bornée à 3 tours.
- **Validation humaine obligatoire** : accord, ou refus commenté en français qui relance les agents.
- **Export par le code** (capellambse) dans une copie du modèle, validée par les règles de Capella (`capellac`,
  Windows) ; import direct dans le projet de l'ingénieur seulement sur demande, après sauvegarde.
- **Spécification système** en Markdown et Word, avec matrice de traçabilité et schémas de la SA en images.
- **Clés en main** : lanceurs double-clic (Windows ; le lanceur macOS n'a pas encore été essayé sur un vrai Mac),
  clé API saisie et testée dans l'interface, fiche de prise en main, vidéo.
- **Dans le chat** : commandes `/aide`, `/sa`, `/exigences`, `/documentaire` ; historique des analyses ; dictée
  (transcrite chez Mistral).
- **Suivi** : consommation et limite de l'offre du LLM ; rapport d'usage anonyme à renvoyer à l'équipe.

## Nouveautés de la livraison au tuteur

- Rapport d'usage (barre latérale de l'interface, « Télécharger le rapport (JSON) » ; en secours
  `python -m sf8.rapport_usage`) : durées de travail des agents et de relecture par l'ingénieur, corrections,
  anomalies restantes, validation Capella, sans aucun contenu par défaut (texte des demandes de correction seulement
  si l'option est cochée).
- Avertissement dans l'interface : avec un LLM distant, le texte saisi sort du poste ; LLM local conseillé pour
  des données internes.
- Interface joignable depuis ce poste seulement (audit du 08/11), dépendances à jour des correctifs de sécurité
  disponibles.
- Note de livraison (`docs/livraison_tuteur.md`) et questionnaire de retour (`docs/questionnaire_tuteur.docx`).

## Corrigé pendant la recette Windows (17 au 28/11)

- Cahier AIDA déposé en PDF ou en Word : les 27 exigences sont reconnues en entier (3 étaient coupées en PDF).
- « oui ? » pendant une pause : ni accord ni refus ; la décision est redemandée sans relancer les agents.
- Besoin rédigé une phrase par ligne (« Il doit ... ») : reconnu comme un besoin (S1), plus comme des exigences.
- S3 : un nom déjà porté par un élément voisin est suffixé de l'identifiant (règle Capella I_19 : 7 échanges
  homonymes sur IFE) ; repris dans la spécification.
- Spécification Word : caractères interdits retirés ; un échec du Word est signalé, l'export et le Markdown restent.
- Import direct : consigne d'enregistrer et fermer le projet dans Capella avant l'accord ; réponse « Votre projet
  modifié » avec la sauvegarde et la marche à suivre dans Capella (F5, fermer et rouvrir le `.aird`, recharger sans
  enregistrer l'ancienne session, Validate Model).
- S1 : la consigne demande deux niveaux de fonctions même sans exigence, et une SA sans sous-fonction est renvoyée
  à l'agent SA pour correction (à revérifier avec Mistral).
- Page rechargée pendant le travail des agents : l'analyse ne tourne plus deux fois ; la page attend la fin de
  l'étape en cours, puis reprend.
- Rapport d'usage : téléchargement sans rechargement de la page, fichier daté ; une analyse en pause est dite « en
  pause ».
- Dictée : avec un LLM local (ou le LLM « faux »), l'interface rappelle que l'audio part chez Mistral.
- Schémas (images de la spécification, et diagrammes natifs en essai) : noms d'échanges placés à côté de leur trait,
  sans se recouvrir ni recouvrir une fonction (D4, vérifié dans Capella le 29/11) ; libellés en vert foncé (D5),
  presque illisibles avec le thème sombre de Capella (30/11).

## Constaté en recette Windows

| Essai | Résultat | Date |
|---|---|---|
| Installation par double-clic (SmartScreen : « Exécuter quand même ») | OK | 17-28/11 |
| Clé API saisie et testée dans l'interface | OK | 17-28/11 |
| S2, cahier AIDA déposé en PDF puis en Word | 27 exigences sur 27 | après le 25/11 |
| Validation par les règles de Capella 7.0.1, avec et sans diagrammes | 0 erreur, 38 avertissements | 24/11 |
| Diagrammes natifs (essai) : points de vérification D1 à D8 | D4 vérifié après correction ; D5 KO en thème sombre | 21-30/11 |
| S3, projet IFE déposé | aucun doublon de nom, aucune erreur Capella nouvelle | 28/11 |
| Import direct dans un projet | sauvegarde créée, messages et marche à suivre corrects | 17-28/11 |

## Chiffres de référence

LLM par défaut depuis le 29/11 : `gemini-lite` (Google, gemini-3.5-flash-lite, gratuit), mesuré sur le code de la
1.0.0 (`docs/benchmark_sans_mistral.md`, moyennes) :

| Mesure | Résultat | Date |
|---|---|---|
| Analyses menées jusqu'à la validation, 6 cas | 17 / 17 | 29/11 |
| F1 des liens exigence-fonction, SA donnée (`aida_liens`, 5 analyses) | 0,92 | 29/11 |
| F1 des fonctions, SA générée depuis les exigences (AIDA S2, 5 analyses) | 0,58 | 29/11 |
| F1 des fonctions, SA générée depuis le besoin seul (AIDA S1, 2 analyses) | 0,53 | 29/11 |
| Analyse AIDA S2 complète, copie validée par les règles de Capella | 0 erreur, 67 avertissements | 29/11 |

Avec `codestral` (Mistral, sur l'ancienne offre gratuite), avant la 1.0.0 (06/10 et 15/10,
`docs/benchmark_2026-10-06/`) :

| Mesure | Résultat | Date |
|---|---|---|
| Analyses menées jusqu'à la validation, 6 cas | 30 / 30 | 06/10 |
| F1 des liens exigence-fonction, SA donnée (`aida_liens`) | 0,94 | 06/10 |
| Copies acceptées par les règles de Capella (Drone S2) | 5 / 5, 0 erreur | 15/10 |
| Durée d'une analyse S2 jusqu'à la validation Capella | 79 à 122 s | 15/10 |
| F1 des fonctions, SA générée depuis les exigences (AIDA S2) | 0,50 | 06/10 |
| F1 des fonctions, SA générée depuis le besoin seul (AIDA S1) | 0,32 | 06/10 |
| Tests automatiques sans réseau | 447 | 28/11 |

## Limites connues

- Couche SA seulement ; qualité de la SA générée seule encore éloignée d'une SA d'expert (F1 0,58 depuis les
  exigences, 0,53 depuis le besoin seul, `gemini-lite`).
- S1 : SA à deux niveaux de fonctions demandée et contrôlée depuis le 28/11, vérifiée le 29/11 avec `gemini-lite`
  (4 analyses AIDA et IFE).
- Import et validation automatiques dans Capella sous Windows seulement ; lanceur macOS pas encore essayé sur un
  vrai Mac.
- Import direct : le projet doit être fermé dans Capella pendant l'écriture, puis rechargé à la main.
- Projet lié à une bibliothèque Capella : refusé avec un message clair, pas encore pris en charge.
- Diagrammes Capella natifs en essai, désactivés par défaut (`CAPELLA_DIAGRAMMES=1`) : D4 vérifié le 29/11 (noms
  d'échanges à côté de leur trait, sans recouvrement, y compris après F5) ; D5 encore KO le 30/11 : noms d'échanges
  presque illisibles avec le thème sombre de Capella. Déplacement d'une fonction et copie IFE non revérifiés.
- En S3, l'agent modifie parfois des éléments importés : signalé, jamais appliqué à l'export.
- Dictée : l'audio part chez Mistral (transcription Voxtral) même avec le LLM local `ollama-qwen` ; l'interface le
  rappelle sous le choix du LLM depuis le 28/11. Elle demande une clé Mistral facturée : sans clé Mistral (Gemini
  seul), le micro n'apparaît pas et le panneau de gauche le dit ; avec une clé non facturée, message d'erreur 402.
- LLM : l'offre gratuite « Experiment » de Mistral n'existe plus (constaté le 29/11, erreur 402
  `billing_no_api_budget_configured`) ; `codestral` demande d'activer la facturation à l'usage. `gemini-lite`
  (gratuit) le remplace par défaut depuis le 29/11 ; Google retire vite ses modèles (gemini-2.5-flash est déjà
  refusé aux nouveaux comptes) : si gemini-3.5-flash-lite disparaît, changer de modèle et remesurer. Gemini
  n'envoie aucun en-tête de limite : l'encart « Utilisation du LLM » ne montre que le compteur local.
