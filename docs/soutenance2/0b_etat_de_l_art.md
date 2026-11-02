# État de l'art : Agentic MBSE, assistance à l'analyse système ARCADIA sous Capella

PFE Technique 2026, livrable L02, **mise à jour du 25/10/2026** (version précédente : 23/09/2026, 38 références).
Équipe : Mathis Leitao, Hugo Bassaget, Simon Gallais, Gautier Deplanque, Oscar Schwartz, Nicolas Cottez. Sujet
proposé par Thales, ECE Paris.

**Ce qui change depuis le 23/09.** (1) Le projet n'est plus un agent unique : trois agents spécialisés (SA,
Exigences, documentaire) dans un graphe LangGraph déterministe, avec réparation de forme, contrôles, validation par
les règles de Capella et validation humaine (sections 1 et 4). (2) Les références [1] à [38] ont été revérifiées le
25/10 ; corrections et doutes signalés en section 9. (3) Ajouts demandés par le jury : 23 travaux de 2024 à 2026
[39-61], une comparaison d'architectures sur critères (4.4), un tableau de positionnement « ce que fait chaque
solution / ce que nous faisons en plus » (6). (4) « Évaluation envisagée » devient « Évaluation réalisée » avec nos
mesures (7).

Méthode de la mise à jour : recherche web du 25/10/2026 ; sources primaires (article, page éditeur, documentation)
quand elles existent. Pour plusieurs articles récents, seuls le résumé et la notice étaient accessibles : leurs
chiffres sont marqués « (résumé) » et sont à vérifier sur le texte intégral avant d'être cités à l'oral. Une
absence est écrite « non trouvé », jamais « n'existe pas ».

## 1. Contexte et périmètre

Chez Thales, l'ingénierie système s'appuie sur la méthode ARCADIA et l'outil Capella. Le projet aide l'ingénieur ou
l'architecte système sur une étape précise : l'**analyse système (SA)**, c'est-à-dire capacités, fonctions
(décomposées sur deux niveaux), échanges fonctionnels, chaînes fonctionnelles et allocation au système ou aux
acteurs, plus les exigences système reliées à leur fonction source et la spécification. Le tuteur limite le travail
à la couche SA : ni LA ni PA ne sont générées. Cadrage du 28/09 : une capacité est décrite par des chaînes qui
appellent des fonctions et des échanges ; les exigences non fonctionnelles sont des « Constraints » Capella ; Capella
7.0 convient ; l'ingénieur adapte ensuite le modèle dans Capella.

Trois scénarios d'entrée sont traités : S1 consigne seule, S2 exigences seules (première tranche livrée), S3 modèle
SA existant à compléter.

**Évolution par rapport au 23/09.** La version précédente retenait un agent unique et traitait le multi-agents en
perspective, à condition d'un gain mesuré. Le découpage actuel a été fait pour la **traçabilité et la correction
ciblée** : une anomalie sur une exigence ou un lien ne relance que l'agent Exigences, une anomalie de structure
relance l'agent SA ; l'agent documentaire rédige la prose de la spécification à partir de l'état approuvé seulement.
Ce découpage n'a **pas** été comparé à un agent unique sur les mêmes cas : c'est une mesure qui reste à faire (8).

> **Question directrice (mise à jour).** Une chaîne de trois agents LLM spécialisés, orchestrée par un graphe
> déterministe, encadrée par des contrôles automatiques, les règles de validation de Capella et une validation
> humaine, peut-elle produire un modèle SA qui s'ouvre sans erreur dans Capella, où chaque exigence est reliée à sa
> fonction source, sans aucune écriture sans accord de l'ingénieur ?

## 2. MBSE et méthode ARCADIA

Le MBSE structure exigences, conception et vérification autour de modèles [1]. ARCADIA, conçue par Thales [2, 3],
distingue analyse opérationnelle (OA), analyse système (SA), architecture logique (LA) et physique (PA). Au niveau SA,
le système est une boîte noire : services attendus et interactions avec les acteurs. Capella, outil open source de la
fondation Eclipse, met en œuvre cette méthode [8] ; Obeo en est le principal partenaire industriel [9].

| Élément SA | Rôle | Dans le projet |
|---|---|---|
| Système et acteurs | Système étudié et entités externes | Allocation de chaque fonction feuille |
| Capacité | Service que le système doit rendre | Décrite par une ou plusieurs chaînes |
| Fonction système | Action attendue du système ou d'un acteur | Deux niveaux de décomposition |
| Échange fonctionnel | Ce qui circule entre deux fonctions | Relie deux fonctions feuilles (règle Capella DCOM_20) |
| Chaîne fonctionnelle | Parcours de fonctions et d'échanges | Échanges déduits par le code |
| Exigence | Entrée, traçable vers les éléments | Lien typé « Fonction source » |
| Contrainte (*Constraint*) | Exigence non fonctionnelle | Allouée au système, à une capacité, une chaîne ou une fonction |

Pour la qualité des exigences d'entrée, ISO/IEC/IEEE 29148 [4], le guide INCOSE [5] et EARS [6] restent les repères.
SysML v2 [7] offre une notation textuelle exploitable par un LLM. Depuis le 23/09, Obeo a précisé sa feuille de
route : *Capella for SysON*, initiative open source qui exprime ARCADIA dans SysML v2 avec une bibliothèque dédiée,
développée avec Thales [9, 60]. Les méthodes LLM démontrées sur SysML v2 (section 3) ne s'appliquent donc pas encore
au métamodèle Capella actuel, mais pourraient s'en rapprocher.

## 3. LLM et ingénierie système

### Exigences

Une étude de 2026 [10] propose une méthode d'intégration et d'évaluation des LLM en ingénierie des exigences (DOI non
revérifié, voir 9). Jama Connect Advisor [11] et IBM RQA [33] notent la qualité des exigences (règles INCOSE, EARS) :
qualité rédactionnelle, pas de modèle. Pour la **traçabilité**, Norheim et de Weck (MIT, IAC 2024) rapprochent
exigences et modèle de conception spatial par plongements [54] ; TraceLLM [55] obtient un rappel de 60 à 70 % et un F2
de 0,6 à 0,7 et juge ce niveau insuffisant sans supervision humaine. MARE [20] (5 agents : parties prenantes,
collecteur, modélisateur, vérificateur, rédacteur ; arXiv 05/2024) annonce +15,4 % de modèles d'exigences corrects
par rapport à l'état de l'art.

### Modèles Capella et ARCADIA

- **Timperley et al. 2025** [12] reste le travail publié le plus proche : un LLM génère architecture, fonctions,
  modes et composants d'un engin spatial à partir d'exigences, versés dans Capella par un pont Python. Référence
  revérifiée (J. of Engineering Design 36(4):550-570) ; ses résultats détaillés n'ont pas pu être relus.
- **Cruz, Barata, Nascimento (ISAE-SUPAERO)** [39] comparent quatre intégrations LLM-Capella (import CSV, scripts
  Python générés, agent ReAct LangGraph, outils MCP) sur l'**analyse opérationnelle** et concluent que le choix
  d'intégration conditionne les capacités de l'assistant (résumé ; date non trouvée).
- **Capella Days 2026** (03/12/2026) programme un exposé « Automation and LLM Use in Capella Modeling » [40] : la
  communauté Capella s'empare du sujet, rien n'est encore publié.

### Modèles SysML (travaux 2024-2026)

| Travail | Apport | Résultat ou limite |
|---|---|---|
| NPS, Longshore et al. 2024 [13] | LLM et RAG pour créer, modifier, interroger des modèles SysML v2 | Erreurs variées ; RAG utile |
| Apvrille, Sultan (Télécom Paris), MODELSWARD 2024 [51] | Diagrammes SysML depuis une spécification | Besoin d'une base de connaissances et d'une boucle de rétroaction automatique |
| SysMBench, Jin et al. 2025 [52] | 151 scénarios exigences vers modèle, 17 LLM | Meilleur SysMEval-F1 : 62 % |
| Wang et al. (Beihang), Internetware 2025 [53] | Modèles comportementaux, 107 modèles | Syntaxe respectée ; F1 95 % (activités) mais 50 % (séquences) |
| SysTemp (Siemens DISW, LIRIS), arXiv 06/2025 [46] | Multi-agents, gabarit puis complétion et validation | Chiffres non lus |
| Cibrián et al., *Computers in Industry* 2025 [47] | RAG + validation par la grammaire ANTLR officielle | La combinaison fait mieux que chaque composant seul |
| MAS4SysML, JoVE 05/2026 [50] | 4 agents, validation officielle pendant la génération | Résultats non lus |
| NEXUS, ICML 2026 [48] | Extraction en **JSON**, construction avec compilateur dans la boucle, agent de vérification, humain à chaque étape | 100 % de validité syntaxique contre 38 % en un appel, 8 documents (résumé) |
| LaVoie et al., arXiv 07/2026 [49] | Boucle générer-vérifier-réparer guidée par un vérificateur de conformité | 51,16 % de conformité en un appel, 100 % avec la boucle, 151 × 4 LLM (résumé) |
| Zhang et al., AsiaSim 2025 [15] ; Gadewadikar et al., CSER 2025 [14] | Jeu de modèles pour l'IA générative ; outil de génération de modèles | Voir 9 pour [14] |

Une étude cartographique de 2026 sur les LLM en ingénierie dirigée par les modèles [56] relève que **42 % des études
n'ont aucun point de comparaison** (baseline).

### Limites

La feuille de route MBSE Co-Pilot [16] identifie confiance et validation comme verrous. Les travaux récents
convergent : (1) un appel unique plafonne (38 à 62 % selon le banc [48, 49, 52]) ; (2) une syntaxe correcte ne garantit
pas le sens [49, 53] : un JSON valide peut décrire un mauvais modèle ; (3) les gains viennent d'un **vérificateur
automatique dans la boucle** et d'une représentation intermédiaire [47-49]. La revue par l'ingénieur reste
nécessaire. Le risque de mémorisation d'un modèle public par le LLM et la difficulté d'apparier des modèles de
granularités différentes restent valables (section 7).

### Contraintes de déploiement

Choix réalisé : **Mistral** (consigne du tuteur), `codestral-latest` sur l'offre gratuite, sortie JSON forcée [59],
LangChain pour les connecteurs [25] ; Ollama local branché pour les données non publiques. Seul appel sortant : le
LLM ; les uuid Capella des éléments importés ne sont jamais envoyés (-40 % de tokens en S3). Seuls des cas publics
(IFE, AIDA, drone de l'équipe) ont été envoyés au LLM.

## 4. Agents et orchestration

### 4.1 Flux contrôlé et agents

Un agent associe un LLM, des outils et une boucle de décision ; ReAct [18] alterne raisonnement et action. Anthropic
distingue les *workflows*, dont les chemins sont fixés par le code, des agents qui dirigent eux-mêmes leur processus,
et recommande la solution la plus simple qui fonctionne [38]. Notre enchaînement est un workflow : qualification des
entrées, aiguillage S1/S2/S3, agent SA, agent Exigences, réparation de forme, contrôles, pause humaine, boucle de
correction bornée, export Capella puis agent documentaire, **depuis l'état approuvé uniquement**.

Parcours actuel (remplace la figure 1 du 23/09, schéma complet dans `5_architecture_consolidee.md`) :

```
Entrées (consigne, exigences, document, projet Capella)
  -> qualifier -> agent SA -> agent Exigences -> réparation de forme -> contrôles SF3
       ^                                                                 |
       |-- anomalie (correction ciblée, bornée) <------------------------|
       |-- refus commenté de l'ingénieur <-- validation humaine (interrupt) <-- conforme
                                                   | accord
                                                   v
  export capellambse sur une COPIE -> validation capellac (règles Capella) -> agent documentaire
  -> modèle SA + spécification (.md, .docx)
```

### 4.2 Un agent ou plusieurs

Plusieurs rôles augmentent coûts, latence et difficulté à attribuer une erreur [19]. MARE [20], MetaGPT [21] et
Elicitron [22] montrent l'intérêt de rôles séparés hors ARCADIA. La taxonomie MAST (NeurIPS 2025) recense 14 modes
d'échec des systèmes multi-agents, surtout liés à la conception du système, au désalignement entre agents et à la
vérification de fin de tâche [57]. Notre choix limite ces risques : peu d'agents, rôles disjoints, contrat unique
(`EtatSRD`, pydantic), ordre fixé par le code, vérification faite par du code et par Capella, pas par un agent.

### 4.3 Outils d'orchestration

LangGraph décrit les étapes en graphe, conserve un état et permet des interruptions pour validation humaine [23, 24] ;
la reprise s'appuie sur un checkpoint SQLite. AutoGen est en maintenance depuis octobre 2025, Microsoft oriente vers
Agent Framework (version 1.0 annoncée en avril 2026, source secondaire) [26, 27]. CrewAI [28] reste une alternative
non retenue (4.4). MCP standardise l'accès aux outils [29], notamment autour de Capella [30] ; il ne fournit pas les
règles sémantiques ARCADIA.

### 4.4 Comparaison d'architectures

| Architecture | Principe | Avantages | Risques | Appuis |
|---|---|---|---|---|
| **(a) LLM unique, un appel** | Tout le modèle (SA, exigences, liens) en une réponse | Simple, peu coûteux | Aucune correction ; réponse longue coupée (rencontré : `LengthFinishReasonError`) ; plafond mesuré | 38 % [48], 51 % [49], F1 ≤ 62 % [52] |
| **(b) LLM écrit le format natif** | XML Capella ou SysML textuel produit par le LLM | Pas de traduction | XML Capella : identifiants, références croisées `.capella`/`.aird`, règles de l'outil ; une erreur rend le projet inouvrable. En SysML textuel, un analyseur permet la boucle (100 % de conformité [49]) ; pour le XML Capella, aucune étude trouvée | [47, 49] |
| **(c) Agents autonomes** (CrewAI, AutoGen) | Les agents choisissent ordre, outils, arrêt | Souple, exploratoire | Modes d'échec MAST [57] ; coût et durée non bornés [38] ; un agent peut contourner la validation humaine (critère 3) | [38, 57] |
| **(d) Graphe déterministe, JSON validé, écriture par le code, validation humaine** (notre choix) | Nœuds fixés par le code, agents à sortie JSON contrôlée, contrôles, `interrupt()`, écriture `capellambse` sur copie, validation `capellac` | Étapes testables et remplaçables ; correction ciblée ; aucune écriture sans accord | Plus d'appels que (a) ; JSON non garanti sur schémas complexes [58], d'où la réparation de forme ; dépendances jeunes | Motif de [47-49] ; workflows [38] |
| **(e) RAG sur modèles existants** | Le LLM reçoit des modèles proches retrouvés dans une base [17] | Ancrage sur les patrons maison | Peu de modèles SA publics ; base Thales à indexer localement ; seul, ne garantit pas la validité [47] | [13, 17, 47] ; combinable avec (d) |

**Grille sur critères objectifs.** Notes de 1 (faible) à 5 (fort). Pour (a), (b), (c), (e) la note s'appuie sur la
littérature citée, pas sur nos mesures ; pour (d) sur nos mesures (section 7).

| Critère (comment on le juge) | (a) | (b) | (c) | (d) | (e) | Argument principal |
|---|---|---|---|---|---|---|
| Fiabilité (modèle validé par Capella) | 1 | 2 | 2 | **5** | 3 | Un appel : 38-62 % [48, 49, 52] ; (d) : 30/30 runs validés, 5/5 copies sans erreur Capella |
| Traçabilité (exigence vers fonction contrôlée) | 2 | 2 | 2 | **5** | 3 | (d) : exigence omise signalée, liens typés « Fonction source », F1 liens 0,94 ; ailleurs, liens sans mesure publiée [41] |
| Contrôle humain (aucune écriture sans accord) | 3 | 2 | 1 | **5** | 3 | (d) : export accessible seulement après accord, revérifié dans le nœud d'export (tests) |
| Coût (appels, tokens) | **5** | 4 | 1 | 3 | 3 | (d) : 2,8 à 6 appels, 11 000 à 100 000 tokens par run, offre gratuite |
| Maintenabilité | 4 | 2 | 2 | **5** | 2 | (d) : un nœud par SF remplaçable, 346 tests sans réseau |
| Maturité des briques | 4 | 3 | 3 | 4 | 3 | LangGraph et `capellambse` en production mais jeunes (versions figées) |
| Intégration Capella | 2 | 1 | 2 | **5** | 2 | (d) : écriture `capellambse`, import et validation `capellac`, reprise S3 |
| Confidentialité | 3 | 3 | 2 | **4** | 3 | (d) : local, seul appel sortant le LLM, uuid non envoyés, Ollama possible |
| **Total (sur 40)** | 24 | 19 | 15 | **36** | 22 | (d) ne perd que sur le coût |

## 5. Solutions existantes

Tableau 2 mis à jour (documentation publique ; « annoncé » = décrit par l'éditeur, non vérifié par l'équipe ; « non
documenté » ne prouve pas une absence).

| | AI for Capella (Obeo) [30, 61] | IBM AI Hub, agent MBSE [41, 42] | CATIA Magic 2026x (Dassault) [34, 45] | Jama Advisor [11] / DOORS Next RQA [33] | Ansys SAM 2026 R1 [43] | cameo-mcp-bridge [32] |
|---|---|---|---|---|---|---|
| ARCADIA / Capella | Oui | Non (SysML, Rhapsody) | Non (SysML v2) | Non | Non (SysML v2) | Non (Cameo) |
| Modification du modèle par IA | Annoncée (MCP, API) | Oui : acteurs, cas d'utilisation, diagrammes | Annoncée : architecture candidate générée | Sans objet | Non (aide sur les manuels) | Décrite |
| Fonctions, échanges, chaînes SA | Non documenté | Hors ARCADIA | Hors ARCADIA | Sans objet | Sans objet | Hors ARCADIA |
| Exigences liées au modèle | Non documenté | Oui (traçabilité annoncée) | Non documenté | Qualité seulement | Non | Non documenté |
| Validation humaine | Annoncée (« ingénieurs en contrôle ») | Non documentée | Non documentée | Suggestions | Sans objet | Non documentée |
| Accès | Payant (depuis fin juillet 2026) | Payant (watsonx) | Payant | Payant | Payant | Libre (dépôt non retrouvé, voir 9) |

**AI for Capella** (Obeo) : depuis fin juillet 2026, offre commerciale qui expose une sélection de fonctions de Capella
à l'assistant choisi par le client (Claude, Mistral, modèle local...) via MCP, avec un profil lecture seule [30, 61].
Le webinaire du 24/09/2026 a eu lieu (rediffusion disponible [31]) ; il présente analyse d'architecture, édition de
modèles, documentation et aide à la vérification, « ingénieurs en contrôle » (affirmation de l'éditeur). C'est une
**couche d'accès** au modèle, pas un assistant SA : méthode SA, contrôles ARCADIA et évaluation mesurée restent non
documentés.

**IBM** (décembre 2025) : l'agent *MBSE use case discovery* d'Engineering AI Hub 1.1 lit des exigences, en tire
acteurs et cas d'utilisation et crée les éléments liés dans Rhapsody [41, 42]. C'est la solution du marché la plus
proche de notre S2, mais sur SysML et sur les cas d'utilisation, sans analyse fonctionnelle.

**Dassault Systèmes** : CATIA Magic 2026x intègre un assistant qui génère une architecture candidate SysML v2, affinée
par le compagnon virtuel LEO (annonce de février 2026) [34, 45] ; l'éditeur défend par ailleurs une approche hybride
(TAL, ontologies, IA générative), un LLM « pur » étant jugé sujet aux hallucinations, et des traitements
« déterministes, explicables, auditables » [44].

**Écriture du modèle.** `capellambse` [35] lit et écrit les modèles sans lancer Capella, sans mettre à jour les
diagrammes `.aird` ; Python4Capella [36] s'exécute dans Capella. Le point à vérifier du 23/09 est levé : la copie
écrite est importée et **validée par les règles de Capella** en ligne de commande (`capellac`), sans fenêtre.

## 6. Synthèse et positionnement

Les briques existent (LLM, MCP, orchestration, bibliothèques d'accès), et la recherche SysML v2 converge vers notre
motif. **À notre connaissance, d'après les sources publiques consultées**, aucune solution évaluée ne produit la couche
SA d'ARCADIA jusqu'à un modèle Capella validé par Capella, exigences reliées et mesurées. Tableau de positionnement :

| Solution | Ce qu'elle fait | Ce que nous faisons en plus | Preuve |
|---|---|---|---|
| AI for Capella (Obeo) [30] | Donne à un assistant générique l'accès à Capella (MCP) | Méthode SA explicite (2 niveaux, chaînes, capacités, contraintes), contrôles ARCADIA, écriture sur copie, validation par les règles Capella, accord humain avant écriture | 5/5 copies Drone S2 sans erreur Capella (15/10) ; tests : export inaccessible sans accord |
| Cruz et al. (ISAE) [39] | Compare 4 intégrations LLM-Capella sur l'OA | Couche SA complète, évaluée sur 3 cas publics avec référence | 30/30 runs validés sur 6 cas (06/10) |
| Timperley et al. [12] | Génère une architecture spatiale versée dans Capella | Boucle de correction fondée sur les anomalies, exigences reliées aux fonctions | F1 liens 0,94 sur `aida_liens` |
| IBM AI Hub [41] | Exigences vers acteurs et cas d'utilisation (SysML, Rhapsody) | Analyse fonctionnelle ARCADIA (fonctions, échanges, chaînes), lien « Fonction source » mesuré par F1 | Comparateur rappel/précision/F1 face à une référence |
| CATIA Magic 2026x [34, 45] | Architecture candidate SysML v2 | Capella, LLM gratuit, exécution locale, reprise d'un modèle existant (S3) | IFE S3 : 0 erreur nouvelle sur le modèle officiel (07/10) |
| NEXUS [48], LaVoie [49], Cibrián [47] | Boucle générer-vérifier-réparer pour SysML v2 | Même principe transposé à Capella, le **vérificateur final étant Capella lui-même** ; règles Capella traduites en anomalies corrigibles | DCOM_20 : Drone S2 de 0/3 à 5/5 runs sans erreur Capella |
| Jama Advisor, IBM RQA [11, 33] | Qualité rédactionnelle des exigences | Exigences rattachées au modèle ; exigences fournies conservées mot pour mot (S2) | Contrôles `EXIGENCE_FOURNIE_MODIFIEE`, `EXIGENCE_FOURNIE_ABSENTE` |

**Plus-value, sans exagération.** Trois points nous distinguent : (1) la **couche SA ARCADIA complète** générée
jusqu'à Capella, là où les travaux Capella publiés traitent l'OA [39] ou une architecture [12] ; (2) la **validation
par Capella dans la boucle**, qui a révélé une règle invisible pour nos contrôles et l'a fait corriger automatiquement ;
(3) une **mesure reproductible** (F1, 5 runs, témoin), ce qui manque à 42 % des études du domaine [56]. Ce que nous ne
faisons pas : diagrammes, couches OA/LA/PA, évaluation par des ingénieurs Thales, comparaison avec un agent unique.

## 7. Évaluation réalisée

### Cas de référence

Les références ne sont plus le seul drone prévu le 23/09 : **IFE** (modèle officiel Capella [37]) et **AIDA** (drone de
l'IRT Saint Exupéry, CC BY-SA 4.0, 27 vraies exigences système) ; le cas drone de l'équipe sert aux démonstrations
(sans référence, pas de F1). Aucun modèle officiel ne relie exigences et fonctions SA : la référence des liens
d'AIDA (17 exigences notées sur 27) a été construite par l'équipe et validée par Simon le 25/09. Le cas `aida_liens`
donne la SA complète en entrée pour mesurer l'agent Exigences seul.

### Méthode

Benchmark `benchmark.graphe` : chaîne complète jusqu'à la pause humaine, `codestral-latest`. Depuis le 06/10,
**5 runs minimum par cas et un témoin relancé le même soir** : une série de 3 runs avait conduit à conclure à tort
qu'une modification ne dégradait pas AIDA S2. Rappel, précision et F1 des fonctions (Système seulement, échanges
appariés un pour un) et des liens (un lien vers une sous-fonction compte pour la fonction de référence de son ancêtre).

### Résultats (code livré, 06/10 et 15/10)

| Critère prévu le 23/09 | Mesure | Résultat |
|---|---|---|
| Validité | Validation atteinte ; erreurs des règles de Capella | 30/30 runs sur 6 cas (06/10) ; Drone S2 : 5/5 copies, **0 erreur Capella** (15/10) ; IFE S3 : 0 erreur nouvelle (le modèle officiel en a 128 avant tout export) |
| Fidélité | F1 fonctions face à la référence | AIDA S2 0,50 ; IFE S3 0,49 ; AIDA S1 0,32 ; IFE S1 0,16 |
| Traçabilité | F1 des liens exigence-fonction ; exigences liées | **`aida_liens` 0,94** (5/5) ; AIDA S2 bout en bout 0,29 ; 100 % des exigences liées |
| Effort | Corrections, appels, durée | 0,6 à 3 corrections, 2,8 à 6 appels, 27 s à 4 min 30 par run |
| Stabilité | Variation entre runs | F1 liens AIDA S2 de 0,15 à 0,56 d'une série à l'autre : écarts de moins de 0,3 non concluants |

**Ce que les mesures montrent sur l'architecture.** Demander au LLM les échanges des chaînes, ou les lui montrer en
correction, a produit des SA de 100 à 200 fonctions dans 5 runs sur 13, contre 0 sur 10 avant et 0 sur 5 une fois ces
échanges déduits par le code : ce qui est déterministe doit être fait par le code. Tous les échecs codestral venaient
d'un même écart, désormais réparé sans appel.

**Limites.** F1 fonctions modeste en S1 (la référence n'est qu'une SA correcte parmi d'autres) ; F1 liens bout en
bout faible en S2, car il dépend de la SA générée ; effort de l'ingénieur non mesuré face à une construction
manuelle ; test de mémorisation (cas reformulé) non fait ; comparaison avec un LLM sans contrôle non faite ;
validation Capella testée sous Windows seulement.

## 8. Perspectives

- **Point de comparaison** : lancer `benchmark/run.py` (réponse brute en un appel, architecture (a)) sur les mêmes cas,
  puis un agent unique face aux trois agents, pour mesurer ce qu'apporte notre architecture.
- **Mémorisation** : variante reformulée d'AIDA (exigences reformulées, éléments renommés).
- **Effort** : séance chronométrée avec un ingénieur, construction manuelle contre relecture.
- **Diagrammes** dans le `.aird`, et connecteur MCP vers Capella si AI for Capella devient accessible [30].
- **RAG local** sur des modèles Thales (architecture (e)), sans sortie de données.
- Analyse opérationnelle en amont ; qualité des exigences d'entrée [4, 5, 6]. LA et PA restent hors périmètre.

## 9. Vérification des références du 23/09

| Réf. | Statut au 25/10 |
|---|---|
| [9] Obeo, blog | Page non retrouvée par la recherche ; orientation confirmée par [60] (Capella for SysON, avec Thales). Ouvrir le lien avant de citer |
| [10] DOI 10.1016/j.dte.2026.100098 | Titre et DOI non retrouvés par la recherche : **à vérifier** |
| [12] Timperley et al. | Confirmé (J. of Engineering Design 36(4):550-570, 2025, pont Python vers Capella) ; résultats détaillés non relus |
| [13] NPS | Le lien pointe vers SYM-AM-24-138 (R. Longshore seul, « ...to Modify and Query MBSE Models », 21/08/2024) ; le titre cité correspond à la présentation du 08/05/2024 (Longshore, Bell, Madachy). **Aligner titre et lien** |
| [14] Gadewadikar et al. | Volume CSER 2025 confirmé (Springer, 2026) ; chapitre non vu ; même auteur confirmé sur l'assistant SELMA (MITRE). À vérifier |
| [15] Zhang et al. | Confirmé : AsiaSim 2025, Springer Nature Singapore, 2026 |
| [16] MBSE Co-Pilot | Confirmé, mais **année à corriger** : W. Zhang, C. Cockburn, M. Henshaw et al., Systems Engineering 29(1):20-33, 2026 |
| [20] MARE | Confirmé (arXiv:2405.03256, 05/2024) ; +15,4 % dans le résumé ; les chiffres 23,9 % et 0,6 % cités le 23/09 ne figurent pas dans le résumé : vérifier dans le texte |
| [26] AutoGen | Confirmé : maintenance depuis octobre 2025, successeur Agent Framework [27] |
| [30, 31] AI for Capella | Confirmé ; offre commerciale depuis fin juillet 2026 ; webinaire du 24/09 passé, rediffusion |
| [32] cameo-mcp-bridge | Dépôt **non retrouvé** par la recherche : référence douteuse, ouvrir le lien ou retirer |
| [33] IBM RQA | Confirmé (Watson NLP, indicateurs INCOSE) |
| [34] Dassault | Page d'événement confirmée ; complétée par le communiqué de février 2026 [45] |
| Autres | [1]-[8], [11], [17]-[19], [21]-[25], [27]-[29], [35]-[38] : non remis en cause ; [35] dépôt aussi publié sous DSD-DBS, version 0.8.1 |

## Références

Consultées le 23/09/2026 pour [1]-[38], revérifiées le 25/10/2026 (section 9) ; [39]-[61] consultées le 25/10/2026.

1. S. Friedenthal, A. Moore, R. Steiner, *A Practical Guide to SysML*, 3e éd., Morgan Kaufmann, 2014.
2. J.-L. Voirin, *Model-based System and Architecture Engineering with the Arcadia Method*, ISTE / Elsevier, 2017.
3. P. Roques, *Systems Architecture Modeling with the Arcadia Method*, ISTE / Elsevier, 2017.
4. ISO/IEC/IEEE 29148:2018, *Requirements engineering*.
5. INCOSE, *Guide to Writing Requirements*, version 4, 2023.
6. A. Mavin et al., *Easy Approach to Requirements Syntax (EARS)*, IEEE RE, 2009. https://doi.org/10.1109/RE.2009.9
7. OMG, *Systems Modeling Language v2.0*. https://www.omg.org/spec/SysML/2.0
8. Écosystème Eclipse Capella, présentation et fonctionnalités. https://mbse-capella.org/features.html
9. Obeo, *Obeo Strengthens Its Commitment to the Future of Capella*. https://blog.obeosoft.com/obeo-strengthens-its-commitment-to-the-future-of-capella (voir 9)
10. *Integrating the capabilities offered by large language models into the requirements engineering process*, 2026, article 100098. https://doi.org/10.1016/j.dte.2026.100098 (à vérifier)
11. Jama Software, *AI in Requirements Management*, 2026. https://www.jamasoftware.com/blog/ai-requirements-management/
12. L. R. Timperley, L. Berthoud, C. Snider, T. Tryfonas, *Assessment of large language models for use in generative design of model based spacecraft system architectures*, J. of Engineering Design 36(4):550-570, 2025. https://doi.org/10.1080/09544828.2025.2453401
13. R. Longshore, R. Bell, R. Madachy (Naval Postgraduate School), *Leveraging Generative AI to Build, Modify, and Query MBSE Models*, 2024. https://dair.nps.edu/bitstream/123456789/5237/1/SYM-AM-24-138.pdf (voir 9)
14. J. Gadewadikar et al., *Design and Development of an AI-Enabled Systems Engineering Model Generation Tool*, CSER 2025, Springer, 2026. https://doi.org/10.1007/978-3-032-12309-1_29
15. Y. Zhang, J. Hu, L. Zhang, P. Gu, *Towards Intelligent MBSE: Constructing an MBSE Model Dataset for Generative AI*, AsiaSim 2025, Springer, 2026. https://doi.org/10.1007/978-981-95-4472-1_4
16. W. Zhang, C. Cockburn, M. Henshaw et al., *MBSE Co-Pilot: A Research Roadmap*, Systems Engineering 29(1):20-33, 2026. https://doi.org/10.1002/sys.70011
17. P. Lewis et al., *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*, NeurIPS 2020. https://arxiv.org/abs/2005.11401
18. S. Yao et al., *ReAct: Synergizing Reasoning and Acting in Language Models*, ICLR 2023. https://arxiv.org/abs/2210.03629
19. J. He, C. Treude, D. Lo, *LLM-Based Multi-Agent Systems for Software Engineering*, ACM TOSEM, 2025. https://doi.org/10.1145/3712003
20. D. Jin, Z. Jin, X. Chen, C. Wang, *MARE: Multi-Agents Collaboration Framework for Requirements Engineering*, arXiv, 2024. https://arxiv.org/abs/2405.03256
21. S. Hong et al., *MetaGPT*, ICLR 2024. https://arxiv.org/abs/2308.00352
22. M. Ataei et al., *Elicitron*, arXiv, 2024. https://arxiv.org/abs/2404.16045
23. LangChain, *LangGraph overview*. https://docs.langchain.com/oss/python/langgraph/overview
24. LangChain, *LangGraph: Interrupts*. https://docs.langchain.com/oss/python/langgraph/interrupts
25. LangChain, dépôt officiel. https://github.com/langchain-ai/langchain
26. Microsoft, *AutoGen*, dépôt officiel et statut de maintenance. https://github.com/microsoft/autogen
27. Microsoft, *Agent Framework*. https://learn.microsoft.com/en-us/agent-framework/overview/
28. CrewAI, *Flows*. https://docs.crewai.com/en/concepts/flows
29. Model Context Protocol, documentation. https://modelcontextprotocol.io/docs/learn/architecture
30. Obeo, *AI for Capella*, page produit. https://www.obeosoft.com/fr/produits/ai-for-capella/
31. Écosystème Capella, webinaires (*AI for Capella*, 24/09/2026). https://mbse-capella.org/webinars.html
32. ajhcs, *cameo-mcp-bridge*, dépôt GitHub. https://github.com/ajhcs/cameo-mcp-bridge (douteuse, voir 9)
33. IBM, *Checking DOORS Next requirements with IBM Engineering Requirements Quality Assistant*. https://www.ibm.com/docs/en/erqa?topic=requirements-checking-doors-next
34. Dassault Systèmes, *AI Virtual Companions for SysML v2* (événement), 2026. https://events.3ds.com/ai-virtual-companions-sysml-v2
35. DB InfraGO, *py-capellambse*, dépôt officiel (Apache-2.0, 0.8.1). https://github.com/dbinfrago/py-capellambse
36. Labs for Capella, *Python4Capella*. https://github.com/labs4capella/python4capella
37. Écosystème Capella, *Get Started*, exemples publics dont IFE. https://mbse-capella.org/getstarted.html
38. E. Schluntz, B. Zhang (Anthropic), *Building Effective Agents*, 2024. https://www.anthropic.com/engineering/building-effective-agents
39. T. Cruz, M. Barata, T. Nascimento (ISAE-SUPAERO), *Integrating LLM-based modeling assistants into Capella: experiments and architectural tradeoffs*. https://openscience.isae-supaero.fr/digitalCollection/DigitalCollectionAttachmentDownloadHandler.ashx?parentDocumentId=19931&documentId=19936&skipWatermark=true&skipCopyright=true
40. Écosystème Capella, *Capella Days 2026*, programme. https://mbse-capella.org/capella_days_2026.html
41. IBM, *New AI automations for Model Based Systems Engineering*, 18/12/2025. https://www.ibm.com/new/announcements/new-ai-automations-for-model-based-systems-engineering
42. Jazz.net, *MBSE use case discovery agent*, 22/12/2025. https://jazz.net/blog/index.php/2025/12/22/mbse-use-case-discovery-agent/
43. Ansys, *Ansys 2026 R1 SAM: What's New*, 22/04/2026. https://www.ansys.com/webinars/ansys-2026-r1-sam-whats-new
44. Dassault Systèmes, *AI and MBSE: A Powerful Combination for Defense and Automotive Businesses*, 21/01/2026. https://blog.3ds.com/brands/netvibes/ai-and-mbse-a-powerful-combination-for-defense-and-automotive-businesses/
45. Dassault Systèmes, *Dassault Systèmes Unveils a New Way of Working for Industry with AI-Powered Virtual Companions*, communiqué, 11/02/2026. https://www.3ds.com/newsroom/press-releases/dassault-systemes-unveils-new-way-working-industry-ai-powered-virtual-companions
46. Y. Bouamra, B. Yun, A. Poisson, F. Armetta, *SysTemp: A Multi-Agent System for Template-Based Generation of SysML v2*, arXiv:2506.21608, 2025. https://arxiv.org/abs/2506.21608
47. E. Cibrián, J. Olivert-Iserte, J. Llorens, J. M. Álvarez-Rodríguez, *An agent-based approach for the automatic generation of valid SysMLv2 models in industrial contexts*, Computers in Industry 172:104350, 2025. https://doi.org/10.1016/j.compind.2025.104350
48. *NEXUS: A Multi-Agent Agentic Workflow for Valid SysML v2 Model Generation from Unstructured Industrial Documentation*, ICML 2026 (résumé). https://icml.cc/virtual/2026/74471
49. C. LaVoie, E. Andujar Lugo, T. G. Topcu, L. B. Kara, *Natural-Language to SysMLv2 Translation via Conformance-Driven Iterative Refinement*, arXiv:2607.14162, 2026 (résumé). https://arxiv.org/abs/2607.14162
50. Z. Lu, Y. Liu et al., *MAS4SysML: Multi-Agent Framework for SysML v2 Model Generation*, JoVE, 2026 (résumé). https://www.jove.com/t/70395/mas4sysml-multi-agent-framework-for-sysml-v2-model-generation-from
51. L. Apvrille, B. Sultan, *System Architects Are not Alone Anymore: Automatic System Modeling with AI*, MODELSWARD 2024, p. 27-38. https://doi.org/10.5220/0012320100003645
52. D. Jin et al., *A System Model Generation Benchmark from Natural Language Requirements* (SysMBench), arXiv:2508.03215, 2025. https://arxiv.org/abs/2508.03215
53. Y. Wang, N. Ge, J. Liu, Z. Cao, Z. Chen, C. Hu, *Generating SysML Behavior Models via Large Language Models: an Empirical Study*, Internetware 2025. https://doi.org/10.1145/3755881.3755926
54. J. Norheim, O. de Weck, *Connecting space system requirements and design models with large language models*, IAC 2024. https://pureportal.strath.ac.uk/en/publications/connecting-space-system-requirements-and-design-models-with-large/
55. *TraceLLM: Leveraging Large Language Models with Prompt Engineering for Enhanced Requirements Traceability*, arXiv:2602.01253, 2026. https://arxiv.org/abs/2602.01253
56. *Large language models in model-driven engineering: a systematic mapping study*, Empirical Software Engineering, 2026 (résumé). https://doi.org/10.1007/s10664-026-10921-4
57. M. Cemri et al., *Why Do Multi-Agent LLM Systems Fail?*, NeurIPS 2025. https://arxiv.org/abs/2503.13657
58. S. Geng et al. (Microsoft Research), *JSONSchemaBench: Generating Structured Outputs from Language Models*, arXiv:2501.10868, 2025. https://arxiv.org/abs/2501.10868
59. Mistral AI, *Custom Structured Outputs*, documentation. https://docs.mistral.ai/capabilities/structured-output/custom_structured_output/
60. Obeo, *Capella for SysON* et *Extending SysON to Support the Arcadia Method: A First Experiment*, blog. https://blog.obeosoft.com/capella-for-syson ; https://blog.obeosoft.com/extending-syson-to-support-the-arcadia-method-a-first-experiment
61. Obeo, *AI for Capella: Agentic AI as a First Step* (blog) et *LLM Client Configuration* (documentation). https://blog.obeosoft.com/ai-for-capella-agentic-ai-as-a-first-step ; https://docs.obeosoft.com/ai-for-capella/main/installation-guide/client-configuration.html
