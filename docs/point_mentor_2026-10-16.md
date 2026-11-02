# Point d'avancement avec le mentor : 16/10/2026

**Le projet en une phrase.** Pour Thales, une chaîne d'agents IA propose à un ingénieur système l'analyse
système ARCADIA (couche SA), les exigences reliées aux fonctions et la spécification ; l'ingénieur valide, et le
résultat arrive dans Capella. **L'IA propose, l'ingénieur décide, Capella vérifie.**

## Ce qui marche (à dire)

- **3 agents IA** : analyse SA, exigences, documentation ; encadrés par du code qui contrôle, corrige et attend l'accord.
- Un besoin tapé, dicté ou déposé (PDF, Word) donne une proposition complète **en moins de 2 minutes**.
- **Rien n'est écrit sans accord** de l'ingénieur ; un refus commenté relance les agents.
- **Capella accepte le modèle : 5 essais sur 5, 0 erreur** (vrai LLM, scénario « exigences fournies »).
- **94 % de liens exigence-fonction justes** quand l'analyse est donnée ; spécification Word produite ; **0 €**.
- On mesure tout : **5 essais par mesure** et un témoin ; un chiffre faux a été retiré par nous-mêmes.

## Ce qui reste à faire (à dire franchement)

1. **Qualité de l'analyse quand l'IA part de zéro** : environ la moitié de ce qu'a fait un expert (F1 0,50).
2. **Installation par une personne extérieure** (critère 4) : jamais faite.
3. **Diagrammes** : le modèle arrive dans Capella sans schéma ; l'ingénieur les crée.
4. **Compléter un modèle existant** : l'IA modifie parfois des éléments qu'elle devait garder.
5. **Équipe** : chacun doit pouvoir expliquer son service (une fiche par personne).

## Perspectives raisonnables d'ici décembre

- **Plus de modèles de référence pour tester.** On en a déjà deux (IFE, divertissement à bord, modèle officiel
  Capella ; AIDA, drone, IRT Saint Exupéry) et un outil qui note l'IA face à eux. Ajouter **un 3e cas proche de
  Thales**, idéalement fourni ou validé par le tuteur, rendrait la mesure plus crédible.
- **Comparer d'autres LLM gratuits** sur ces références (l'outil existe : codestral, ministral, Groq, Ollama local).
- **Version 100 % locale** (Ollama) pour montrer qu'aucune donnée ne sortirait de chez Thales, même moins bonne.
- **Diagrammes simples** générés automatiquement, si la bibliothèque le permet.

## Questions au prof

1. Un **brouillon que l'ingénieur corrige** : est-ce bien l'attendu, ou vise-t-on un modèle quasi final ?
2. Quel **niveau de qualité** rend l'outil utile ? Peut-on fixer ce seuil avec le tuteur Thales ?
3. **Priorité** d'ici décembre : qualité de l'analyse, diagrammes, ou version locale ?
4. Le tuteur peut-il **fournir ou valider un modèle de référence** proche de leurs projets ?
5. Qu'est-ce qui **a manqué à la soutenance 1**, et notre démo y répond-elle ?
6. Un **F1 mesuré sur une référence faite par l'équipe** (liens AIDA) compte-t-il comme preuve ?

<div style="page-break-after: always;"></div>

# Scénario de démo (5 minutes)

**Avant** : interface lancée (`.venv/bin/python -m streamlit run interface/app.py`), LLM `codestral` dans la barre
latérale, texte ci-dessous copié. **Plan B** si Mistral ne répond pas : LLM `faux`, même déroulé.

```
Drone de surveillance autonome pour l'inspection de lignes électriques.
- Le système doit déterminer sa position avec une précision inférieure à 2 m.
- Le système doit suivre une trajectoire planifiée de façon autonome.
- Le système doit détecter un obstacle à plus de 20 m et l'éviter.
- Le système doit transmettre la vidéo à la station sol en temps réel.
- Le système doit revenir à son point de départ si la batterie passe sous 20 %.
```

| Temps | Ce que je fais | Ce que je dis |
|---|---|---|
| 0:00 | Montrer l'écran vide | « Un client envoie un besoin : un drone d'inspection de lignes électriques, avec 5 exigences. » |
| 0:20 | Coller le texte, Entrée | « L'outil reconnaît une liste d'exigences. Les agents se mettent au travail. » |
| 0:30 | Suivre les étapes en direct (1 à 2 min) | « Le premier agent décrit le système, le second relie chaque exigence à une fonction, puis un contrôleur vérifie et renvoie en correction si besoin. » |
| 2:00 | Parcourir la proposition | « Les missions du drone, ses fonctions, qui fait quoi entre le drone et l'opérateur, et chaque exigence avec sa fonction source. » |
| 2:40 | Onglet « Schéma » | « La même chose en schéma : le système, les acteurs, les échanges. » |
| 3:10 | « Demander une correction » : *ajoute une fonction pour alerter l'opérateur en cas de batterie faible* | « L'IA propose, c'est l'ingénieur qui décide. Rien n'est écrit sans son accord. » |
| 3:40 | Nouvelle proposition, puis « Valider et exporter » | « J'accepte : le résultat est écrit dans une copie du modèle Capella, jamais dans l'original. » |
| 4:10 | Ouvrir `specification.docx` | « La spécification système est rédigée : exigences mot pour mot, tableau de traçabilité. » |
| 4:40 | Conclure | « Oscar l'a vérifié sur Windows : Capella accepte le modèle 5 fois sur 5, sans erreur. Notre chantier maintenant : la qualité quand l'IA part de zéro. » |

**Si on me demande** : *pourquoi Mistral ?* consigne du tuteur, gratuit. *Et la confidentialité ?* seuls des cas
publics sont envoyés ; une version locale (Ollama) est branchée. *Pourquoi pas de schéma dans Capella ?* la
bibliothèque n'écrit pas les diagrammes ; c'est dans nos perspectives.
