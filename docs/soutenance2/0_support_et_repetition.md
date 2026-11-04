# Soutenance 2 : support, minutage et questions du jury

Mercredi 04/11/2026, 16 h 30. 20 min de présentation + 10 min de questions, 10 slides
(`support_soutenance2.pptx`). Message central : **« ne dites pas que ça marche, démontrez-le »**. Chaque chiffre
cité vient de `docs/benchmark_2026-10-06/`, des mesures du 15/10 (5 runs) ou d'une source publiée (état de l'art).
Les 6 membres parlent : en soutenance 1, deux membres ont eu 0 % faute de prise de parole.

## Minutage (calé sur le format du guide)

| # | Temps | Slide | Partie du guide | Orateur |
|---|---|---|---|---|
| 1 | 0:20 | Titre et 4 chiffres | Rappel du problème | Simon |
| 2 | 0:40 | La SA à la main : 4 à 5 h d'expert (estimation) contre 2 min 45 | Problème et exigences prioritaires | Simon |
| 3 | 1:00 | État de l'art et positionnement (61 références) | Architecture : pourquoi celle-ci | Hugo |
| 4 | 1:00 | Quatre architectures comparées | Architecture : alternatives | Hugo |
| 5 | 2:00 | Architecture consolidée et 4 changements imposés par des mesures | Architecture et évolutions | Nicolas |
| 6 | 10:00 | **Démonstration** | Démonstration | Simon aux commandes, Gautier sur la validation humaine, Oscar sur l'étape Capella (captures) |
| 7 | 1:30 | Composants, alternatives, preuves, contraintes techniques | Composants et contraintes | Mathis |
| 8 | 1:30 | Plan de validation, y compris ce qui reste faible (0,50) | Composants : preuves | Gautier |
| 9 | 1:00 | Risques actifs datés et perspectives | Risques et plan jusqu'à décembre | Simon |
| 10 | 1:00 | Organisation : responsable, testeur, partie présentée | Organisation et temps | Nicolas, puis chacun une phrase |

Total : 20 min. Si la démo déborde, raccourcir les slides 3 et 4 (les documents sont remis au jury).

## Réponses aux remarques de la soutenance 1

| Remarque du jury (S1) | Où nous y répondons |
|---|---|
| Identification des solutions « très en deçà » | Slide 3 ; état de l'art porté de 38 à 61 références (`0b_etat_de_l_art.md`) |
| Comparer les architectures (plafonné à 50 %) | Slide 4 : 4 architectures, critères et mesures ; littérature (LaVoie 2026, SysMBench 2025) |
| Évaluer les technologies : « aucune rigueur » | Slide 7 et document 3 : maturité, pérennité, intégration, coût, preuve mesurée |
| Justifier les choix : « à refaire » | Chaque choix relié à une contrainte et à une mesure (slide 7, documents 1 et 3) |
| Communiquer : « la forme n'a pas rattrapé le fond » | Démo réelle de 10 min, plus-value chiffrée (slide 2), chacun présente son service |

## Questions probables du jury et réponses

| Question | Réponse courte (avec preuve) |
|---|---|
| D'où viennent les 4 à 5 h ? | Décompte des opérations Capella pour AIDA (1 à 3 min par élément) : c'est une estimation, que nous disons telle. Même ordre de grandeur que RADIANT (arXiv 2607.16708) : 278-510 min à la main contre 20-42 min assisté |
| Comment savez-vous que le LLM ne casse pas le modèle ? | Il ne l'écrit jamais : JSON validé par pydantic, écrit par capellambse sur une copie, puis validé par Capella lui-même (5/5, 0 erreur) |
| Qu'est-ce qui empêche un agent d'exporter sans accord ? | Graphe déterministe : l'export n'est atteignable que depuis la validation avec accord, revérifié dans le nœud ; testé ; un accord scripté est refusé en import direct |
| Vos chiffres sont-ils fiables ? | 5 runs par mesure et un témoin relancé dans la même session ; nous avons retiré nous-mêmes un écart (0,64 contre 0,33) qui était du bruit |
| Pourquoi la qualité de la SA est-elle basse (F1 0,50) ? | La référence AIDA est une SA d'experts parmi plusieurs SA justes ; les liens sont bons quand la SA est donnée (0,94). Risque R2, seuil à fixer avec le tuteur le 06/11 |
| Pourquoi codestral et pas un plus gros modèle ? | Budget nul et consigne Mistral ; mistral-small refusé (429), mistral-large hors offre (403) ; codestral battait ministral-14b (0,92 contre 0,48) |
| Et si l'API tombe pendant la démo ? | Même démo avec le faux LLM, 0 erreur Capella, puis la vidéo ; la limite du quota est affichée dans l'interface |
| Un tiers peut-il installer votre outil ? | En CI sur machines vierges (Ubuntu, macOS, Windows), oui ; par une personne hors équipe, pas encore : prévu le 18/11, c'est notre critère non prouvé |
| Les données Thales partent-elles chez Mistral ? | Aujourd'hui seuls des cas publics sont envoyés ; pour Thales, Ollama local est déjà branché (`ollama-qwen`), au prix de la qualité |
| Et les diagrammes dans Capella ? | Schémas livrés en images dans la spécification ; diagrammes natifs [SAB] et [SDFB] écrits en essai, désactivés tant qu'ils n'ont pas été ouverts dans Capella (25/11) |
| Qui a fait quoi ? | Slide 10 : chaque service a un responsable et un testeur, et son responsable le présente. Le code a été écrit surtout par Simon et Oscar : c'est notre risque R4, nous le disons |

## Avant 16 h 30

- [ ] Une répétition complète chronométrée (20 min), démo avec codestral, puis le plan B avec le faux LLM.
- [ ] Chaque orateur connaît les chiffres de sa slide et la question du jury qui le concerne.
- [ ] Poste de démo (Mac de Simon) : clé Mistral saisie, `docs/demo/cahier_des_charges_aida.pdf` prêt, une analyse AIDA déjà exportée, `docs/demo/capella_preuve.png` ouvert (pas de Capella sur ce poste), vidéo en secours.
- [ ] Documents PDF (`docs/soutenance2/pdf/`) envoyés au mentor.
