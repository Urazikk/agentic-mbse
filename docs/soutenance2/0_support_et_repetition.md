# Soutenance 2 : support, minutage et questions du jury

20 min de présentation + 10 min de questions, 10 slides au plus. Message central : **« ne dites pas que ça marche,
démontrez-le »**. Chaque chiffre cité vient de `docs/benchmark_2026-10-06/` ou des mesures du 15/10 (5 runs).
Orateurs proposés, à confirmer : chacun parle de son SF (risque R4).

## Les 10 slides

| # | Temps | Slide | Contenu (ce qu'on montre) | Orateur |
|---|---|---|---|---|
| 1 | 0:30 | Problème | Un ingénieur Thales passe des jours à poser la SA et les exigences dans Capella. Notre chaîne propose la SA, les exigences reliées et la spécification ; l'ingénieur valide. Couche SA seule (cadrage tuteur) | Mathis |
| 2 | 0:30 | Exigences prioritaires | 4 critères de réussite + ENF-01 (< 3 min) et EF-05 (F1 liens ≥ 0,9), avec leur statut (doc 1 et 2) | Mathis |
| 3 | 2:00 | Architecture consolidée | `architecture.png` : le LLM ne produit qu'un JSON, le code écrit une copie, rien sans accord, Capella juge | Nicolas (SF6) |
| 4 | 2:00 | Ce qui a changé depuis septembre | 3 évolutions prouvées : validation `capellac` ajoutée (4 règles découvertes) ; échanges des chaînes déduits par le code (SA démesurées 5/13 puis 0/5) ; DCOM_20 (0/3 puis 5/5) | Oscar (SF5) |
| 5-6 | 10:00 | **Démonstration** | Déroulé de `docs/demo_soutenance.md` : texte collé, suivi en direct, proposition, refus commenté (critère 3), accord, export validé par Capella « 0 erreur », Word, ouverture dans Capella, lien « Fonction source » (critères 1 et 2). Slide 6 = capture de secours si la démo tombe | Oscar aux commandes, Hugo commente les agents, Gautier la validation |
| 7 | 1:30 | Composants et preuves | Tableau des 3 composants structurants (doc 3) : codestral 0,92 contre 0,48 pour ministral-14b (25/09), 0,94 re-mesuré le 06/10 ; LangGraph pour la pause humaine non contournable ; capellambse 5/5 à 0 erreur | Simon |
| 8 | 1:30 | Plan de validation et contraintes | Tableau réduit (doc 2), avec les statuts honnêtes : **2 non concluants** (qualité de la SA bout en bout), **1 à faire** (installation par un tiers). Leçon de méthode : 5 runs + témoin | Simon |
| 9 | 1:00 | Risques et plan jusqu'à décembre | R2 qualité SA, R3 installation tiers, R4 concentration, R1 quota (plan B prêt) ; DCOM_20 découvert et fermé ; dates | Gautier |
| 10 | 1:00 | Organisation et temps | Tableau SF / responsable / testeur ; heures par membre et par rôle (à remplir par chacun) | Nicolas |

Total : 20 min. Si la démo déborde, raccourcir les slides 7 et 8 (les documents sont remis au jury).

## Questions probables du jury et réponses

| Question | Réponse courte (avec preuve) |
|---|---|
| Comment savez-vous que le LLM ne casse pas le modèle ? | Il ne l'écrit jamais : JSON validé par pydantic, écrit par capellambse sur une copie, puis validé par Capella lui-même (5/5 à 0 erreur) |
| Qu'est-ce qui empêche un agent d'exporter sans accord ? | Graphe déterministe : l'export n'est atteignable que depuis la validation avec accord, revérifié dans le nœud ; testé ; un accord scripté est refusé en import direct |
| Vos chiffres sont-ils fiables ? | 5 runs par mesure et un témoin relancé dans la même session ; on a retiré nous-mêmes un chiffre faux (0,64 contre 0,33), c'était du bruit |
| Pourquoi la qualité de la SA est-elle basse (F1 0,50) ? | La référence AIDA est une SA d'experts ; plusieurs SA justes existent. Les liens sont bons quand la SA est donnée (0,94). C'est notre risque R2, seuil à fixer avec le tuteur |
| Pourquoi codestral et pas un plus gros modèle ? | Budget nul et consigne Mistral ; les plus gros sont refusés par l'offre gratuite (429, 403) ; codestral battait ministral-14b (0,92 contre 0,48 le 25/09) |
| Et si l'API tombe pendant la démo ? | Même démo avec le faux LLM, 0 erreur Capella ; on vient de le vérifier |
| Un tiers peut-il installer votre outil ? | En CI sur machines vierges oui ; par une personne hors équipe, pas encore : prévu avant le 23/10, c'est notre critère non prouvé |
| Les données Thales partent-elles chez Mistral ? | Aujourd'hui seuls des cas publics sont envoyés ; en production, Ollama local est déjà branché (`ollama-qwen`), au prix de la qualité |
| Pourquoi pas de diagrammes ? | capellambse n'écrit pas l'`.aird` ; les éléments sont dans le modèle, l'ingénieur crée ses vues ; piste pour novembre |
| Qui a fait quoi ? | Slide 10 ; chacun répond sur son SF |

## Répétition (le 15/10 au soir)

- [ ] Une répétition complète chronométrée, démo avec codestral, puis une avec le faux LLM.
- [ ] Chaque orateur connaît les 3 chiffres de sa slide et la question du jury qui le concerne.
- [ ] Remplir la slide 10 (heures par membre).
- [ ] Exporter les documents 1 à 6 en PDF (`docs/soutenance2/pdf/`) pour le mentor.
