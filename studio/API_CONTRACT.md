# API locale du Studio V2

Origine : `http://127.0.0.1:18741` (mode serveur Docker : hôtes de `MBSE_HOTES`, HTTP Basic facultatif, `docker/README.md`). JSON UTF-8. Les mutations exigent
`X-MBSE-Token`, obtenu par `GET /api/config` (`csrf_token`). Aucun CORS externe.

- `GET /api/health` → `{app:"pfe-mbse-studio", version, ready:true, data_root}`.
  `data_root` est le chemin absolu résolu de la racine des données de cette installation. Le lanceur vérifie
  cette racine et la version avant de réutiliser un moteur déjà présent sur le port local.
- `GET /api/config` → `{providers:[{id,label,configured,local,model,base_url,custom_url,console_url,
  description,requires_key,key_saved}], default_provider,
  demo_cases:[{id,label,description}], capella:{installed,auto_import:false}, csrf_token}`.
  `configured` indique que les réglages requis sont présents ; cela ne prouve pas que la clé fonctionne.
  Pour Ollama, `available` et `configured` sont vrais seulement si le serveur local répond et si le modèle
  sélectionné apparaît dans `/api/tags` (sonde de 0,5 s, cache 5 s, sans génération). `availability_message`
  explique l'absence du serveur ou du modèle. Les champs restent modifiables même si Ollama est absent.
  Les profils Gemini partagent leur clé, comme les profils Mistral. La démo n'a pas de champs modèle/adresse/clé.
  `demo_cases` : trois cas rejoués sans clé ni réseau (`drone_s2_provisoire` S2, `ife_s1` S1, `ife_s3` S3 ;
  `copie_capella:false` pour `ife_s3`, dont les uuid viennent du modèle IFE officiel non fourni).
  `settings_locked` : vrai en mode serveur quand l'administrateur impose le LLM (`MBSE_LLM_URL`, voir
  `docker/README.md`) ; seuls `faux` et `custom` sont alors listés, `POST /api/config` et une analyse avec un
  autre fournisseur renvoient 403 `settings_locked`, `POST /api/config/test` teste le LLM imposé.
- `POST /api/config` (alias `/api/config/llm`) : `{provider,api_key?,model?,base_url?,remove_key?}`.
  Enregistrement local uniquement, sans appel distant. Clé jamais renvoyée. `api_key:""` conserve la clé ;
  `remove_key:true` la supprime du fichier et du processus pour tous les profils du même fournisseur.
  Supprimer une clé ne change pas le fournisseur sélectionné par défaut.
  `model:""` rétablit le modèle proposé. L'adresse est modifiable si `custom_url:true` : profil `custom`
  (Chat Completions compatible OpenAI avec réponses JSON) ou `ollama-qwen` (serveur de ce poste uniquement).
  HTTPS obligatoire pour une adresse distante ; aucune clé, aucun identifiant ou paramètre dans l'URL.
  Changer d'adresse avec une clé enregistrée exige de saisir explicitement la clé de la nouvelle adresse,
  ou de supprimer l'ancienne. Les profils supplémentaires sont `gemini-lite`, `openai`, `openrouter`, `custom`.
- `POST /api/config/test` : même formulaire → `{ok,message,latency_ms,model}`.
  Un clic explicite déclenche un petit appel JSON sans données métier (texte fixe), sans nouvelle
  tentative ni redirection. Plafond de réponse et délai selon le modèle (`providers.budget_test`) :
  1 024 tokens et 30 s, 4 096 tokens et 90 s pour un modèle qui raisonne, 256 tokens et 60 s pour Ollama.
  Réponse vide ou coupée = échec explicite. Un succès ne garantit ni quota, ni coût, ni qualité. L'appel utilise la clé saisie, ou la clé déjà enregistrée si le champ est vide.
  Il ne change pas les réglages et ne conserve pas une clé transitoire. Le compte peut décompter cet appel.
  Un refus du fournisseur renvoie `ok:false` et un message nettoyé ; aucune réponse brute ni clé n'est renvoyée.
  Les réglages et les tests sont refusés pendant une analyse en cours.
- `POST /api/uploads` : multipart `files` (répétable), `text` facultatif →
  `{upload_id,kind,names,text,scenario,requirements_count}`. Pas d’analyse déclenchée.
- `POST /api/sessions` : `{text?,upload_id?,case_id?,provider?,max_corrections?:3,title?,step_by_step?:false}`
  → HTTP 202 `{job_id,session_id:null}`. Démo : `provider:"faux"` exige un cas
  enregistré, par exemple `case_id:"drone_s2_provisoire"` ; pas de besoin personnalisé silencieusement ignoré.
  `step_by_step:true` (génération pas à pas) : une première pause après l'agent SA (`stage:"sa"`), puis la
  proposition complète (`stage:"final"`) ; seule la décision à l'étape `final` peut créer des fichiers.
- `GET /api/jobs/{job_id}` → `{id,state:"queued"|"running"|"done"|"failed",
  session_id,steps:[string],error:null|{code,message}}`. Polling conseillé 750 ms.
- `GET /api/sessions` → `{sessions:[{id,title,status,updated,scenario,requirement_count}]}`.
- `GET /api/sessions/{id}` → `{id,title,status,revision,provider,
  view:{en_pause,pause,etape,pas_a_pas,etat,journal,fichiers,corrections,refus,max_corrections,consommation,llm},
  model,anomalies,demo,artifacts:[{id,name,kind,url,size}],steps:[string],
  stage:"sa"|"final"|null,step_by_step}`. `stage` : étape de la pause (`null` hors pause).
- `POST /api/sessions/{id}/decision` : `{verdict:"accord"|"refus",comment?:"",revision}`
  → HTTP 202 `{job_id,session_id}`. Refus : commentaire obligatoire. Révision obsolète,
  double accord ou analyse occupée : HTTP 409. Accord explicite avant tout export. À l'étape `sa`, l'accord lance
  l'agent Exigences (aucun fichier) et le refus relance l'agent SA seul.
- `POST /api/sessions/{id}/resume` : `{revision}` → même enveloppe de job.
- `POST /api/sessions/{id}/revise` : `{revision,comment,step_by_step?:false,scope?:"model"}` → HTTP 202 `{job_id,session_id:null}`.
  Faire évoluer une analyse exportée (aller-retour) : nouvelle analyse qui repart de la version approuvée avec la
  demande `comment`, même scénario, mêmes entrées, même fournisseur et même modèle Capella d'origine ; titre
  « Modification : <titre> ». L'analyse d'origine et ses livrables ne changent pas ; rien n'est écrit avant un
  nouvel accord. `scope:"model"` (défaut) propose des changements de modèle et d'exigences.
  `scope:"document"` ne rappelle ni SA ni Exigences : titre, besoin, éléments et liens sont conservés ; après
  un nouvel accord, seule la prose de la spécification est rédigée (introduction, contexte, capacités).
  Dans ce mode `step_by_step` est désactivé et un refus reste dans la portée rédactionnelle.
  Le Markdown précédent est copié dans le cas de révision (40 000 caractères maximum, sans troncature) ; s'il
  est absent ou dépasse la limite, la rédaction seule est refusée lisiblement. Ce n'est pas une synchronisation
  des fichiers téléchargés puis modifiés dans Word/Capella. Une copie Capella modifiée se redépose en S3.
  Erreurs : 400 `invalid_revision_request` (demande vide), `invalid_step_by_step`, `invalid_revision_scope`,
  `command_not_allowed` ; 403 `settings_locked` ; 409 `busy`, `stale_revision`, `not_revisable` (analyse non
  exportée ou importée directement), `demo_revision` (exemple enregistré, rejoué sans IA).
  Le détail ajoute `revisable` (bouton « Demander une modification »), `revised_from` (analyse d'origine),
  `change_request` (demande), `revision_scope:"model"|"document"` et, en pause, `changes:{ajoutes,modifies,supprimes,titre?}` (éléments `{id,nom,type}`
  changés par rapport à la version approuvée ; un lien changé compte comme une modification de son exigence).
  Les éléments modifiés incluent `details:[{champ,avant,apres}]`, dont `fonctions_sources` pour les liens.
  Les valeurs restent des données affichées comme texte, jamais interprétées comme du HTML.
- `GET /api/sessions/{id}/artifacts/{artifact_id}` : téléchargement réel autorisé.
  Modèle Capella fourni en ZIP complet, jamais comme `.aird` seul. Les fichiers d'une analyse terminée restent
  disponibles pendant une validation Capella, même si `status:"running"`. Un graphe actif ou interrompu avant
  la fin de la rédaction garde ses téléchargements fermés : aucun fichier en cours d'écriture n'est servi.
- `POST /api/usage-report` : `{include_comments?:false}` (jeton local obligatoire) →
  `{report_id,filename,prepared_at,include_comments,report,markdown,download_url}`. Rapport d'usage de l'équipe
  (`sf8.rapport_usage.resumer`, `synthese`, `en_markdown`) sur les analyses de cette V2 : mesures seulement (durées
  de l'historique LangGraph, corrections, refus, réparations, anomalies par code, taille, appels, tokens, validation
  Capella de la V2), fournisseur et modèle sans adresse ; ni besoin, titre, nom, texte, chemin ou clé. Commentaires
  des refus seulement si `include_comments:true`. Analyse en cours ou illisible : non incluse (`analyses_ignorees`).
  Lecture seule des analyses ; l'aperçu est enregistré tel quel (5 derniers gardés). Aucun envoi.
- `GET /api/sessions/rapport-usage/artifacts/{report_id}` : téléchargement du fichier exact de l'aperçu (JSON,
  `Content-Disposition: attachment`). Forme des livrables, seule acceptée par les fenêtres natives ; `report_id` =
  32 caractères hexadécimaux aléatoires, jamais un identifiant d'analyse.
- `POST /api/sessions/{id}/capella` : `{revision,open:false|true}` → HTTP 202 job.
  Après export uniquement : copie, import et validation explicites dans `Modeles/Workspace-V2`.
  `open:true` ouvre Capella après validation réussie ; un projet déjà validé est réutilisé.
  Workspace verrouillé avant import : erreur 409 `capella_busy`, fermer Capella puis réessayer.
  Le détail ajoute `capella:{status,errors,warnings,project,notes,report,complete,disabled_rules}` ;
  `complete:false` signale des règles non évaluées, listées dans `disabled_rules` : la validation est partielle.
  `report` est un lien
  de téléchargement du rapport HTML réel. Un job terminé peut avoir une validation Capella `failed`.
  La configuration ajoute `capella.version` et `capella.requirements` (module présent).

- `GET /api/agents[?session_id=]` → `{agents:[{id,label,role,instructions:[string],text,sections:[{title,text}]}],
  help,provider,model,max_corrections,scope:"v2",revision,busy}`. Agents `sa`, `exigences`, `documentaire`.
  `text` : contexte Markdown (rôle, réglages, consignes personnalisées) ; `sections` : prompt système complet
  (consignes comprises) et consignes par défaut, à afficher repliées. `help` : aide des commandes en Markdown.
  Sans `session_id` : fournisseur et modèle par défaut, `max_corrections:3`. Avec `session_id` : fournisseur,
  modèle et `max_corrections` épinglés par cette analyse, même si le défaut a changé depuis. Jamais de clé.
  `revision` : empreinte du fichier des consignes. `busy` : analyse en file ou en cours, ou test de connexion.
  Lecture seule, sans réseau ni clé, permise pendant une analyse.
- `POST /api/commands` : `{command, session_id?, revision?}` → HTTP 200, mêmes champs que `GET /api/agents`
  (état actualisé) + `{command,session_id,agent,action:"help"|"context"|"add"|"reset"|"unknown",changed,text,
  sections}` ; ici `text`/`sections` sont la réponse à la commande. Commandes de l'interface de l'équipe :
  `/aide` (`/help`, `/`), `/sa`, `/exigences` (`/req`), `/documentaire` (`/doc`), `/<agent> ajoute : <consigne>`,
  `/<agent> reinitialiser` (`reset`). Une commande ne lance, ne reprend ni ne décide jamais une analyse et ne
  produit aucun export ; seul le fichier `Donnees/analyses/consignes_personnalisees.json` peut changer (écriture
  atomique, 600 sous POSIX ; fichier retiré quand il n'en reste aucune). Les consignes s'ajoutent à la fin du
  prompt système des agents pour les analyses V2 suivantes et pour les corrections d'une analyse en pause (relues à
  chaque reprise). Erreurs : 400 `invalid_command` (vide, plus de 6 000 caractères), `not_a_command` (sans « / »),
  `invalid_fields`, `invalid_revision`, `invalid_id` ; 404 analyse inconnue ; 409 `busy` (ajout ou
  réinitialisation pendant une analyse en file ou en cours ou un test de connexion), `stale_revision` (`revision`
  fournie et périmée), `instructions_limit` (20 consignes par agent, 40 au total, 20 000 caractères au total),
  `unsafe_instructions` (fichier des consignes lien symbolique ou hors des données V2 : refusé aussi par la
  lecture des agents, le lancement, le détail et la reprise d'une analyse).
- Un texte commençant par « / » est refusé comme besoin (`POST /api/sessions`, champ `text` de
  `POST /api/uploads`) et comme commentaire de décision : 400 `command_not_allowed`, à taper dans l'espace Agents.

Statuts d’analyse : `running`, `awaiting_review`, `exported`, `export_incomplete`,
`rejected`, `failed`, `interrupted`. Erreurs : `{error:{code,message}}`.
L’état `model` est le contrat `EtatSRD` existant (capacites, fonctions, echanges,
chaines, exigences, liens, contraintes). Les étapes indiquent les nœuds terminés.
La validation réelle dans Capella n’est jamais déduite du seul export : import automatique désactivé.

Les données sont propres à V2 sous `PFE_MBSE_ROOT/Donnees`. Aucun chemin de fichier
fourni par le client n’est accepté comme source d’export ou modèle original.
Une analyse conserve son profil de modèle/adresse, sans clé. Changer le modèle par défaut n'altère pas une
analyse en pause. Si son adresse d'API a changé, la reprise est refusée avant tout appel pour éviter d'envoyer
la nouvelle clé à l'ancienne adresse ; il faut rétablir les réglages de cette analyse avant de la reprendre.

## Exécution Docker

`GET /api/config` ajoute `capabilities: {runtime: "docker" | "desktop", capella_native: boolean}`.
En Docker, `capella_native` vaut `false`, `capella.installed` vaut `false` et `capella.message`
explique comment télécharger le ZIP puis l'importer dans Capella sur le poste. En mode bureau,
`capella_native: true` indique que l'action native est prise en charge ; `capella.installed`
reste le diagnostic de présence de Capella. `capella.message` vaut alors `null`.

L'export du modèle et des documents reste disponible dans les deux modes. En Docker,
`POST /api/sessions/{id}/capella` répond immédiatement `409 capella_unavailable_docker`
sans lancer de job. Une exportation réussie ne constitue pas une validation par Capella.

Le mode bureau reste lié à `127.0.0.1`. Seul `--docker` autorise `--host 0.0.0.0`,
dans le conteneur. `--public-port` définit les deux Host admis, `127.0.0.1:<port>` et
`localhost:<port>`. Origin doit correspondre exactement à `http://` + Host et les
mutations conservent `X-MBSE-Token`. Compose publie uniquement sur `127.0.0.1:18742`
par défaut ; l'interface utilise des URL relatives.
