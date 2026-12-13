# Agentic MBSE : contexte pour Claude Code

## Le projet
PFE Technique ECE Paris 2026, sujet proposé par Thales. Équipe de 6 : Mathis Leitao, Hugo Bassaget,
Simon Gallais, Gautier Deplanque, Oscar Schwartz, Nicolas Cottez. Soutenance finale le 16/12/2026.

Objectif : une chaîne d'agents LLM qui produit l'analyse système ARCADIA (couche SA uniquement),
les exigences système et la spécification système à partir d'une consigne minimale, sous le contrôle
de l'ingénieur. Utilisateur cible : ingénieur ou architecte système chez Thales travaillant dans Capella.

## Périmètre métier
- ARCADIA a 4 couches (OA, SA, LA, PA). Le tuteur Thales limite le projet à la **SA (System Analysis)**.
  Ne jamais générer de LA ou PA.
- Éléments SA : capacités, fonctions (décomposées) et échanges fonctionnels, chaînes fonctionnelles,
  allocation d'une fonction au système ou à un acteur.
- Les exigences système et la spécification sont produites à partir du modèle SA.
- Cadrage du tuteur (28/09) : fonctions SA sur deux niveaux de décomposition par exemple ; une capacité est
  décrite par des chaînes fonctionnelles qui appellent des fonctions et des échanges fonctionnels alloués au
  système ou aux acteurs (suffisant pour le PoC) ; exigences non fonctionnelles = « Constraints » Capella
  allouées au système, capacités, chaînes ou fonctions ; Capella 7.0 convient ; import automatique voulu,
  l'ingénieur adapte ensuite le modèle dans Capella.
- 3 scénarios d'entrée : S1 consigne seule, S2 exigences seules, S3 modèle SA seul.
  **S2 est la première tranche à livrer complète**, puis S1 et S3.

## Critères de réussite (soutenance 1)
1. Modèle SA rouvert sans erreur dans Capella
2. Chaque exigence reliée à sa fonction source
3. Aucune écriture dans le modèle sans accord humain
4. Installation reproduite hors ECE par un tiers

## Architecture technique décidée
- Orchestration **LangGraph** (graphe explicite, état partagé, pause humaine, reprise), accès LLM via **LangChain**.
- Flux : qualifier les entrées, aiguiller S1/S2/S3, agent SA, agent Exigences, contrôles automatiques,
  pause humaine (accord ou refus), boucle de correction bornée, puis export Capella et spécification
  depuis l'**état approuvé uniquement**.
- **Le LLM ne touche jamais au XML Capella** : il produit un JSON validé, le code écrit le modèle via
  `capellambse`, sur une **copie** du modèle par défaut ; import direct dans le projet de l'ingénieur
  seulement après son accord et une sauvegarde complète du projet (`--en-place`).
- Analyse locale avec appel au fournisseur LLM configuré ; la dictée Mistral facultative est un flux séparé.
  Mistral était prioritaire (consigne du tuteur) jusqu'au 29/11 : le compte de l'équipe sans facturation
  renvoyait 402 `billing_no_api_budget_configured`. Ce constat ne démontre pas la suppression générale
  de toute offre gratuite. **LLM par défaut depuis le 29/11 : `gemini-lite`** (gemini-3.5-flash-lite),
  décision après les essais documentés ; `codestral` reste disponible avec une clé Mistral facturée.
  Comparaison historique exploratoire : 17 runs Gemini (1, 2 ou 5 par cas), F1 liens 0,92 sur `aida_liens`,
  F1 fonctions 0,58 et liens 0,47 sur AIDA S2. Codestral a été mesuré sur un autre code, sans témoin
  contemporain : aucune équivalence démontrée. Moins de tokens sur certains cas, davantage sur le drone
  (moyennes 12 900 contre 10 892). Les CSV Gemini sont à récupérer ; détails dans les documents 310/311.
  AIDA S2 : une analyse refusée par Capella (`DCOM_23`), puis une réussite après correction du message
  `BOUCLE`. Ce second run sans boucle ne prouve pas à lui seul l'efficacité du correctif sur ce défaut.
- Budget total 200 € TTC.

## Services fonctionnels et responsables
| SF | Rôle | Responsable | Testeur |
|---|---|---|---|
| SF1 | Importer et qualifier les entrées | Mathis | Hugo |
| SF2 | Proposer fonctions et exigences (agents SA, Exigences) | Hugo | Simon |
| SF3 | Contrôler liens et incohérences | Simon | Gautier |
| SF4 | Faire valider les changements (pause humaine) | Gautier | Oscar |
| SF5 | Exporter modèle et spécification (capellambse, agent documentaire) | Oscar | Nicolas |
| SF6 | Orchestrer et journaliser (LangGraph) | Nicolas | Mathis |
| SF7 | Configurer le LLM et suivre le budget | Mathis | Oscar |
| SF8 | Installer et exécuter hors ECE | Simon | Nicolas |

## État du code
- `sf3/etat.py` : schéma pydantic de l'état partagé `EtatSRD`. IDs `CAP|FCT|EXC|CHN|REQ|CTR-nnn`.
  `contraintes` (CTR) : exigences non fonctionnelles (`origine` = REQ fournie, `elements` = "Systeme" ou
  CAP/CHN/FCT contraints), produites par l'agent Exigences ; une anomalie sur une CTR relance cet agent seul.
  `Chaine.echanges` (06/10, cadrage du tuteur « chaînes qui appellent des fonctions et des échanges ») : IDs EXC
  parcourus par la chaîne, chacun reliant deux de ses fonctions. Déduits par le code, pas demandés à l'agent SA
  (`reparation.deduire_echanges_de_chaine` : échanges reliant deux fonctions de la chaîne) et jamais montrés à l'agent
  SA dans sa correction (`agent_sa`) : les lui demander ou les lui montrer donnait des SA de 100 à 200 fonctions
  (AIDA S2, 5 runs sur 13, contre 0 sur 10 avant ; `docs/benchmark_2026-10-06/`).
  C'est le contrat entre tous les agents : le modifier avec prudence et mettre à jour les tests.
- `sf3/controles.py` : contrôles niveau 1 structure (bloquant, dont `REF_INCONNUE` : une référence inexistante
  ne peut pas être écrite dans Capella) et niveau 2 traçabilité (correction
  demandée ; dont `CAPACITE_SANS_CHAINE`, `CONTRAINTE_NON_ALLOUEE`, `CHAINE_SANS_ECHANGE`). Chaîne : un échange
  inconnu (`REF_INCONNUE`) ou reliant une fonction hors de la chaîne (`CHAINE_ECHANGE_HORS`) est bloquant ; pas de
  contrôle de continuité (le modèle IFE officiel a des fonctions de chaîne reliées par aucun de ses échanges). `Rapport.pour_agent()` produit le message de correction renvoyé à l'agent.
  Structure aussi : `DECOMPOSITION_CYCLIQUE` (parent en boucle), `SA_VIDE` (aucune fonction du Système). S2 :
  `EXIGENCE_FOURNIE_MODIFIEE` (texte d'une exigence fournie réécrit). S3 : `ELEMENT_IMPORTE_MODIFIE` (nom, texte,
  parent ou allocation d'un élément importé changés : l'export ne les applique pas), `LIEN_IMPORTE_SUPPRIME`.
  S1 : `DECOMPOSITION_ABSENTE` (traçabilité, aucune sous-fonction du Système ; recette du 24/11, SA sur un niveau).
  `BOUCLE` (échange d'une fonction vers elle-même, règle Capella DCOM_23) : message qui nomme la fonction et le champ à
  changer depuis le 29/11 (gemini-lite, AIDA S2 : 2 boucles inchangées sur 4 tours puis refusées par Capella).
  Le niveau 3 (sens métier) reste une revue humaine.
- `sf3/reparation.py` : avant validation, réparation des écarts de forme sans ambiguïté des LLM (texte autour
  du JSON, virgules finales, identifiants `FCT-1` -> `FCT-001` et leurs références, fonction citée par son nom
  unique, `name`/`text`, allocation « System », liens imbriqués dans les exigences, sortie emballée
  `{"modele_sa": {...}}`, fonction reliée par un échange de sa chaîne ajoutée à la chaîne (06/10 : tous les échecs du
  benchmark codestral venaient de `CHAINE_ECHANGE_HORS`), texte d'exigence fournie à peine reformulé rétabli mot pour mot). Chaque réparation est
  journalisée ; le reste (JSON tronqué, collision, référence inconnue) part en anomalie vers l'agent. Un uuid
  Capella fourni par le LLM est toujours ignoré (seul le modèle importé en donne, `noeuds.assembler`).
- `spikes/spike_capellambse.py` : premier essai d'écriture. Corrigé : sans type explicite, `create()`
  de capellambse 0.8 créait des `LogicalFunction` (LA) dans la SA.
- `sf5/export_capella.py` (SF5) : écrit l'état approuvé dans une **copie** du modèle (fonctions et
  décomposition, allocation système ou acteur, échanges, capacités, chaînes, module d'exigences et liens),
  puis relit la copie (éléments présents, couche SA, liens exigence-fonction). Éléments avec
  `uuid_capella` repris sans doublon (S3). Contournements capellambse 0.8 documentés dans le fichier :
  toujours passer le type à `create()`, créer les implications de capacité explicitement, viewpoint
  Exigences déclaré dans le `.afm`, vue « Diagram Styler » (plugin Thales absent du Capella public) retirée du `.aird`
  de la copie. Contraintes écrites en `Constraint` SA (`constrained_elements`). Chaîne construite à partir de ses échanges
  (liens d'implication, DWF_DF_03 ; à défaut, échange entre fonctions consécutives) ; le Système et les acteurs
  qui réalisent une capacité (allocation de ses fonctions et de celles de ses chaînes) y sont impliqués
  (`CapabilityInvolvement`, DCOV_07 et DWF_CA_08) ; `relire()` contrôle les deux.
  Import direct : `exporter_en_place()` sauvegarde le projet (`sortie/sauvegarde_<projet>_<date>`) puis
  l'écrit ; refusé sur les modèles de `cas/` ; dans Capella, rafraîchir (F5) ou rouvrir le projet (25/11 : marche
  à suivre dans le journal, `noeuds.APRES_IMPORT_DIRECT`, aussi affichée par `run.py`, remplacée par la sauvegarde à
  recopier si la relecture est KO ; bulle « Votre projet modifié »
  et sauvegarde, plus « copie (déjà ouverte dans Capella) » ; consigne de fermer le projet dans Capella avant l'accord).
  `run.py --modele projet.aird --en-place`, et dans l'interface « Import direct dans ce projet ».
  Validé sur le modèle vide et sur IFE. Limites : par défaut `.aird` non mis à jour
  (aucun diagramme), réouverture dans Capella encore à vérifier à la main (procédure : `docs/verification_capella.md`).
  Diagrammes (25/10, retour du mentor, constats et sources : `docs/diagrammes_capella.md`) : capellambse 0.8 lit et
  dessine les diagrammes mais n'en crée pas ; capellambse-context-diagrams écarté (binaire elk.js téléchargé
  depuis GitHub à l'exécution). `sf5/disposition.py` calcule une disposition sans dépendance (Système au centre,
  fonctions en colonnes par couches d'échanges, acteurs sources à gauche, ports orientés, trajets en équerre qui
  contournent les fonctions). Toujours : `sf5/images.py` écrit `sorties/<run>/diagrammes/` (architecture SA et
  une vue par chaîne, SVG + PNG Pillow), repris en section 4.3 de `specification.md`/`.docx`. Essai désactivé par
  défaut (`CAPELLA_DIAGRAMMES=1`) : `sf5/diagrammes_capella.py` écrit dans la **copie** seulement un « [SAB]
  Architecture SA (Agentic MBSE) » et un « [SDFB] Fonctions et échanges (Agentic MBSE) » natifs (XML Sirius/GMF
  calqué sur le modèle test7_0 de capellambse, mappings de `context.odesign`), remplacés à chaque export ; défaut
  détecté par `controler()` = `.aird` restauré, export valable sans diagramme. Recette Windows du 21/11 dans Capella
  7.0.1 (`docs/verification_capella.md` section 6) : 6 points sur 8 OK, réserves D4 (noms d'échanges superposés) et
  D5 (contraste) corrigées le 28/11 ; recette des 29-30/11 : D4 OK (après F5), D5 encore KO avec le thème sombre de
  Capella (vert foncé illisible sur fond sombre) : diagrammes laissés désactivés par défaut. 28/11 : nom de chaque
  échange posé à une place libre (`disposition.etiquettes`, partagée avec les images : candidats le long du trajet,
  retenu celui qui recouvre le moins fonctions, ports, autres noms et son propre trait, puis le moins traversé) et
  écrit en position GMF du nœud 6001 (`decalage_etiquette` : écart au point à mi-longueur du trajet, dans le repère
  du segment, comme capellambse le relit ; avant, aucune position : nom sur le trait, IFE 19 paires superposées et 8
  noms sur une fonction, drone 1 et 1) ; écart entre colonnes d'après le nom d'échange le plus long (110 à 240) ;
  libellés en vert foncé 0,60,30 (`LIBELLE` : 5,8:1 sur le bas du dégradé du Système contre 3,7:1 pour le vert de
  Capella) déclarés dans `<customFeatures>labelColor</customFeatures>` pour qu'un rafraîchissement Sirius les garde.
  Chaque copie reçoit un nom de projet unique dans son `.project` (`<dossier>_<run>`) pour être importable.
  Noms de fichiers encodés en URL dans le `.aird` (« In-Flight%20Entertainment%20System.capella ») gérés à la copie.
  Reprise S3 : fonction importée devenue mère désallouée, échange importé rebranché (nouveau port, l'ancien reste
  pour les diagrammes), chaîne importée rattachée à une capacité ; `relire()` contrôle aussi les extrémités des
  échanges. Toute erreur d'écriture donne `export_incomplet` avec l'état approuvé enregistré ; import direct
  interrompu : projet restauré depuis la sauvegarde.
  `sf5/verification.py` (étape 3) : contrôle sans Capella de la copie (XML, préfixes déclarés, références `#id`,
  ressources du `.aird`, `.project`, viewpoints Exigences, aucun élément LA/PA ajouté, relecture capellambse,
  cohérence des diagrammes écrits par l'outil) :
  `python -m sf5.verification copie.aird --origine cas/modeles/vide/empty.aird`.
  Copie nommée d'après l'idée principale et le run : titre court proposé par l'agent SA (`EtatSRD.titre`,
  « Parking intelligent »), sinon le besoin sans les tournures orales d'une dictée (« je souhaite qu'on fasse... »),
  sinon la 1re capacité (`noeuds.sujet_projet`, `nom_projet` : `parking_intelligent_<run>` pour le dossier, le
  `.project`, les fichiers et la racine du modèle, sauf racine en S3). Règles relevées par la validation du vrai
  Capella (29/09) : liens exigence-fonction typés « Fonction source » (REQ_Relation_01), seules les fonctions
  feuilles allouées (DWF_DC_09/15), nom suffixé de l'ID quand un frère porte déjà ce nom, importé compris (I_19 ;
  `_nom_libre` : ports, fonctions, échanges, capacités, chaînes ; 22/11, S3 sur IFE : 7 échanges homonymes ; nom
  suffixé repris dans `etat_approuve.json` et la spécification, `RapportExport.noms`, pas dans l'état du graphe), échange
  relié à une fonction décomposée signalé par SF3 (`ECHANGE_FONCTION_MERE`, DCOM_20 ; le message nomme le champ à
  changer et les sous-fonctions feuilles candidates : 15/10, Drone S2 codestral jusqu'à capellac, 0/3 runs sans
  erreur Capella avant, 5/5 après, 0 ou 1 correction, 1 min 20 à 2 min par run).
- `sf5/documentaire.py` (SF5, agent documentaire du sujet, 07/10) : nœud `agent_documentaire` après `export`, un
  appel sur l'état approuvé. Le LLM rédige la prose (introduction, contexte et acteurs, description de chaque
  capacité, `prompts.SYSTEME_DOCUMENTAIRE`) ; le code écrit les sections exactes (capacités et chaînes, fonctions,
  échanges, exigences mot pour mot avec fonctions sources, contraintes, matrice de traçabilité, anomalies
  acceptées). Paragraphe citant un ID inexistant ou trop long écarté ; LLM en échec : même document sans prose
  (`specification.md` toujours produite). Même contenu en Word, `specification.docx` (A4, tableaux à en-tête
  répété, colonnes d'identifiants sur une ligne) : `documentaire.blocs` rendu par `markdown` et `word`.
  Word (25/11) : caractères interdits en XML retirés (`INTERDITS_XML`) ; un échec du Word est journalisé
  (« spécification Word non écrite », avertissement dans l'interface), l'export et `specification.md` restent.
  Faux LLM : clé `DOCUMENTAIRE` (absente : document sans prose).
  L'orchestration LangGraph (SF6) est l'« agent SRD » du sujet : graphe déterministe, pas un LLM, pour qu'aucun
  agent ne puisse contourner la validation humaine.
- `sf5/import_capella.py` (SF5, import automatique de la **copie**) : Capella n'a pas d'API REST ; si `CAPELLA_HOME`
  et `CAPELLA_WORKSPACE` sont dans `.env` (chemins propres à chaque poste), après l'export la copie devient un projet
  du workspace, puis `capellac.exe` (ligne de commande Capella, sans fenêtre) l'importe, la migre si la version
  diffère et la **valide avec les règles de Capella** (rapport HTML, cp1252 en 7.0.1 ; une erreur donne
  `export_incomplet`, sauf si elle figure déjà dans le modèle d'origine : celui-ci est validé une fois dans un workspace
  temporaire, résultat en cache dans `sorties/validation_origine/`, 07/10 : IFE officiel = 128 erreurs avant tout export), puis Capella s'ouvre sur le workspace (`CAPELLA_OUVRIR=0` pour ne pas l'ouvrir). Workspace
  verrouillé par un Capella ouvert détecté avant toute copie ; add-on Requirements absent signalé avant tout
  lancement. Verrou lu dans la sortie de Capella seulement si la commande échoue, sur une tournure précise
  (faux « workspace utilisé » corrigé le 29/09 : il suffisait de « workspace » et de « locked » n'importe où, même
  migration réussie) ; sortie de chaque commande gardée dans `sorties/<run>/capella_<étape>.log` ; import pas fait =
  copie retirée du workspace, relance possible (« Réessayer l'import dans Capella », `session.reimporter`, sans
  rappeler les agents). Pas d'import en mode `--en-place` (projet déjà dans le workspace de l'ingénieur). Validé le 29/09 avec
  Capella 7.0.1 et Requirements VP 0.14.0 (paquet dropins compilé, pas les sources GitHub) : 0 erreur, environ 40 s.
  Zip de Capella extrait dans un chemin long : incomplet sous Windows (extraire dans `C:\Capella70`). Testé sous
  Windows seulement.
- `cas/modeles/vide/` : modèle Capella 7.0 vide (Apache-2.0, py-capellambse) pour les tests SF5.
- `cas/` : extracteur Capella vers `EtatSRD`, générateur d'entrée S3 (`trouer.py`), comparateur
  rappel / précision / F1 face à une référence (échanges appariés un pour un). L'extracteur lit les échanges des chaînes, décode le texte riche
  (HTML) de Capella, extrait les contraintes de la SA, reprend les ID d'exigence (`identifier`) et de contrainte
  (résumé), et donne à une fonction mère l'allocation commune de ses sous-fonctions (4 fonctions d'acteurs d'IFE
  étaient rangées au Système, référence corrigée le 29/09). Référence disponible : modèle IFE officiel
  (`cas/references/ife_sa.json`) et modèle drone AIDA (IRT Saint Exupéry, CC BY-SA 4.0, `cas/references/aida_sa.json`,
  cas `aida_s1/s2/s3` ; `aida_s2` = 27 vraies exigences système, F1 mesurable en S2).
  Aucun modèle officiel ne lie exigences et fonctions SA (AIDA : exigences liées à la PA) : référence d'équipe
  `cas/references/aida_s2_liens.json` (17 exigences notées sur 27, validée par Simon le 25/09 ; REQ-008/009, sûreté de fonctionnement, non notées) ; le comparateur et le benchmark
  mesurent le F1 des liens (un lien vers une sous-fonction compte pour la fonction de référence de son ancêtre).
  En S2, les exigences fournies sont numérotées REQ-001... et l'agent garde ces identifiants ; SF3 signale toute
  exigence fournie omise (`EXIGENCE_FOURNIE_ABSENTE`). Cas `aida_liens` : SA d'AIDA complète en entrée (S3) + les 27
  exigences, pour mesurer l'agent Exigences seul (F1 liens indépendant de la SA générée). L'agent Exigences reçoit un
  catalogue des fonctions (Système / acteurs) et une méthode de liaison (`prompts.catalogue_fonctions`), ainsi que le besoin : il
  ajoute une exigence ou une contrainte pour chaque point du besoin qu'aucune exigence fournie ne couvre (numérotée
  après la dernière fournie ; liens notés sur les seules exigences de la référence, F1 non faussé).
  En S1 et S2, l'agent SA construit une SA à deux niveaux (4 à 10 fonctions principales, sous-fonctions ;
  `prompts.CONSIGNE_NIVEAUX` ; en S1, `CONSIGNE_S1` demande la décomposition, que le besoin détaille faute d'exigence,
  28/11, S2 inchangé ; sans fonction « Échanger ... » : un échange avec un acteur est un échange fonctionnel ;
  SF3 le fait respecter, anomalie de traçabilité `FONCTION_ECHANGE` sur une fonction système « Échanger ... ») ;
  une référence sans décomposition (AIDA) est comparée aux seules fonctions principales ; fonctions appariées
  parmi celles du Système seulement (`comparateur.fonctions_comparees`). Exigence d'interface reliée aux fonctions
  qui produisent ou utilisent les informations échangées.
  `sf3/relecture.py` : fiche de relecture humaine (niveau 3) des liens face à la référence, par exigence notée
  (`python -m sf3.relecture --cas cas/definitions/aida_s2.json`), aussi affichée par le workflow démo LLM.
- `benchmark/` : `run.py` note une réponse brute unique par modèle ; `graphe.py` fait passer chaque LLM par
  la chaîne complète jusqu'à la pause humaine (appels, tokens, corrections, réparations, anomalies restantes,
  exigences liées, F1) et écrit CSV (ligne à ligne) + tableau Markdown. Workflow manuel `benchmark-llm.yml` : un job par modèle en parallèle,
  puis `--fusionner` assemble un tableau unique.
  Colonne `codes_anomalies` (codes restants comptés, ex. `REF_INCONNUE x1`) : le tableau montre les anomalies
  fréquentes par cas et fournisseur et, pour chaque passage en `echec`, ce qui a bloqué.
  Lancé avec codestral le 06/10 : séries de 5 runs et méthode dans `docs/benchmark_2026-10-06/` (chiffres à citer).
- `orchestration/` (SF6) : squelette LangGraph S2 qui tourne avec un faux LLM. Nœuds dans `noeuds.py`
  (qualifier, agent_sa, agent_exigences, controle, validation_humaine via `interrupt`, export), graphe dans
  `graphe.py` (`construire_graphe(llm, dossier, remplacements={...})` pour remplacer un nœud). Boucle de
  correction bornée par `max_corrections` : corrections automatiques SF3 par cycle, et nombre de refus humains ;
  chaque refus ouvre un nouveau cycle (`plafond`) et sa demande est rappelée aux agents pendant les corrections
  (`demande`) ; une anomalie sur une exigence ou un lien relance seulement l'agent Exigences, sinon les deux agents ;
  un refus relance les deux ; une réponse SA illisible ne déclenche pas l'agent Exigences. Export = JSON approuvé (avec
  les uuid Capella) + spécification Markdown (avec les anomalies SF3 acceptées à la validation, section
  « Anomalies acceptées à la validation ») + copie Capella si `modele` est donné. S1, S2 et S3 branchés (S1 : consigne seule, l'agent SA déduit la SA du besoin).
  Démo : `python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json [--auto accord] [--llm faux]
  [--modele chemin.aird]` (avec `--modele`, l'export écrit aussi une copie Capella).
- S3 : `modele_entree` du cas = état JSON ou `.aird` (extracteur). L'agent SA reçoit le modèle à compléter ;
  SF3 `controler_conservation` signale tout élément importé supprimé ; les défauts déjà présents dans le
  modèle d'entrée sont marqués `preexistante` (montrés à l'ingénieur, sans boucle s'ils sont de traçabilité ; un
  défaut de structure est corrigé). L'agent Exigences reçoit les exigences, liens et contraintes importés. Les uuid
  des éléments importés sont réinjectés par le code et ne sont pas envoyés au LLM (-40 % de tokens en S3). Faux LLM : `reponses_faux_llm/ife_s3.json`. `run.py` écrit
  `evaluation.json` (rappel, précision, F1) quand le cas a une référence.
- SF7 consommation : chaque appel au LLM enregistre ses tokens (`consommation` dans l'état ; mesurés via
  `usage_metadata`, sinon estimés à 4 caractères par token) ; `run.py` écrit `consommation.json`, affiché
  aussi dans le résumé du workflow. Réponse coupée par la limite de sortie (`LengthFinishReasonError`) : tokens
  comptés et anomalie FORMAT corrigeable (`llm.reponse_tronquee`) ; contenu en liste lu via `.text`.
  Limite de l'offre (25/10, `orchestration/quota.py`) : `creer_llm` ajoute `quota.capter` aux event_hooks de réponse du
  client httpx de `ChatOpenAI` (une fois par client, appels inchangés, ne lève jamais) ; lecteur tolérant des en-têtes
  de la famille `ratelimit` (`x-ratelimitbysize-*-month`, `x-ratelimit-*-tokens`, `ratelimit-*`, en-tête structuré
  `limit=..., remaining=...` : type limite/restant/reinit, période, unité tokens/requêtes ; noms exacts de Mistral
  NON vérifiés) ; dernières valeurs par plateforme, horodatées, dans `sorties/quota.json` (seuls les en-têtes
  ratelimit, jamais d'autorisation). Compteur local du mois (`quota.compter` dans `noeuds.appeler`, LLM distants
  seulement, via la métadonnée `plateforme` de `creer_llm`) comparé à `LIMITE_TOKENS_MOIS` de `.env` si le
  fournisseur ne donne pas de limite mensuelle ou journalière (par défaut aucune limite). Interface : encart
  « Utilisation du LLM » (barre latérale, `session.utilisation`, alerte 80 % et 95 %, rien en LLM faux) et ligne
  « Cette analyse : n appels au LLM, x tokens » sous la bulle (`session.ligne_consommation`).
  `sf8.diagnostic --appel codestral` affiche les en-têtes de limite reçus (`quota.DERNIERES`) pour vérifier les vrais
  noms avec une vraie clé. Tests : `tests/test_quota.py` (fichier redirigé par `conftest.quota_isole`).
- Faux LLM : scénarios S2 dans `orchestration/reponses_faux_llm/scenarios/` (valide, forme, exigence orpheline,
  refus puis correction) ; `run.py --decisions "refus:...,accord"` rejoue des décisions humaines ; bilan final
  (corrections, réparations comptées une à une, champ `reparations` de l'état). Cas sans jeu à son nom (projet
  déposé, exigences tapées, `drone_s1_tuteur`, `aida_*`) : jeu de secours du scénario (IFE ou drone) rejoué avec un
  avis « Mode démonstration » (`run.avis_demonstration`, affiché par `run.py` et dans la bulle de l'interface).
- Ollama : `creer_llm("ollama-qwen")` passe par l'API native (`langchain-ollama`) avec `num_ctx` fixé
  (`contexte` dans `benchmark/fournisseurs.py`, 16 384 par défaut, `OLLAMA_NUM_CTX`) ; `noeuds.appeler`
  ajoute une alerte `SF7 : alerte` si le prompt estimé + 4 000 tokens de réponse dépasse ce contexte.
- Aller-retour (13/12, demande du tuteur Thales, Rémy Drouin : « si le contenu du Word, des exigences ou du Capella ne
  me convient pas, que je puisse le mettre à jour ») : faire évoluer une analyse exportée. Nouvelle analyse dont le
  cas = cas d'origine + `revision` {`depuis`, `demande`, `etat` approuvé} (`orchestration/revision.cas_de_revision` :
  refusée si l'origine n'est pas exportée ou a été importée directement) ; `noeuds.revision_de_depart` (dans
  `qualifier`) repart de l'état approuvé (décisions remises à zéro, uuid de l'export d'origine retirés, uuid importés
  S3 réinjectés) avec `retour` = la demande, comme un refus commenté ; `prompts.CONSIGNE_REVISION(_EXIGENCES)`
  (ne changer que ce que la demande vise ; prompts sans révision inchangés). En révision, les exigences fournies
  peuvent changer (`fournies_controlees` : ni rétablissement mot pour mot ni `EXIGENCE_FOURNIE_*`) ; anomalies déjà
  présentes dans la version approuvée = préexistantes. Écarts avec la version approuvée (`sf3/ecarts.py` : ajoutés,
  modifiés, supprimés, titre ; lien changé = exigence modifiée) dans la pause (`modifications`, `demande_revision`,
  SA seule à l'étape `sa`) et au journal ; l'agent documentaire reçoit la demande ; l'export écrit une nouvelle copie
  du même modèle d'origine ; l'analyse d'origine et ses fichiers ne changent pas. CLI : `run.py --reviser <id>
  --demande "..."` ; V1 : « Faire évoluer cette analyse » sous la bulle d'export (`session.reviser`, `revisable`) ;
  V2 : `POST /api/sessions/{id}/revise`, bloc « Faire évoluer cette analyse » des livrables, section « Modification
  d'une analyse exportée » de la proposition (refusé pour les exemples enregistrés). Tests : `tests/test_revision.py`.
- Revue de l'aller-retour (13/12) : les prompts de révision et le pas à pas reprennent les exigences de la
  dernière proposition, avec la demande initiale et le refus suivant. Les anomalies acceptées sont comparées
  aussi par leur message ; les écarts exposent `details` (avant/après). Portée explicite `revision.portee` :
  `modele` (défaut) ou `redaction` (`scope:"document"` en API V2, `--portee redaction` en CLI). En rédaction seule,
  aucun agent SA/Exigences ; nouvel accord, puis prose complète obligatoire, sinon interruption et reprise.
  Snapshot `specification.md` limité à 40 000 caractères, jamais tronqué ; aucune synchronisation automatique
  du Word téléchargé. Les téléchargements V2 exigent un graphe terminé, mais restent possibles pendant une
  validation Capella. Recette et limites : `docs/recette_retours_thales_2026-12-13.md`.
- Génération pas à pas (05/12, demande d'Oscar, branche `oscar/generation-pas-à-pas`) : `pas_a_pas` dans l'entrée du
  graphe ; l'agent SA est suivi de `controle_sa` (contrôles de la SA seule : anomalies que l'agent SA corrige, sans
  `FONCTION_ORPHELINE` qu'une exigence pourra lever ; exigences de départ = celles du modèle d'entrée S3 ou aucune) et
  de `validation_sa` (interrupt `etape: "sa"`) avant l'agent Exigences ; accord = l'agent Exigences tourne, sur un
  nouveau cycle de corrections, avec la dernière demande de l'ingénieur ; refus = agent SA seul (même borne de refus) ;
  un refus de la proposition finale ramène à la validation de la SA ; une fois la SA validée, ses anomalies de
  traçabilité ne relancent plus l'agent SA (06/12, relecture de Simon sur la PR #64 : une anomalie acceptée à l'étape
  SA revenait au contrôle final et l'agent SA changeait la SA validée) : marquées `sa_validee`, montrées à la
  validation finale ; seul un défaut de structure la fait encore corriger (signalé au journal) ; seule la
  validation finale (`etape: "finale"`) peut exporter. Sans l'option : graphe
  inchangé. `run.py --pas-a-pas` (gardé pour `--reprendre`), V1 « Génération pas à pas » (barre latérale,
  préférence), V2 case de « Nouvelle analyse » (`step_by_step`, `stage` « sa »/« final » dans le détail, écran de
  l'analyse système avec fonctions et échanges, bouton « Valider l'analyse système » sans fenêtre de confirmation) ;
  rapport d'usage : relecture de la SA comptée, `pas_a_pas`, `validations_analyse_systeme`. Tests :
  `tests/test_pas_a_pas.py`. Non mesuré par le benchmark (qui s'arrête à la première pause, sans l'option).
- CLI : à chaque pause, la proposition complète est écrite dans `sorties/<run>/proposition.md` ; `--en-place`
  refuse tout accord scripté (`--auto accord`, `--decisions ...accord`).
- Reprise (SF4) : `run.py --differer` (ou « plus tard ») s'arrête à la pause humaine ; checkpointer SQLite
  `sorties/reprise.sqlite` et paramètres du run dans `sorties/reprise/<id>.json` ; `--reprendre <id>`
  reprend sans rappeler les agents.
- `orchestration/llm.py` (SF7) : `creer_llm(nom)` (défaut `PAR_DEFAUT` de `benchmark/fournisseurs.py` = `gemini-lite`
  depuis le 29/11 ; avant, `codestral` = `codestral-latest`, retenu le 25/09 sur 12/12 validations, F1 liens 0,94 sur
  `aida_liens` en 5 runs le 06/10, chiffre historique) renvoie le faux LLM ou un `ChatOpenAI` pointé sur l'API
  compatible OpenAI du fournisseur (`benchmark/fournisseurs.py`), JSON forcé.
  Tout modèle d'une plateforme se teste sans modifier le code avec `plateforme:modele` (`resoudre()`, ex.
  `groq:qwen/qwen3.8-27b`, `mistral:magistral-small-latest`) ; plateformes mistral, groq, gemini, nvidia, openrouter,
  cerebras, github (GitHub Models, jeton GitHub en CI) ; `sf8.diagnostic --modeles groq` liste les modèles réels.
  Clés dans `.env` (modèle : `.env.exemple`) ; `GROQ_MODELE`, `GEMINI_MODELE`, `OLLAMA_*` lus à la résolution
  (`REGLAGES_ENV`, après `load_dotenv`). Mistral : appels espacés à 1 par seconde (ancienne offre gratuite), 6 nouvelles
  tentatives sur 429, message clair si la limite persiste (`erreur_api` ; 402 = facturation Mistral non activée,
  29/11, jamais retenté). Premier run réel (24/09) :
  S2 exporté avec `groq-gptoss` (openai/gpt-oss-120b, 0 correction, 2 appels) et `ministral-14b` (3 corrections,
  8 appels, 2 min 30) ; copie Capella relue OK. Ancienne offre gratuite Mistral : mistral-small refusé (429), mistral-large
  hors offre (403), ministral-8b trop faible (référence inconnue jamais corrigée). Gemini : 5 requêtes par minute, 503.
- `interface/` (SF4, à valider avec Gautier) : interface Streamlit en conversation, `streamlit run interface/app.py`.
  `session.py` = logique testable sans navigateur (lancer, décider, lire, cas tiré du premier message : puces (suivies
  d'un espace) ou lignes avec « doit », « devra », « shall », « must » (`MODAL`) -> S2, sauf une phrase unique ou une
  ligne qui commence par un pronom après une phrase de besoin (« Il doit... » : besoin rédigé, 25/11 ; après une
  exigence, c'en est une autre), sinon S1 ; message fait seulement de mots d'accord (« ok », « Ok, c'est bon. », « Oui, je valide. ») = accord, tout autre
  message = refus commenté ; document collé dans le chat (8 lignes et plus, au moins 2 titres numérotés courts
  sans « doit », `session.est_document`) lu comme un document déposé, tableau collé une cellule par ligne
  recollé en rangées (`rangees_collees`) et liste sans puces après « ... doit ... : » reconnue (07/10, cahier
  des charges SHORAD : ses titres devenaient des exigences) ; bulle de l'ingénieur affichée dès l'envoi, mention « dicté au micro ») ; même stockage de reprise que
  `run.py --reprendre`. `app.py` = affichage (st.chat_message) ; sous la dernière proposition en pause seulement,
  anomalies SF3 regroupées par code et message, message complet et éléments concernés avec leur nom
  (`session.anomalies_groupees`, 30/09) ;
  boutons « Valider et exporter » (= « ok ») et « Demander une correction » (commentaire obligatoire = refus commenté),
  raccourcis du chat qui reste utilisable (clés `valider-|corriger-|envoyer-<run>-<n° de bulle>`) ; dictée vocale (`interface/voix.py` : micro de `st.chat_input(accept_audio=True)`, transcription Voxtral de
  Mistral avec la même clé, quel que soit le LLM choisi (avec un LLM non Mistral ou « faux », la barre latérale le
  rappelle, 28/11 ; sans clé Mistral, aucun micro et la barre latérale dit « Pas de micro », 30/11), une phrase par ligne pour que des exigences dictées donnent S2 ; une dictée n'est
  jamais envoyée directement : la transcription revient dans la zone de saisie (`voix.depouiller`, clé `saisie`)
  pour être relue, corrigée ou complétée, puis envoyée par Entrée ; `.env` relu à chaque interaction) ; dépôt d'un document
  (`interface/document.py` : trombone de `st.chat_input(accept_file="multiple")`, PDF via pypdf, Word .docx via
  python-docx, .txt/.md, extraction locale ; PDF lu en mode « layout » de pypdf (le mode par défaut rendait un mot
  par ligne sur un PDF Google Docs : exigences « doit » seules et nombres perdus, corrigé le 30/09), rangées de
  tableau sur deux lignes recollées (`tableaux_en_lignes`, colonnes = 5 espaces ou plus), lignes recollées en
  paragraphes (`en_paragraphes`), listes et tableaux Word une ligne chacun ; l'analyse part aussitôt, choix de
  l'équipe du 30/09 ; `session.cas_depuis_document`, plus strict que le chat : exigence = phrase avec
  doit/devra/shall (le reste du paragraphe au besoin), une par puce après « ... doit ... : », rangée de tableau
  finie par un niveau (Impératif, Critique, Souhaité...), ou identifiant client suivi d'un texte, gardé (suite en
  minuscule recollée après « : », « ; » ou « , » : 25/11, 3 exigences sur 27 du cahier AIDA en PDF coupées) ; titres
  numérotés et listes descriptives dans le besoin, que l'agent Exigences reçoit aussi (30/09 : il y ajoute
  les points sans « doit » non couverts, numérotés après les exigences fournies) ; texte extrait dans un dépliant sous
  la bulle ; document pendant une pause = nouvelle analyse ; PDF scanné, .doc, plus de 60 000 caractères refusés) ;
  projet Capella déposé par le même trombone (16/10, S3) : zip du dossier du projet ou .aird + .capella + .afm
  ensemble (`document.lire_projet`), recopié dans `sorties/projets/<id>/` (`session.dossier_projet`, jamais `cas/`) ;
  zip borné (aucun chemin hors du dossier, 200 Mo décompressés et 5 000 fichiers au plus, taille réelle comptée) ;
  .capella ou .afm manquant à côté du .aird, plusieurs .aird, projet mêlé à un document : refus lisible ; projet lié à
  une bibliothèque Capella (autre projet absent, `MissingResourceLocationError`) : arrêt lisible (`noeuds.motif_illisible`),
  pas encore pris en charge ; copie sans `.project` (trois fichiers déposés seuls) ou sans nature Capella : `.project`
  créé ou complété sur la copie (`export_capella.renommer_projet`), sinon Capella refusait de l'importer (07/11) ;
  vrais projets de test dans `tests/donnees/capella/` (Model Test 7.0 : SA remplie, 34 diagrammes, gardés à l'export ;
  py-capellambse, Apache-2.0) ; S3 lancé
  avec ce .aird en `modele_entree` et en `modele` (l'export en écrit une copie dans le dossier du run), besoin = message
  tapé avec le dépôt, sinon « <nom du projet> : compléter l'analyse système... » (`session.cas_depuis_projet`, nom
  lu dans le `.project`) ; jamais d'import direct pour un projet déposé ; habillage d'après la maquette Claude Design
  (palette inspirée de Thales, sans logo ni nom) dans `interface/style.css` et `.streamlit/config.toml`.
  Suivi en direct : chaque étape du graphe s'affiche dès qu'elle se termine (`st.status`, `session.lancer/decider(suivi=)`,
  `etape_lisible`), puis le déroulé est rangé sous la réponse. Onglet « Schéma » : `session.schema_dot` (DOT rendu par
  `st.graphviz_chart`, Système et acteurs, sous-fonctions dans leur fonction principale, chaîne mise en évidence) ;
  au-delà de 15 fonctions, vue repliée sur les fonctions principales (`session.replier`). Tests : `tests/test_interface.py` (AppTest).
  Audit du 29/09 : run courant dans l'adresse (`?run=`) et repris après rechargement, run interrompu poursuivi
  (`session.etat_run`, `poursuivre`) ; un seul déroulé par run (28/11, `session._ACTIFS` sous verrou, `RunEnCours` :
  page rechargée pendant un appel au LLM ou second onglet, état `en_cours`, la page attend la fin de l'étape sans
  boutons de décision, `app.attendre_les_agents` ; avant, le run était exécuté deux fois et son historique scindé) ;
  un message envoyé pendant le travail des agents n'est jamais une décision ;
  une question (« oui ? », « oui ？ ») n'est jamais un accord, ni un refus quand elle n'est faite que de mots d'accord
  (`session.question_d_accord` : décision redemandée, rien relancé, 25/11) ; « merci » après l'export ne relance rien ; LLM « faux » par
  défaut sans clé ; une valeur vide de `.env` n'efface pas une clé du terminal ; schéma en `st.fragment` ;
  propositions précédentes en résumé ; copie Capella téléchargée en zip ; aucune police téléchargée (Google Fonts
  retiré : seul appel sortant, le LLM) ; sélecteurs CSS react-aria de Streamlit 1.64.
  Commandes `/` du chat (16/10, retour du mentor, `docs/retours_mentor_2026-10-16.md` section 2) : `session.commande`,
  traitée avant tout le reste (jamais une analyse, ni un accord ou un refus, même pendant une pause ; aucun graphe
  lancé) : `/aide`, `/sa`, `/exigences`, `/documentaire` (rôle, réglages LLM et tours de correction, prompts dans
  des dépliants), `/<agent> ajoute : <consigne>`, `/<agent> reinitialiser`. Consignes personnalisées dans
  `sorties/consignes_personnalisees.json` (`prompts.lire_consignes`, `ajouter_consigne`, `reinitialiser_consignes` ;
  fichier retiré quand il n'en reste aucune), ajoutées à la fin du prompt système par `prompts.systeme(agent,
  consignes)` et passées au graphe par `construire_graphe(consignes=...)` depuis l'interface seulement (relues à
  chaque reprise ; ligne de journal quand elles s'appliquent) : sans consigne, prompts identiques ; `run.py` et le
  benchmark gardent les consignes par défaut (avertissement « non mesurée par le benchmark » dans `/sa` et
  `/exigences`). Tests : `tests/test_commandes.py`.
  Historique (16/10, retours du mentor §3) : barre latérale « Historique », bouton « Nouvelle analyse » et les 20
  analyses les plus récentes regroupées par jour (`session.lister_runs` : id, date de la dernière étape, titre =
  renommage, sinon `EtatSRD.titre`, sinon début du besoin ; scénario ; statut en pause, exporté, export incomplet,
  refusé, échec, interrompu ; run aux fichiers partiels ou corrompus ignoré). Conversation de chaque run enregistrée
  (`sorties/reprise/<id>_conversation.json`, `session.enregistrer_conversation`, à chaque réponse) ; un clic rouvre
  l'analyse par le même chemin que `?run=` (`session.conversation` : bulles, propositions, décisions, fichiers ;
  reconstituée depuis le cas pour un run de `run.py` ; état actuel ajouté si le run a avancé ailleurs). Ouvrir
  n'appelle jamais le LLM : un run en pause reste décidable, un run interrompu attend « Réessayer ». Renommer
  (`session.renommer`, champ `titre` des paramètres) ; supprimer après confirmation (`session.supprimer` : paramètres,
  cas, conversation, état SQLite et `sorties/<id>`, sauf les sauvegardes d'import direct `sauvegarde_*`).
  Finitions du 25/10 (tournage des vidéos) : analyse ouverte en évidence dans l'historique (sans info-bulle, détail
  dans « Cette analyse ») ; « Press Enter to apply » masqué (CSS) ; textes anglais de la zone de saisie (info-bulle du
  trombone, zone de dépôt, libellés d'accessibilité) traduits par un petit script de la page (`app.TRADUCTIONS`,
  Streamlit 1.64 n'a pas d'option) ; nombres accordés (`session.accord`, plus de « (s) ») ; espaces insécables
  (`session.insecables`) ; prompts des dépliants `/sa` recollés à l'affichage seulement (`session.recoller`) ; bulle
  d'export : phrase claire, nom du dossier, chemin complet dans un dépliant.
- `sf8/diagnostic.py` (SF8) : `python -m sf8.diagnostic [--appel codestral] [--modeles groq-gptoss]` vérifie Python, dépendances,
  clés API, Capella pour l'import automatique (installation complète, 7.0, add-on Requirements compilé, workspace
  libre ; avertissements non bloquants) et, en option, un appel réel (30/11 : une seule tentative, sans espacement,
  délai 120 s, car chaque tentative compte dans le quota du jour de Gemini ; un échec dit si le fournisseur a répondu,
  statut HTTP et délai des en-têtes, `reponse_recue` ; aussi utilisé par le test de clé de l'interface, qui enregistre
  une clé acceptée par une réponse 200 même si le modèle est trop lent). Installation de Capella : README. Installation en une commande : `installer.sh` (Linux, macOS) et
  `installer.ps1` (Windows) : Python 3.11/3.12/3.13 (3.12 préféré ; 3.13 vérifié le 25/09 : tests, démos, installation), `.venv`, dépendances, `.env` (jamais écrasé), diagnostic, démo S2
  hors ligne ; idempotents. Installation pas à pas gardée en alternative dans `README.md`. Versions figées dans
  `constraints.txt` (`pip install -r requirements.txt -c constraints.txt`, vérifié le 29/09 sous 3.11, 3.12, 3.13
  et depuis un clone neuf) ; à régénérer volontairement (procédure en tête du fichier).
  Clés en main (retours du mentor du 16/10, `docs/guide_demarrage.md`) : lanceurs double-clic `Lancer Agentic MBSE.bat`
  (Windows, CRLF, `.gitattributes`) et `.command` (macOS, exécutable dans git) : installeur appelé au premier lancement
  ou si `requirements.txt`/`constraints.txt` ont changé (copie témoin dans `.venv/installe/` ; `AGENTIC_LANCEUR=1`
  abrège sa fin), puis `streamlit run` sans invite e-mail, navigateur ouvert. Clé API dans l'interface
  (`interface/cle_api.py`) : encart « Configurer l'accès au LLM » sans aucune clé (ou « Changer de clé » dans la barre
  latérale) ; fournisseur au choix (29/11, `cle_api.ACCES` : Mistral payant à l'usage, Gemini et Groq gratuits ; 402
  expliqué ; Gemini testé avec `gemini-lite` = gemini-3.5-flash-lite, seul à répondre le 29/11 : gemini-3.8-flash
  de `gemini-flash` muet 120 s, gemini-2.5-flash 404 pour les nouveaux comptes, gemma-4-31b-it 503), appel de test `sf8.diagnostic.appel_test` avec son LLM, puis seule la ligne de sa clé dans `.env` réécrite
  (Gemini en premier depuis le 29/11 ; LLM du lancement : le premier de `ACCES` dont la clé est définie, `llm_par_defaut`) (créé
  depuis `.env.exemple`, commentaires et fins de ligne gardés, écriture atomique) ; clé jamais affichée (champ masqué,
  messages d'erreur masqués) ; « Continuer sans clé » garde le faux LLM. Non testé sur un vrai Windows ni un vrai Mac.
- CI : `.github/workflows/tests.yml` (Ubuntu 3.11, 3.12 et 3.13, Windows 3.12 ; ignorée si seule la doc change ; un push
  annule le run précédent) : lint ruff (règles dans `pyproject.toml`, version figée), diagnostic, tests, démos S1, S2 et
  S3 avec le faux LLM. `.github/workflows/installation.yml` :
  scripts d'installation sur machine vierge (Ubuntu, macOS, Windows, Python 3.12), lancés deux fois, seulement si
  l'installation change (ou à la demande). Quota de minutes GitHub Actions épuisé le 25/09 (Windows x2, macOS x10) :
  démos et benchmarks avec un vrai LLM à lancer en local avec `.env` de préférence. `.github/workflows/demo-llm.yml` : lancement manuel (onglet Actions, téléphone compris)
  avec un vrai LLM ; clés en secrets GitHub ; résumé lisible dans la page du run (`sf8/resume_ci.py`) et
  artefact `sorties`.
- Livraison au tuteur Thales (07/11, version 1.0.0, `sf8.VERSION`, affichée par le diagnostic) : `docs/livraison_tuteur.md`,
  `docs/questionnaire_tuteur.docx` (généré par `docs/questionnaire_tuteur.py` : A4, case « non essayé », confiance,
  relecture et corrections par analyse, rapport d'usage joint), `docs/notes_version_1.0.md`. Documents remis mis à jour
  après la recette Windows (28/11 : import direct, dictée qui part chez Mistral même avec `ollama-qwen`, S1 sur deux
  niveaux demandé et contrôlé, chiffres datés ; captures `docs/fiche_prise_en_main/etape4_*.png` refaites ; PDF de la
  note par pandoc (docx) puis LibreOffice, PDF de la fiche par Chromium). Rapport d'usage anonyme (`sf8/rapport_usage.py`,
  `python -m sf8.rapport_usage`, encart « Rapport d'usage pour l'équipe » de la barre latérale ; 28/11 : téléchargement
  sans réexécution de la page, fichier daté, heure de préparation affichée, statut `en_pause`/`interrompu` au lieu
  du « en_cours » du graphe, `rapport_usage.FINAUX`) : par analyse, durées
  de travail des agents et de relecture humaine (intervalles de l'historique LangGraph partant de la pause humaine),
  corrections, refus, réparations, anomalies restantes (codes), taille du modèle, appels et tokens, validation
  Capella ; aucun contenu (besoin, titre, noms, textes, chemins), commentaires des refus seulement sur option ;
  synthèse sur les seules analyses à vrai LLM. Avec un LLM distant, la barre latérale rappelle que le texte saisi
  sort du poste (données Thales : LLM local `ollama-qwen`). Séance de validation sur vrais postes avant livraison :
  `docs/seance_validation.md` (tiers sous Windows, Mac, régression `capellac`, diagrammes D1-D8, en-têtes de quota,
  benchmark). Retours du jury de la soutenance 2 et actions : `docs/retours_soutenance2.md`.
- Audit du 08/11 (`docs/audit_2026-11-08.md`) : interface limitée au poste (`server.address = "localhost"` dans
  `.streamlit/config.toml` et les lanceurs ; avant, joignable depuis tout le réseau) ; `session.supprimer` efface aussi
  le projet déposé (`sorties/projets/<id>`) s'il ne sert plus ; `session.corrections_automatiques(journal)` = vraies
  relances des agents par SF3, pour l'affichage et le rapport d'usage (le compteur `corrections` du graphe compte aussi
  le dernier contrôle de chaque cycle et les refus : il pilote la boucle et le benchmark, inchangé) ; confirmation de
  suppression réactivable ; `?run=` vérifié (`ID_RUN`) ; pypdf 6.21.4, certifi, langgraph-sdk montés (pillow bloqué
  < 13 par Streamlit : risque accepté).
- `studio/` (V2 « Atelier MBSE », Hugo, branche `feat/studio-v2-plug-and-play`, 30/11) : application de bureau Mac et
  Windows (lanceur natif Swift / pywebview, moteur figé par PyInstaller, installeurs DMG et Inno Setup avec Capella
  7.0.1 + Requirements, `studio/README.md`) sur le même moteur ; serveur HTTP local `studio/server.py` + interface
  JS sans dépendance `studio/web/`, contrat `studio/API_CONTRACT.md`. Démo sans clé (03/12) : trois cas enregistrés, tous proposés dans « Nouvelle analyse » (04/12 ; avant, S1 et S3 seulement dans Réglages),
  `drone_s2_provisoire` (S2), `ife_s1` (S1), `ife_s3` (S3, sans copie Capella : uuid du modèle IFE officiel absent).
  Docker (04/12, une seule image, celle de Hugo : `Dockerfile` en liste positive, python 3.12.13 figé, lecture seule,
  uid 10001, volume `/data`, port interne 18741, `studio/docker_entry.py`, `docker_health.py`, mode `--docker` du
  serveur, Capella refusé en 409 `capella_unavailable_docker`). Deux usages : **poste** (`compose.yaml`, paquet
  `V2/docker/` avec lanceurs .cmd/.sh, `127.0.0.1:18742`, clé saisie dans Réglages, release v2.2.0-docker-preview.1) et
  **serveur** pour Thales (`compose.serveur.yaml`, `docker/README.md`, `docker/mbse.env`, port 8080) : mode serveur
  seulement en Docker avec `MBSE_MODE_SERVEUR=1` (hôtes `MBSE_HOTES` en plus de 127.0.0.1/localhost du port publié,
  HTTP Basic facultatif `MBSE_UTILISATEUR`/`MBSE_MOT_DE_PASSE`, `/api/health` sans chemin des données) ; LLM interne
  imposé par `MBSE_LLM_URL`/`MBSE_LLM_MODELE`/`MBSE_LLM_CLE(_FICHIER)` (profil `custom`, réglages verrouillés : seuls
  la démo et ce LLM proposés ; consignes des agents figées aussi, 05/12 : 403 `settings_locked` sur ajout ou
  réinitialisation, formulaire masqué). Retours d'Oscar (04/12, commentaire de la PR #61) traités le 05/12 : mode
  serveur refusé sans identifiants, sauf `MBSE_AUTH_AMONT=1` (proxy ou SSO en amont, avertissement au démarrage ;
  `demarrer-serveur.sh` s'arrête avant `docker load`) ; HTTPS, proxy et SSO à la charge de Thales (HTTP Basic sans
  HTTPS = mot de passe en clair, dit dans `docker/README.md` et `LISEZMOI-serveur.md`) ; étape de migration Capella
  7.0.1 (« Wrong model version detected », modèle gardé en 7.0.0 pour rester ouvrable en 7.0.0) dans l'encart « Ouvrir
  le ZIP », le guide (section 7) et les deux LISEZMOI ; « Système » accentué ; ombre du lien d'évitement retirée ;
  **aperçu des livrables** : toutes les vues de `diagrammes/` exposées (architecture et une par chaîne, PNG et SVG,
  `_artifact_sources`), vignettes agrandies au clic, bouton « Aperçu » de la spécification (`specification.md` rendu
  par `rendreSpecification` sans innerHTML : titres, tableaux, puces, citations, vues), une vue comptée une fois ;
  05/12 : vue agrandie affichée en taille réelle au clic ou par Entrée (`imageZoomable` : SVG net, centrée sur le point
  cliqué, défilement ; proposé seulement si la vue grandit vraiment : IFE 3 200 px réduits à la fenêtre, noms
  d'échanges illisibles avant) ; `demarrer-serveur.sh` refuse aussi un identifiant sans mot de passe (ou l'inverse)
  et `MBSE_AUTH_AMONT` autre que 1, avant `docker load` (avant : conteneur refusé, 3 min d'attente). Capella absent de l'image (zip téléchargé). Diagrammes natifs [SAB]/[SDFB] activés
  dans la V2 le 04/12 (`studio/service.py` impose `CAPELLA_DIAGRAMMES=1`, réserve D5 en thème sombre connue ; la V1
  garde l'essai désactivé par défaut). Essai réel 03/12 dans le conteneur :
  S2 drone exporté en 52 s ; 04/12, image commune : les deux usages sains, 3 démos exportées en 8 s chacun, 401 sans
  identifiants, hôte inconnu 403. Autorité de certification facultative à la construction (`--secret id=ca`).
  Paquet serveur (04/12) : `python V2/docker/paquet_docker.py --serveur` (même image, `docker/compose.serveur.dist.yaml`,
  `demarrer-serveur.sh` : empreinte vérifiée, `docker load`, `mbse.env` créé depuis le modèle, attente de l'état sain ;
  `docker/smoke_serveur.py` ; guide `docker/LISEZMOI-serveur.md`) ; `studio-docker.yml` produit et vérifie les deux
  paquets. Essai local du 04/12 : paquets extraits installés depuis zéro, smoke poste de Hugo et smoke serveur OK.
  Tests : `tests/test_studio_serveur.py`, `tests/test_studio_docker.py`. Version V2 `2.3.0-preview` (05/12, alignée
  sur les guides : `studio/__init__.py`, lanceurs Windows et macOS, `.iss` ; release `v2.3.0-preview.1` publiée le 05/12
  par Oscar, avant la génération pas à pas : installeur Windows et deux paquets Docker). 05/12 : image reconstruite derrière le proxy TLS (`--secret id=ca`), smoke serveur OK.
  Guide d'utilisation (04/12) : `docs/guide_utilisation/guide_utilisation.pdf` (10 pages A4, généré par Chrome depuis
  le `.html`, captures du paquet poste ; 05/12 : vue en taille réelle, diagrammes natifs [SAB]/[SDFB] dans Capella avec la réserve
  du thème sombre, identifiants serveur obligatoires et `MBSE_AUTH_AMONT`, dépannage migration 7.0.1) et vidéo `docs/videos/atelier_mbse_guide.mp4` (1 min 43, motion design et vraies
  captures, source `docs/videos/guide_source/`, storyboard `docs/videos/storyboard.md`).
- Tests : `python -m pytest tests -q` (644 tests). Aucun ne doit dépendre du réseau ou d'une clé API. Lint :
  `ruff check .` (doit passer, comme en CI). Audit complet et feuille de route : `docs/audit_2026-09-29.md`.

## Prochaine étape (chemin critique)
Soutenance finale le **16/12** (documents `docs/soutenance_finale/`). Fait le 07/12 : release `v2.3.0-preview.1`
publiée, guide, vidéo et paquets (SwissTransfer, jusqu'au 22/12) envoyés au professeur. 11/12 : relecture de Hugo
(PR #69, `docs/soutenance_finale/REVUE_20261211.md`) fusionnée avec ajustements : 310/311 distinguent preuves V2
(gemini-lite) et historiques (codestral) : 14/24 critères initiaux satisfaits sur preuves V2, 5 autres satisfaits
avec codestral à remesurer (EF-01/02/03/04, ENF-01), soit 19/24 ; EF-04 corrigé (contrôle de traçabilité, non
bloquant), ENF-03 sans mesure réseau archivée. 103 = `Agentic_MBSE_Soutenance1_V2.pdf` du Drive (23/09, présenté le
24/09, empreinte identique au candidat de Hugo). Lot unique de 15 PDF dans `docs/soutenance_finale/pdf/` (projet
`#PFE27-T-3499`, `verifier_lot.py` OK) à déposer sur la plateforme le vendredi 11/12. Reste : récupérer les CSV
Gemini du 29/11 (Oscar), remesurer sur 5 runs (S1/S2, Capella), installation par un tiers sur un vrai Windows
(critère 4), retours du tuteur (rapport d'usage, questionnaire). Soutenance : mettre en valeur ce que l'équipe a
construit, sans répéter les chiffres (jury du 04/11).

## Conventions
- Python 3.12, pydantic v2, pytest. Code, commentaires et messages en français.
- Tester sans réseau : simuler le LLM (monkeypatch ou faux fournisseur).
- Ne jamais commiter de clé API (`.env` ignoré). Ne jamais modifier le modèle Capella d'origine, sauf
  import direct demandé par l'ingénieur (après accord et sauvegarde) ; jamais les modèles de `cas/`.
- Données envoyées au LLM : uniquement des cas publics (IFE, AIDA, drone de l'équipe).
- Travailler sur une branche et ouvrir une PR ; ne pas pousser directement sur `main`.
