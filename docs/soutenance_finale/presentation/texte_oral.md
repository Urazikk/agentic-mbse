# Texte oral de la soutenance finale (V5)

Créneau : 45 minutes de présentation et de démonstration, puis 15 minutes de questions. Découpage repris de la fiche 314 :
environ 10 minutes de cadrage et d'architecture, 20 minutes de démonstration, 10 minutes de résultats et de
transmission, 5 minutes de marge.

Le texte est un appui, pas à lire mot pour mot. « [clic] » signale une apparition sur la même diapositive : la personne
qui fait défiler suit l'orateur à ce moment-là.

## Répartition

| Orateur | Diapositives | Partie | Durée visée |
|---|---|---|---|
| Mathis | 1 à 6 | ouverture, analyse système, Capella, ARCADIA | 3 min |
| Simon | 7 à 9 | trois mots, situation actuelle, demande de Thales | 2 min |
| Hugo | 10 à 14 | principe, agents IA, architecture, services | 3 min 30 |
| Nicolas | 15 à 17 | orchestrateur, choix de l'IA, livrables | 2 min |
| Gautier | 18 et 19, puis démonstration | trois points de départ, démonstration | 20 min |
| Nicolas | 20 à 22 | critères de réussite, services livrés | 2 min |
| Simon | 23 et 24 | méthode de mesure, chiffres | 2 min 30 |
| Oscar | 25 à 30 | gains, limites, livrables, conclusion | 4 min |

Chacun présente une partie proche de son service fonctionnel : Hugo les agents (SF2), Simon les contrôles et les
mesures (SF3), Gautier la validation par l'ingénieur (SF4) et la démonstration sur son poste, Oscar l'export et les
livrables (SF5), Nicolas l'orchestration (SF6). Mathis (SF1, SF7) ouvre la présentation.

## 1. Agentic MBSE · Mathis

Bonjour. Nous sommes Mathis, Hugo, Simon, Gautier, Oscar et Nicolas. Pendant ce projet de fin d'études, proposé par
Thales, nous avons construit Agentic MBSE : un assistant qui prépare avec l'IA l'analyse d'un système, et qui laisse
toujours le dernier mot à l'ingénieur.

## 2. Sommaire · Mathis

Nous commencerons par le contexte, puis notre solution. Gautier vous la montrera ensuite en démonstration. Nous
finirons par nos résultats et par ce que nous transmettons à Thales.

## 3. Contexte · Mathis

Commençons par le contexte.

## 4. Avant de construire un système, on le décrit · Mathis

Avant de dessiner une pièce ou d'écrire du code, un ingénieur système se pose une question simple : que doit faire le
système, et avec qui échange-t-il ? Prenons l'exemple qui nous suivra toute la présentation : un drone d'inspection.
Un opérateur lui envoie un plan de mission, le drone lui renvoie une vidéo en direct. Répondre précisément à cette
question, c'est ce qu'on appelle l'analyse système.

## 5. Capella, l'atelier des ingénieurs système · Mathis

Chez Thales, cette analyse se fait dans Capella, un logiciel libre créé par Thales. Capella décrit un système en
plusieurs couches liées entre elles. Notre projet en couvre une : l'analyse système. Vous voyez ici le drone, le
système en vert, et son opérateur à gauche. Nous reviendrons sur le détail des fonctions plus tard.

## 6. La méthode ARCADIA, en quatre étapes · Mathis

Capella suit une méthode, ARCADIA, en quatre étapes : le besoin des utilisateurs, l'analyse système, l'architecture
logique, puis l'architecture physique. Thales nous a confié l'étape 2, et elle seule : notre outil n'écrit rien dans
les étapes 3 et 4. Je laisse la parole à Simon.

## 7. Trois mots pour suivre la présentation · Simon

Trois mots reviendront souvent. Une exigence, c'est une phrase qui dit ce que le système doit faire : « le drone doit
détecter un obstacle à plus de 20 mètres ». Une fonction, c'est une action du système : détecter les obstacles. Le
modèle, ce sont toutes les fonctions et ce qu'elles s'échangent. Le point clé, c'est le lien entre l'exigence et la
fonction qui y répond.

## 8. Aujourd'hui, trois documents écrits à la main · Simon

Aujourd'hui, l'ingénieur écrit trois documents à la main : les exigences, le modèle Capella, puis la spécification à
partager. C'est long, parce que chaque document est réécrit l'un après l'autre. Et c'est fragile : quand une exigence
change, la spécification ne suit pas toujours.

## 9. La demande de Thales, nos critères · Simon

Thales nous a demandé de produire l'analyse système à partir d'une idée, d'exigences ou d'un modèle commencé, avec des
exigences reliées chacune à une fonction, une spécification, et un import dans Capella. Le tout en laissant le dernier
mot à l'ingénieur. Pour vérifier que nous y répondons, nous nous sommes fixé quatre critères, que vous retrouverez dans
les résultats. Hugo va vous présenter notre solution.

## 10. Notre solution · Hugo

Passons à notre solution.

## 11. L'IA prépare, l'ingénieur décide · Hugo

Le principe tient en quatre temps. L'IA propose un premier jet. Notre code le vérifie avec des règles automatiques, et
renvoie les erreurs à l'IA pour correction. L'ingénieur décide : il accepte, ou refuse avec un commentaire. Enfin
Capella valide le modèle écrit. Retenez une chose : l'IA n'écrit jamais elle-même dans Capella.

## 12. Agent IA, système agentique · Hugo

Deux notions avant d'aller plus loin. Un LLM, comme Gemini ou Mistral, est une IA qui écrit du texte. Quand on lui
donne un rôle et des consignes précises, on obtient un agent IA, spécialisé dans une seule tâche. Plusieurs agents,
enchaînés par un orchestrateur, forment un système agentique. C'est ce que nous avons construit.

## 13. Comment c'est construit · Hugo

Voici le chemin d'une analyse. L'outil lit l'entrée, puis deux agents IA proposent l'analyse système et les exigences.
[clic] Notre code contrôle la proposition avec 24 règles. En cas d'erreur, il la renvoie à l'IA. Puis l'ingénieur
valide. S'il refuse avec un commentaire, une nouvelle proposition est faite. [clic] Après son accord seulement, le
modèle est écrit sur une copie, Capella le contrôle, et un troisième agent rédige le document Word.

## 14. Les huit services de l'outil · Hugo

Nous avons découpé l'outil en huit services, un responsable chacun. Cinq suivent le chemin de l'analyse : lire les
entrées, proposer, contrôler, faire valider, exporter. [clic] Un sixième orchestre l'ensemble et garde un journal.
[clic] Les deux derniers suivent le coût de l'IA et permettent d'installer l'outil hors de l'école. Nicolas va vous
parler de l'orchestrateur.

## 15. Trois agents IA, un orchestrateur · Nicolas

Notre système compte trois agents IA : un pour l'analyse système, un pour les exigences, un pour la spécification
Word. Au-dessus, l'orchestrateur. Ce n'est pas une IA, c'est du code. Nous l'avons voulu ainsi : un programme fixe
garantit qu'aucun agent ne peut contourner la validation de l'ingénieur.

## 16. Quelle IA ? · Nicolas

Pour l'IA, nous avons d'abord utilisé Mistral, conseillé par Thales. Fin novembre, son accès gratuit a pris fin, et
nous n'avions pas de clé payante. Nous sommes passés à Gemini Flash-Lite, gratuit et rapide, après l'avoir comparé
sur les mêmes cas. L'IA se change sans toucher au code : Thales pourra brancher une IA installée chez elle.

## 17. Ce que l'ingénieur obtient · Nicolas

À la fin, l'ingénieur obtient trois choses : un modèle Capella qu'il peut ouvrir et modifier, comme cette vue du drone
produite par l'outil ; une spécification Word prête à relire ; et des exigences reliées chacune à sa fonction. Gautier
va vous le montrer en direct.

## 18. Démonstration · Gautier

Place à la démonstration.

## 19. Trois points de départ · Gautier

L'outil accepte trois points de départ : une simple idée, des exigences, ou un modèle Capella déjà commencé. Je vais
partir des cinq exigences du drone.

Déroulé prévu (fiche 314, D1 et D2) :
1. Coller les 5 exigences du drone et lancer l'analyse ; pendant le travail des agents, commenter les étapes qui
   s'affichent.
2. Montrer la proposition : fonctions, échanges, exigences reliées, anomalies signalées.
3. Refuser avec un commentaire, puis montrer la nouvelle proposition.
4. Valider et exporter ; ouvrir le modèle dans Capella, puis la spécification Word.
5. Si le temps le permet : le départ d'un modèle commencé (S3) ou le mode sans réseau.

En cas d'échec en direct, annoncer clairement le passage à la démonstration enregistrée.

## 20. Résultats · Nicolas

Voyons maintenant nos résultats.

## 21. Nos quatre critères de réussite · Nicolas

Revenons aux quatre critères du début. Le modèle produit s'ouvre dans Capella, qui le valide avec ses propres règles.
Chaque exigence est reliée à sa fonction : notre contrôle renvoie à l'IA toute exigence oubliée. Rien n'est écrit sans
l'accord de l'ingénieur, vous l'avez vu en démonstration. Et l'outil a été installé hors de l'école par une autre
personne. [À confirmer avant de le dire : installation par le tuteur, le document 310 la donne « non testée » au 11/12.]

## 22. Les huit services, livrés · Nicolas

Les huit services promis sont livrés. Un seul porte une réserve : le suivi du coût de l'IA ne lit pas les limites de
quota chez tous les fournisseurs. Simon va vous expliquer comment nous avons mesuré la qualité.

## 23. Comment nous avons mesuré · Simon

Pour mesurer la qualité, nous utilisons des cas publics dont on connaît le corrigé. On compare la proposition de l'IA
au corrigé, comme une copie d'examen. Ici, l'IA a relié trois exigences sur quatre à la bonne fonction : la note est de
0,75. Comme l'IA ne répond jamais deux fois pareil, nous retenons la moyenne de cinq essais.

## 24. Nos résultats chiffrés · Simon

Sur la justesse des liens entre exigences et fonctions, nous obtenons 0,92, pour une cible de 0,90. [clic] Les 17
analyses lancées sont toutes arrivées jusqu'à la relecture. [clic] Une analyse prend environ 52 secondes. [clic] Elle
ne coûte rien : nous utilisons l'offre gratuite de Gemini. [clic] Enfin, 19 des 24 exigences du projet sont prouvées
par un test ou une mesure datée ; le détail est dans le cahier de recette. Oscar va conclure.

## 25. Ce que l'ingénieur y gagne · Oscar

Qu'est-ce que cela change pour l'ingénieur ? À la main, une analyse comme celle du drone prend environ une journée.
Avec l'outil, il faut une minute de calcul, puis environ une heure de relecture. C'est plus rapide, c'est cohérent,
parce que les exigences, le modèle et le Word viennent de la même analyse, et c'est traçable, parce que chaque
exigence est reliée à sa fonction. Ce sont des estimations de l'équipe, pas des mesures faites chez Thales.

## 26. Les limites que nous assumons · Oscar

L'outil a des limites. La relecture reste indispensable : l'IA peut se tromper sur le sens métier. Les données
confidentielles demandent une IA installée chez Thales. Nous ne couvrons qu'une étape d'ARCADIA, comme demandé. Et nos
mesures avec Gemini sont à compléter, notamment cinq essais complets dans Capella.

## 27. Transmission · Oscar

Pour finir, ce que nous transmettons.

## 28. Ce que nous livrons · Oscar

Nous livrons Atelier MBSE 2.4 : une application Windows, une version web sous Docker, et le code source. Côté
documents : les quinze documents du projet, un guide d'utilisation et un kit de transmission pour reprendre le projet.

## 29. Ce que l'outil apporte à Thales · Oscar

Pour Thales, l'essentiel est là : l'ingénieur système ne part plus d'une page blanche. Il relit et décide, au lieu de
tout saisir. Selon nos hypothèses, cela représente environ six heures et 330 euros par analyse, soit autour de
15 000 euros par ingénieur et par an, à raison d'une analyse par semaine. Ce sont des gains théoriques, que Thales
pourra vérifier sur ses propres projets.

## 30. Merci · Oscar

Merci pour votre attention. Nous sommes prêts à répondre à vos questions.
