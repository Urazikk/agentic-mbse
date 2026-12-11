---
titre: Fiche des scénarios de démonstration
numero: 314
date: 11/12/2026
---

Soutenance du 16/12, démonstration au cœur des 45 minutes. Statut : **réel** (exécuté en direct), **préenregistré**
(rejoué à partir de réponses enregistrées), **tiers** (utilisé tel quel). Poste de démo : Windows avec Capella 7.0.1,
Requirements 0.14 et une clé gemini-lite ; poste de secours : Mac ARM avec l'application V2.

| # | Scénario | Objectif | SF et exigences couverts | Statut des éléments | Résultat attendu | Plan B |
|---|---|---|---|---|---|---|
| D1 | **Nominal de bout en bout** : 5 exigences de drone tapées dans le chat (S2), relecture, accord, export, validation Capella, ouverture de la copie dans Capella | Montrer la chaîne complète sur une entrée réelle | SF1 à SF7 ; EF-01, 04, 07, 08, 09, 11 ; ENF-01 | réel (LLM gemini-lite : tiers ; Capella : tiers) | proposition en moins de 1 min, export et 0 erreur Capella en moins de 3 min ; copie ouverte sans erreur | Même analyse avec le faux LLM (préenregistré, annoncé comme tel) ; captures Capella `docs/captures/` |
| D2 | **Refus commenté** : sur D1, « Demander une correction » avec un commentaire (ajouter une fonction), nouvelle proposition | Montrer que l'ingénieur décide et que rien n'est écrit avant son accord | SF4, SF2 ; EF-07 | réel | nouvelle proposition qui tient compte du commentaire ; aucun fichier de modèle avant l'accord | Scénario enregistré `s2_refus_puis_correction` (préenregistré) |
| D3 | **Valeur ajoutée : contrôles et correction** : anomalies SF3 affichées, réparation de forme, correction ciblée ; puis ce que Capella refuserait (règle DCOM_20, échange sur une fonction mère) | Montrer ce que l'équipe a construit autour du LLM | SF3, SF6 ; EF-04, 09, 12 | réel (journal du run) ; extrait du benchmark | le journal liste anomalies et réparations ; une copie avec boucle refusée par `capellac`, puis corrigée | Scénario enregistré `s2_forme` ; rapport `capellac` du 29/11 |
| D4 | **Cas limite S3** : dépôt d'un projet Capella (zip) à compléter | Montrer la conservation des éléments importés | SF1, SF3, SF5 ; EF-03 | réel | éléments importés conservés ; modifications signalées, non appliquées | Démo IFE S3 enregistrée (« Explorer », préenregistré) |
| D5 | **Situation dégradée : sans clé ni réseau** : Wi-Fi coupé, « Explorer l'exemple » sur S1, S2 et S3 | Montrer la disponibilité hors ligne et la démo du professeur | SF8 ; ENF-06, ENF-11 | préenregistré (annoncé) | trois analyses jusqu'aux livrables, sans appel réseau | Aucun : ne dépend que du poste |
| D6 | **Web app Docker** : navigateur vers le conteneur, identifiants demandés, réglages verrouillés sur le LLM interne, une analyse | Montrer le déploiement prévu chez Thales | SF8 ; ENF-12, ENF-03 | réel (conteneur sur le poste de démo) | 401 sans identifiants ; seuls démo et LLM interne proposés ; analyse exportée | Capture du 03/12 et `docker/README.md` |
| D7 | **Mesure devant le jury** : chronomètre de D1 et compteur de tokens affiché sous la réponse ; si le temps le permet, `python -m benchmark.graphe --cas cas/definitions/drone_s2_provisoire.json --fournisseurs gemini-lite --runs 1` | Mesure réelle comparée à l'objectif | indicateurs I1, I5, I6 | réel | durée < 180 s, tokens du même ordre que le benchmark (13 000) | Données brutes du 29/11 (`docs/benchmark_sans_mistral.md`) |
| D8 | **Manipulation demandée par le jury** : le jury dicte ou tape ses propres exigences, ou dépose un PDF | Montrer que rien n'est préparé | SF1 à SF5 | réel | proposition relisible ; anomalies éventuelles affichées, pas cachées | Si quota : même entrée avec un LLM de secours (Groq ou Mistral facturé), annoncé |

## Répartition proposée (environ 20 min)

D1 et D2 (8 min, Simon aux commandes, Gautier sur la validation) ; D3 (4 min, Simon et Hugo) ; D4 (3 min, Oscar sur
Capella) ; D5 et D6 (3 min, Hugo et Mathis) ; D7 (2 min, Nicolas) ; D8 selon les demandes du jury.

## Risques de la démonstration et parades

| Risque | Parade préparée |
|---|---|
| Quota Gemini atteint, réseau de la salle indisponible | Faux LLM (D5), annoncé comme préenregistré ; partage de connexion d'un téléphone |
| Capella lent à s'ouvrir sur le poste de démo | Ouvrir Capella avant la soutenance sur un workspace vide ; captures de secours |
| Proposition avec anomalies restantes | La montrer telle quelle : c'est le rôle de la validation humaine (refus commenté) |
| Docker indisponible sur le poste | Conteneur lancé et vérifié la veille ; à défaut, capture et chiffres du 03/12 |

Vérification de la veille : `python -m sf8.diagnostic --appel gemini-lite`, D1 complet une fois, `docker compose -f compose.serveur.yaml ps`
(état `healthy`), démo sans réseau (D5), batterie et adaptateur vidéo.
