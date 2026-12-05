# Vidéos Agentic MBSE : storyboard

Demande du mentor (16/10) : une solution clés en main, comprise et démarrée sans aide. Deux livrables :

1. **Vidéo de présentation** (environ 1 min 30) : 30 s de motion design pour comprendre l'idée, puis 1 min de
   tutoriel pour démarrer.
2. **Quatre capsules** de 20 s environ, une par fonction.

Charte commune : 1920 × 1080, 30 images/s, MP4 H.264. Couleurs : violet Thales `#2B1A5E` (fonds sombres, ingénieur),
bleu-vert ECE `#00737A` (code, chiffres), orange `#E8892B` (agents IA), clair `#EEF2F7`, blanc. Police Carlito
(même dessin que Calibri, comme le support PowerPoint). Logos ECE et Thales en ouverture et en fermeture. Pas de
voix : textes à l'écran et sous-titres en français (une voix off pourra être ajoutée). Données : uniquement le cas
public du drone d'inspection et le faux LLM (réponses enregistrées), pour un résultat stable.

## Vidéo de présentation

| Temps | Scène | À l'écran | Texte |
|---|---|---|---|
| 0:00 | Ouverture | Logos ECE et Thales, titre « Agentic MBSE » | « Du besoin au modèle Capella, en deux minutes » |
| 0:05 | Le problème | Un ingénieur, une pile de documents, un sablier | « Poser l'analyse système et les exigences dans Capella prend des jours » |
| 0:10 | L'entrée | Une liste de 5 exigences de drone s'écrit | « Vous donnez un besoin ou des exigences » |
| 0:14 | Les agents | Deux blocs orange s'allument, des fonctions apparaissent et se relient | « Des agents IA proposent les fonctions, les missions et les liens avec chaque exigence » |
| 0:20 | Le contrôle | Un bloc bleu-vert vérifie, une anomalie repart vers l'agent | « Le code vérifie et fait corriger » |
| 0:24 | L'ingénieur | Un bloc violet, bouton « Valider » | « Vous décidez : rien n'est écrit sans votre accord » |
| 0:28 | La sortie | Le modèle arrive dans Capella, un document Word sort | « Un modèle Capella et une spécification, prêts à relire » |
| 0:32 | Transition | « Démarrer en 3 étapes » | |
| 0:35 | Étape 1 | Dossier téléchargé, double-clic sur « Lancer Agentic MBSE » | « Téléchargez le projet, double-cliquez sur le lanceur » |
| 0:45 | Étape 2 | Console Mistral reconstituée en animation, clé copiée puis collée dans l'encart de l'interface | « Créez votre clé Mistral gratuite et collez-la » |
| 0:58 | Étape 3 | Enregistrement réel de l'interface : exigences collées, suivi des agents, proposition, schéma, validation | « Collez vos exigences, relisez, validez » |
| 1:20 | Résultat | Fichier Word ouvert, copie Capella | « Votre modèle et votre spécification sont prêts » |
| 1:28 | Fermeture | Logos, « Agentic MBSE · PFE ECE 2026 · sujet proposé par Thales » | |

## Capsules (environ 20 s chacune)

| Capsule | Contenu filmé | Texte clé |
|---|---|---|
| Clé API | Encart « Configurer l'accès au LLM », clé collée, test réussi | « Votre clé, testée et enregistrée en un clic » |
| Projet Capella | Dépôt d'un zip de projet, analyse S3 lancée, copie produite | « Complétez votre propre modèle Capella, sans jamais le modifier » |
| Commandes `/` | `/aide`, `/sa`, `/sa ajoute : ...` | « Voyez et ajustez les consignes des agents » |
| Historique | Barre latérale, réouverture d'une analyse passée | « Retrouvez toutes vos analyses » |

## Vidéo guide de l'Atelier MBSE (V2, 04/12)

`atelier_mbse_guide.mp4`, 1 min 43, sans voix, musique synthétisée (`musique_fond.py 103`). Compagnon du guide papier
`docs/guide_utilisation/guide_utilisation.pdf`. Charte de l'interface V2 (Inter, bleu `#0066CC`, ambre pour l'IA,
vert pour les contrôles), sans logo. Uniquement l'exemple enregistré du drone (aucune clé, aucun appel à une IA).

| Temps | Scène | À l'écran |
|---|---|---|
| 0:00 | Titre | « Atelier MBSE : du besoin à l'analyse système Capella, sous votre contrôle » |
| 0:05 | Problème | « Poser l'analyse système et les exigences dans Capella prend des jours » |
| 0:11 | Principe | Entrée, agents IA, contrôles (boucle de correction), décision de l'ingénieur, livrables |
| 0:26 | Deux versions | Application (poste, exemples sans clé) et web app Docker (serveur, IA interne imposée) |
| 0:35 | Démarrer | Télécharger, lancer (installeur ou `Demarrer-Atelier-MBSE-Docker.cmd`), adresse locale |
| 0:42 | Étapes 1 à 6 | Vraies captures, curseur et zooms : exemple, relecture, exigence, modèle, accord coché, fichiers |
| 1:20 | Vos contenus | Réglages : choisir une IA et sa clé |
| 1:27 | Web app serveur | Réglages verrouillés par l'administrateur |
| 1:35 | Fin | Guide papier, guide administrateur, titre |

Source dans `guide_source/` : `captures.js` refait les captures depuis l'application lancée sur
`127.0.0.1:18742` (paquet Docker poste) et relève la position des boutons ; `video.html` décrit chaque image en
fonction du temps (`render(t)`) ; `rendu.js` la rend à 30 images/s dans ffmpeg. Captures de la web app serveur
(`10_serveur_reglages.png`, `11_serveur_accueil.png`) : conteneur lancé avec `MBSE_MODE_SERVEUR=1` et un LLM interne fictif.
