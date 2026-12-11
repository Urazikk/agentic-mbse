---
titre: Journal des risques techniques actualisé
numero: 207
date: 11/12/2026
---

Bilan au 11/12/2026. Risques R1, R3, R4 et R7 identifiés en phase 1 ; les autres sont apparus en construisant.
**Réalisé** : le risque s'est produit. **Levé** : il ne peut plus se produire, ou sa cause est traitée et vérifiée.
**Ouvert** : il reste à la livraison.

| Risque | État à la livraison | Preuve ou événement | Conséquence sur la solution livrée | Recommandation pour un repreneur |
|---|---|---|---|---|
| R1 Quota LLM gratuit épuisé ou API indisponible | **Réalisé** | 29/11 : 402 `billing_no_api_budget_configured` sur le compte de l'équipe ; codestral, LLM mesuré et choisi, inutilisable sans facturation | LLM par défaut changé pour gemini-lite après 17 runs exploratoires ; démo sans clé (faux LLM) inchangée | Ne pas dépendre d'une offre gratuite : LLM interne (web app Docker) ou clé facturée ; remesurer `aida_liens` et `aida_s2` sur 5 runs à chaque changement de modèle |
| R1b Modèle gratuit devenu indisponible (Gemini) | **Ouvert** | Sur un poste le 29/11 : gemini-2.5-flash en 404 (nouveaux comptes), gemini-3.8-flash sans réponse en 120 s ; aucun en-tête de quota dans les réponses observées | Le LLM par défaut peut disparaître ; seul le compteur local signale le quota | Procédure prête (`docs/benchmark_sans_mistral.md`, « Décision ») : choisir un autre modèle avec `sf8.diagnostic --modeles`, le remesurer |
| R2 Qualité de la SA générée seule insuffisante | **Ouvert** | AIDA S2 : F1 fonctions 0,58 et liens 0,47 (gemini-lite, 5 runs) contre F1 liens 0,92 quand la SA est donnée | La SA est une proposition à relire, pas un modèle fini ; c'est pourquoi la validation humaine est obligatoire | Fixer un seuil avec un expert Thales ; améliorer les prompts SA en mesurant chaque essai (5 runs + témoin) |
| R3 Installation hors ECE non prouvée (critère 4) | **Ouvert** | Recette Windows de l'équipe (17 au 28/11) : corrections listées dans `docs/notes_version_1.0.md` ; CI sur machines vierges ; aucun essai chronométré par une personne extérieure | Critère 4 non démontré ; paquets V2 non signés (alerte possible au premier lancement) | Faire faire `docs/installation_tiers.md` par un tiers ; pour une diffusion, signer l'EXE et notariser le DMG |
| R4 Connaissance concentrée sur quelques membres | **Réalisé, atténué** | Commits : Simon, Oscar, puis Hugo (V2) ; soutenance 1 : deux membres sans prise de parole | Chacun présente son SF à la finale ; kit de transmission et CLAUDE.md décrivent tout le code | Commencer par le kit de transmission (313) et `CLAUDE.md`, qui tient l'état détaillé à jour |
| R5 Mesures bruitées, conclusions fausses | **Ouvert, atténué** | 06/10 : écart 0,64 contre 0,33 dû au bruit, d'où la méthode 5 runs + témoin. 29/11 : 1 à 5 runs par cas, code différent, sans témoin | La comparaison gemini-lite / codestral reste exploratoire | 5 runs + témoin quand c'est possible ; récupérer les CSV du 29/11 (poste d'Oscar) et les archiver |
| R6 En S3, l'agent modifie des éléments importés | **Ouvert** | IFE S3 : `ELEMENT_IMPORTE_MODIFIE` : 11 occurrences sur 2 runs gemini-lite (7 anomalies de tous types par run en moyenne) | Signalé à l'ingénieur, jamais appliqué à l'export : le modèle importé reste intact | Permettre des modifications voulues (renommage accepté par l'ingénieur) au lieu de les refuser |
| R7 Import automatique Capella limité à certains OS | **Ouvert, réduit** | `capellac` : Windows (29/09) et Mac ARM dans la V2 (30/11) ; absent de l'image Docker | Linux et Mac Intel : import manuel du zip dans Capella | Procédure manuelle documentée (`docs/verification_capella.md`) |
| R8 Diagrammes natifs mal formés (Sirius) | **Réalisé, contenu** | 21/11 : 6 points sur 8 OK ; D4 corrigé le 28/11, vérifié le 29/11 sur drone ; D5 KO en thème sombre le 30/11 | V1 : désactivés par défaut ; V2 : activés le 04/12 (décision de l'équipe), défaut détecté = `.aird` restauré ; schémas en image dans la spécification | Rendre la couleur des libellés indépendante du thème, refaire D1 à D8 |
| R9 Quota inconnu de l'ingénieur | **Ouvert, réduit** | Encart « Utilisation du LLM », alertes 80 % et 95 % ; aucun en-tête de limite dans les réponses Gemini observées | Avec Gemini, seule une limite saisie (`LIMITE_TOKENS_MOIS`) déclenche l'alerte | Renseigner la limite du compte dans `.env` |
| R10 Données Thales envoyées à un LLM public | **Ouvert, mitigé** | Avec un LLM distant, le texte saisi sort du poste ; la dictée part chez Mistral quel que soit le LLM | Avertissement dans l'interface ; en mode serveur Docker configuré, LLM interne imposé et réglages verrouillés (03/12) | Chez Thales : web app serveur avec LLM interne et HTTPS, ou Ollama local ; ne pas activer la dictée |
| R11 Web app partagée sans isolation des utilisateurs | **Ouvert** | Un moteur par conteneur, historique commun, analyses en file | Adapté à un pilote d'équipe, pas à un service multi-équipes | Un conteneur par équipe, ou authentification par utilisateur et historique séparé |
| R12 Dépendance à capellambse 0.8 | **Ouvert** | 4 contournements documentés dans `sf5/export_capella.py` | Une montée de version peut casser l'export | Version figée (`constraints.txt`) ; rejouer les tests SF5 et la validation `capellac` avant toute montée |

**Risques levés pendant la construction** (détail : `docs/soutenance2/4_journal_des_risques.md`) : DCOM_20 (échange branché sur une
fonction décomposée, 0/3 puis 5/5 runs acceptés par Capella le 15/10), SA démesurées (échanges des chaînes déduits
par le code, 06/10), erreurs du modèle IFE d'origine comptées comme nôtres (07/10), noms de fichiers avec espaces
(29/09), faux « workspace utilisé » (29/09), vue Thales absente du Capella public (26/09), même analyse exécutée deux
fois après rechargement de la page (28/11).

**À récupérer.** Les retours du tuteur (rapport d'usage, questionnaire), attendus avant le 07/12, ne sont pas une
preuve acquise : aucun résultat n'en est repris ici.
