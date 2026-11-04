# Agentic MBSE : architecture technique consolidée

État au 04/11/2026. Schéma : `architecture.png` (régénérable avec `schema_architecture.py`).

![Architecture technique au 15/10/2026](architecture.png)

**Lecture.** L'ingénieur donne une consigne, des exigences ou un modèle SA (interface ou ligne de commande). Le graphe
LangGraph qualifie l'entrée, appelle l'agent SA puis l'agent Exigences (seuls appels sortants, vers l'API Mistral),
répare et contrôle le résultat (SF3), le renvoie en correction au plus 3 fois, puis s'arrête sur la validation
humaine. Seul un accord déclenche l'export : le code (pas le LLM) écrit l'état approuvé dans une copie du modèle avec
capellambse, Capella la valide en ligne de commande, et l'agent documentaire rédige la spécification.

## Ce qui a changé depuis septembre, et pourquoi

| Changement | Déclencheur (fait mesuré) |
|---|---|
| **Validation par le vrai Capella** (`capellac`) ajoutée après l'export | Nos contrôles ne connaissent pas toutes les règles de Capella : la première validation (29/09) a relevé 4 règles (DWF_DC_09/15, I_19, DCOM_20, REQ_Relation_01), toutes ajoutées à l'export ou à SF3 |
| Échanges des chaînes **déduits par le code**, plus demandés au LLM | Les demander donnait des SA de 100 à 200 fonctions dans 5 runs sur 13, contre 0 sur 10 avant (06/10) |
| Message de correction DCOM_20 qui **nomme les sous-fonctions candidates** | Drone S2 avec codestral : 0/3 runs acceptés par Capella, puis 5/5 avec le nouveau message (15/10) |
| **Réparation de forme** sans appel au LLM (texte autour du JSON, `FCT-1`, noms au lieu d'ID, fonction d'une chaîne oubliée...) | Tous les échecs du benchmark codestral du 06/10 venaient d'une fonction reliée par un échange de sa chaîne mais absente de la chaîne, écart corrigeable sans ambiguïté |
| **Correction ciblée** : une anomalie d'exigence ne relance que l'agent Exigences | Économie d'appels sur l'offre gratuite (1 requête par seconde) |
| Exigences non fonctionnelles en **Constraints** Capella | Cadrage du tuteur du 28/09 |
| **Agent documentaire** (prose par le LLM, sections exactes par le code, .md et .docx) | Livrable « spécification système » du sujet ; un paragraphe citant un ID inexistant est écarté |
| **Interface** en conversation (dictée, dépôt PDF ou Word, schéma), à la place d'une ligne de commande seule | Utilisateur cible : ingénieur Capella, pas développeur |
| uuid Capella **retirés des prompts** en S3, réinjectés par le code | -40 % de tokens en S3 ; un uuid recopié par le LLM aurait « repris » un autre élément du modèle |
| LLM : **codestral** au lieu de mistral-small ou large | Offre gratuite : 429 et 403 ; codestral meilleur F1 liens (0,92 contre 0,48) |
| **Clés en main** : lanceurs par double-clic, clé API saisie et testée dans l'interface, fiche de prise en main | Retour du mentor (16/10) : l'ingénieur doit démarrer seul, sans terminal |
| **Projet Capella déposé** dans le chat (zip ou `.aird` + `.capella` + `.afm`), complété dans une copie | Test du mentor (16/10) : un `.aird` déposé était refusé |
| **Commandes `/sa`, `/exigences`** : voir et ajuster les consignes des agents | Demande du mentor : paramétrer les agents comme dans Claude Code |
| **Historique** des analyses, rouvertes sans rappeler le LLM | Demande du mentor |
| **Schémas générés à l'export** (architecture SA, chaînes) dans la spécification ; diagrammes Capella natifs écrits en essai | Demande du mentor ; capellambse ne crée pas de diagramme, mise en page calculée par nous |

Inchangé, et confirmé par les tests : le LLM ne touche jamais au XML, écriture sur une copie par défaut, graphe
déterministe (aucun agent ne peut contourner la validation humaine), exécution locale.

## Maturité des composants

| Composant | SF | Maturité |
|---|---|---|
| Qualification des entrées S1, S2, S3 | SF1 | intégré |
| Agents SA et Exigences | SF2 | intégré (mesuré sur 6 cas) |
| Réparation et contrôles niveaux 1 et 2 | SF3 | intégré |
| Validation humaine, refus commenté, reprise | SF4 | intégré (reprise : testé) |
| Export capellambse sur copie, vérification sans Capella | SF5 | intégré |
| Import et validation `capellac` | SF5 | testé (Windows) |
| Import direct dans le projet de l'ingénieur (`--en-place`) | SF5 | testé (modèle vide et IFE) |
| Agent documentaire, spécification Word | SF5 | testé |
| Orchestration, journal | SF6 | intégré |
| Choix du LLM, consommation | SF7 | intégré |
| Installation en une commande, lanceurs double-clic, fiche de prise en main | SF8 | testé en CI et sous Linux ; Windows, Mac et tiers à faire |
| Clé API dans l'interface, suivi de consommation | SF7 | testé (appel simulé) |
| Projet Capella déposé, commandes `/`, historique | SF4 | intégré (AppTest) |
| Dictée vocale | SF4 | prototypé |
| Schémas de l'architecture et des chaînes (images, spécification) | SF5 | intégré |
| Diagrammes Capella natifs [SAB] et [SDFB] | SF5 | prototypé (désactivé tant que non ouvert dans Capella) |
