# Agentic MBSE : état du projet et plan jusqu'à la soutenance finale (08/11/2026)

Soutenance finale le **16/12/2026**, soit 5 semaines et demie. Ce document fait le point sur tout le projet (produit,
critères, évaluation de l'école, équipe, documents), puis propose un plan semaine par semaine. Les responsables sont
des propositions, à valider en équipe.

## 1. En bref

- **Le produit est solide et presque livrable.** La chaîne fonctionne de bout en bout sur les trois scénarios,
  427 tests, audit du code fait le 08/11. Il reste à le prouver sur de vrais postes et à le livrer au tuteur.
- **L'évaluation de l'école est le vrai danger.** 8 compétences sur 10 sont sous le seuil après deux soutenances.
  Ce n'est pas le code qui pèche, c'est la démonstration : comparer, justifier, mesurer, et faire parler toute
  l'équipe.
- **Le travail est concentré sur deux personnes.** Tant que ce sera visible, la note de communication restera basse
  pour tous, et très basse pour Oscar et Nicolas.

## 2. Audit de l'état actuel

### 2.1 Le produit

| Fonction | État | Preuve | Reste à faire |
|---|---|---|---|
| S2 : exigences vers SA, liens, spécification | fait | 30/30 analyses jusqu'à la validation sur 6 cas, F1 liens 0,94 (06/10) | re-mesurer sur le code actuel |
| S1 : besoin seul | fait | 5/5 sur IFE et AIDA (06/10) | qualité de la SA générée (F1 fonctions 0,32 en S1, 0,50 en S2) |
| S3 : compléter un modèle, projet déposé | fait | IFE S3 sans erreur Capella nouvelle (07/10) ; vrais projets déposés testés (07/11) | modifications d'éléments importés (R6) |
| Export Capella, validation par Capella | fait | 5/5 copies validées sans erreur (15/10) | **régression à refaire** : l'export a changé depuis le 15/10 |
| Validation humaine, refus commenté, reprise | fait | tests ; démontré le 04/11 | |
| Spécification Word, schémas | fait | tests | |
| Diagrammes Capella natifs | essai, désactivé | relus par capellambse seulement | **ouverture dans Capella** (8 points) |
| Clés en main (lanceurs, clé API, fiche, vidéo) | fait | CI sur machines vierges ; Mac de Simon (04/11) | **installation par un tiers** sous Windows |
| Suivi du quota | fait | tests (en-têtes simulés) | noms réels des en-têtes Mistral |
| Rapport d'usage, note de livraison, questionnaire | fait | tests | livrer au tuteur |
| Sécurité et confidentialité | fait | audit du 08/11 : interface limitée au poste, données sortantes signalées | |

Qualité du code : ruff propre, 427 tests sans réseau, 94 % de couverture, CI verte sous Linux et Windows, aucune
dépendance avec une faille corrigible (pillow bloqué par Streamlit, risque faible et documenté).

**Point faible principal : aucune mesure avec le vrai LLM depuis le 15/10.** Les prompts des agents n'ont pas changé
depuis (les consignes personnalisées ne modifient rien par défaut), mais l'export, l'interface et le contrôle
DCOM_20 ont évolué. Tous nos chiffres datent du 06/10 et du 15/10.

### 2.2 Les critères de réussite fixés en soutenance 1

| Critère | État |
|---|---|
| 1. Modèle SA rouvert sans erreur dans Capella | prouvé le 15/10 (5/5) ; **à reconfirmer** sur le code actuel |
| 2. Chaque exigence reliée à sa fonction source | prouvé (100 % liées, F1 0,94) |
| 3. Aucune écriture sans accord humain | prouvé (graphe, tests, démonstration) |
| 4. Installation reproduite hors ECE par un tiers | **non prouvé** : CI et Mac de Simon seulement |

### 2.3 L'évaluation de l'école (rapport du 08/11)

| Compétence | Équipe (4 membres) | Oscar, Nicolas | Seuil | Ce qui a manqué | Ce qu'il faut montrer |
|---|---|---|---|---|---|
| 0001 Identifier les solutions existantes | 30 % | 0 à 30 % | 60 % | état de l'art jugé insuffisant | état de l'art vérifié, positionnement clair |
| 0002 Comparer les architectures | 65 % | 50 % | 80 % | comparaison argumentée, pas mesurée | **mesure** d'une architecture alternative contre la nôtre |
| 0003 Évaluer les technologies | 55 % | 40 % | 80 % | | grille maturité, pérennité, intégration, avec preuves |
| 0004 Justifier les choix techniques | 35 % | 30 % | 80 % | « justifications pauvres » | chaque choix relié à un besoin, une contrainte et une mesure |
| 0005 Définir une architecture technique | **80 %** | 80 % | 80 % | | garder |
| 0006 Identifier les contraintes techniques | 45 % | 45 % | 80 % | contraintes citées mais peu reliées | contraintes chiffrées et vérifiées une à une |
| 0007 Choisir les composants | 60 % | 60 % | 80 % | | alternatives mesurées |
| 0008 Documenter l'architecture | **60 %** | 60 % | 60 % | | garder |
| 0010 Respecter les exigences | 52 % | 52 % | 80 % | exigences non closes (installation, diagrammes, qualité) | fermer ces exigences avec preuves |
| 0017 Valoriser et communiquer | 15 % | 5 % | non lisible | présentation, répétitions, prise de parole | démonstration réelle, chacun maître de sa partie |

Lecture : les compétences « faire » (0005, 0008) sont acquises ; les compétences « prouver et justifier » ne le
sont pas. La soutenance finale doit être construite sur des **comparaisons mesurées** et sur les **données du
tuteur**, pas sur une description de plus.

### 2.4 L'équipe

- Commits depuis septembre : Simon et Oscar seulement (avec l'assistance de Claude). Les quatre autres membres n'ont
  aucune trace dans le dépôt.
- Le jury interroge chacun sur sa partie, et la communication est notée par personne : Oscar et Nicolas sont à 5 %.
- Risque R4 du journal : identifié depuis la soutenance 2, pas encore traité sur le fond.

### 2.5 Les documents

| Document | État |
|---|---|
| 6 documents de la soutenance 2 | à jour au 04/11, dans les limites de pages ; envoi au mentor **à confirmer** |
| État de l'art | 61 références, mais **7 encore à vérifier** (section 9 : [9], [10], [13], [14], [16], [20], [32]) |
| Note de livraison, questionnaire, notes de version, checklist de recette | prêts |
| Documentation finale (« chapitres vivants » demandés par le guide) | à assembler |
| Attendus de la soutenance finale | **inconnus** : à demander au mentor |

### 2.6 Les cinq risques à traiter d'abord

1. **Compétences non validées** à la soutenance finale (8 sur 10 sous le seuil).
2. **Équipe** : quatre membres sans contribution visible, communication à 5 et 15 %.
3. **Critère 4** jamais prouvé, et livraison au tuteur qui dépend de ce test.
4. **Régression Capella** non vérifiée depuis le 15/10 : une copie refusée par Capella ruinerait la livraison.
5. **Aucune donnée réelle** sur l'usage par un ingénieur : c'est ce qui manque pour montrer la valeur.

## 3. Plan jusqu'au 16/12

Principe : chaque semaine produit une preuve, et chaque membre en porte une, qu'il présentera lui-même.

### Semaine 1 (09 au 15/11) : valider et livrer

| Action | Responsable proposé | Livrable | Fini quand |
|---|---|---|---|
| Point avec le mentor : plan de rattrapage, attendus de la soutenance finale | Simon | compte rendu | plan validé par le mentor |
| Séance de recette (`docs/checklist_v1.md`) | Oscar et Simon | checklist cochée | toutes les lignes B OK, ou limites écrites |
| Installation par une personne hors de l'équipe, sous Windows | Nicolas | temps et blocages notés | critère 4 prouvé |
| Mesures avec le vrai LLM : en-têtes de quota, benchmark AIDA S2 et `aida_liens` | Mathis | tableau dans `docs/benchmark_2026-11-*` | chiffres à jour |
| Tag `v1.0.0`, release, remise au tuteur (rendez-vous mardi 10 ou vendredi 13) | Simon | release GitHub, paquet envoyé | tuteur équipé |

### Semaine 2 (16 au 22/11) : prouver les choix (compétences 0002, 0003, 0004, 0007)

| Action | Responsable proposé | Livrable |
|---|---|---|
| **Mesurer une architecture alternative** : un seul appel au LLM qui produit toute la SA (architecture A de la soutenance 2), sur AIDA S2, 5 essais, mêmes critères (copie valide dans Capella, F1, liens, durée, coût) | Hugo | tableau comparatif chiffré, A contre notre graphe |
| **Comparer deux LLM supplémentaires** sur le même protocole (Groq et Ollama local, pertinent pour la confidentialité Thales) | Mathis | tableau maturité, coût, qualité, confidentialité |
| Grille d'évaluation des technologies (LangGraph, capellambse, Streamlit) avec leurs preuves | Gautier | section du document 3 |
| Vérifier les 7 références douteuses et refaire le positionnement de l'état de l'art | Nicolas | état de l'art corrigé |

### Semaine 3 (23 au 29/11) : contraintes et exigences (0006, 0010)

| Action | Responsable proposé | Livrable |
|---|---|---|
| Chaque contrainte (performance, coût, sécurité, disponibilité, interopérabilité, matériel) mesurée et reliée à un choix | Gautier | tableau contraintes, mesures, choix |
| Améliorer la qualité de la SA générée seule (seuil fixé avec le tuteur), essais mesurés sur 5 runs avec témoin | Hugo et Simon | F1 avant et après |
| Diagrammes natifs activés s'ils ont passé les 8 points | Oscar | version 1.1 |
| Relance du tuteur pour ses retours (rapport d'usage, questionnaire) avant le 30/11 | Simon | données reçues |

### Semaine 4 (30/11 au 06/12) : données du tuteur et documentation finale

| Action | Responsable proposé | Livrable |
|---|---|---|
| Analyse des retours du tuteur : temps de relecture, corrections, avis, gain de temps estimé | Gautier | page de résultats |
| Documentation finale : les 6 documents mis à jour en chapitres, état de l'art, kit de transmission | chaque responsable de document | dossier final |
| Gel du code le 06/12 | Simon | version finale taguée |

### Semaine 5 (07 au 15/12) : soutenance

| Action | Responsable proposé | Livrable |
|---|---|---|
| Support final : une diapositive par preuve, aucun chiffre répété (retour du jury du 04/11) | toute l'équipe | support |
| Démonstration sur la version gelée, plan B prêt | Simon et Oscar | démo répétée |
| Deux répétitions complètes avec questions croisées, chacun sur sa partie | toute l'équipe | 09/12 et 14/12 |

## 4. Décisions à prendre cette semaine

1. **Attribution des actions** : le tableau ci-dessus propose un responsable par action ; chaque membre doit en
   porter au moins une qu'il présentera, sans quoi la note de communication ne remontera pas.
2. **Clé Mistral pour les mesures** : sur le poste d'un membre, ou dans l'environnement de travail de Claude.
3. **Rendez-vous avec le tuteur** : mardi 10 ou vendredi 13, selon sa réponse.
4. **Seuil de qualité de la SA** à demander au tuteur, pour fixer l'objectif de la semaine 3.
