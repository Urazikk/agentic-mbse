# Benchmark sans offre gratuite Mistral (29/11/2026)

## Constat (29/11/2026)

L'offre gratuite « Experiment » de Mistral n'existe plus : l'API répond `402` (`billing_no_api_budget_configured`,
« You need a subscription to access this API ») tant que la facturation à l'usage n'est pas activée, même avec une
limite de dépense réglée sur la clé. `codestral`, le LLM mesuré et choisi par défaut (30 runs validés sur 30,
F1 liens 0,94 sur `aida_liens`, `docs/benchmark_2026-10-06/`), n'est donc plus utilisable sans payer. Décision du 29/11, après les mesures
ci-dessous : `gemini-lite` devient le LLM par défaut (section « Décision »).

## Ce que coûte un run (mesures codestral du 06/10, médianes sur 5 runs)

| Cas | Appels au LLM | Tokens (entrée + sortie) |
|---|---|---|
| `drone_s2_provisoire` | 2 | 7 300 |
| `ife_s1` | 2 | 11 300 |
| `aida_s1` | 6 | 45 000 |
| `aida_s2` | 6 | 74 000 |
| `aida_liens` | 6 | 84 000 |
| `ife_s3` | 6 | 103 000 |

Un appel sur AIDA ou IFE S3 fait 12 000 à 17 000 tokens. Un autre LLM peut demander plus de corrections, donc plus
d'appels.

## Les options et leurs limites

Limites des offres gratuites relevées par des tiers en 10-11/2026, **non confirmées par les fournisseurs** : les
relire dans la console de chaque compte (Google AI Studio, page des limites ; console Groq, « Limits ») avant de
planifier.

| Option | Limites | Conséquence pour le benchmark |
|---|---|---|
| Gemini Flash gratuit (`gemini-flash`, gemini-3.8-flash) | environ 5 requêtes par minute et 20 par jour, par projet Google | 29/11 : aucune réponse en 120 s ; inutilisable en l'état |
| Gemini Flash-Lite gratuit (`gemini-lite`, gemini-3.5-flash-lite) | environ 15 requêtes par minute et 500 par jour (relevé de tiers) | 29/11 : répond en 1 s ; volume suffisant, modèle plus léger : qualité à mesurer |
| Groq gratuit (`groq-gptoss`, gpt-oss-120b) | environ 30 requêtes par minute, 1 000 par jour, 8 000 tokens par minute, 200 000 tokens par jour | un appel AIDA (12 000 à 17 000 tokens) dépasse la limite par minute : risque de refus sur AIDA, à vérifier d'abord sur le drone ; 2 ou 3 runs AIDA par jour au plus |
| Mistral payant (`codestral`) | facturation à l'usage, 0,30 $ par million de tokens en entrée et 0,90 $ en sortie (tarif affiché en 11/2026) | moins de 0,05 $ par run AIDA, environ 1 à 1,5 $ pour 6 cas x 5 runs ; chiffres actuels gardés, aucun re-benchmark nécessaire |
| Ollama local (`ollama-qwen`) | aucun quota ; contexte et vitesse selon la machine | qualité non mesurée ; utile pour la confidentialité, pas pour remplacer codestral sans mesure |

Données : sur l'offre gratuite de Gemini, les conditions de Google prévoient l'usage des contenus pour améliorer
ses produits, sauf pour les utilisateurs de l'Espace économique européen, de la Suisse et du Royaume-Uni (à
relire au moment de l'essai). La règle du projet ne change pas : seulement des cas publics (IFE, AIDA, drone de
l'équipe).

## Protocole proposé

Chaque membre utilise **sa propre clé** (jamais une clé partagée ni commitée) ; les quotas comptent par compte ou
par projet, ce qui permet de répartir les runs.

1. Vérifier la clé et le nom réel du modèle :
   ```
   python -m sf8.diagnostic --appel gemini-lite
   python -m sf8.diagnostic --modeles gemini-flash      # noms exacts ; GEMINI_MODELE dans .env pour en changer
   ```
   Essais du 29/11 (poste d'Oscar, clé gratuite, un seul appel de 120 s au plus) : `gemini-3.8-flash` ne
   renvoie rien en 120 s ; `gemini-2.5-flash` est refusé aux nouveaux comptes (404, Google conseille son API
   « Interactions », que le projet n'utilise pas) ; `gemma-4-31b-it` est surchargé (503) ; `gemini-3.5-flash-lite`
   (`gemini-lite`) et `gemini-flash-lite-latest` répondent en environ 1 s. Les essais ci-dessous utilisent donc
   `gemini-lite`.
2. Essai sur le petit cas (2 appels) :
   ```
   python -m benchmark.graphe --cas cas/definitions/drone_s2_provisoire.json --fournisseurs gemini-lite --runs 1
   ```
3. Mesure qui compte, 5 runs chacun (méthode du 06/10) : `aida_liens` (agent Exigences seul, référence codestral
   F1 liens 0,94) et `aida_s2` (chaîne complète, référence 5/5 validés, F1 fonctions 0,50) :
   ```
   python -m benchmark.graphe --cas cas/definitions/aida_liens.json --fournisseurs gemini-lite --runs 5
   python -m benchmark.graphe --cas cas/definitions/aida_s2.json --fournisseurs gemini-lite --runs 5
   ```
   Avec 20 requêtes par jour (Gemini Flash), une série de 5 runs AIDA demande 2 jours ou 2 clés ; `gemini-lite` a
   tenu les 10 runs AIDA puis les 6 suivants dans la même soirée.
4. Assembler les CSV de tous les membres dans un dossier, puis :
   ```
   python -m benchmark.graphe --fusionner <dossier>
   ```
5. Comparer aux chiffres codestral (`docs/benchmark_2026-10-06/README.md`) : runs validés, F1 liens sur
   `aida_liens`, F1 fonctions sur `aida_s2`, corrections, anomalies restantes (`codes_anomalies`). Copier les
   tableaux dans `docs/benchmark_<date>/` avec la méthode, comme le 06/10.

## Résultats de `gemini-lite` (29/11, poste d'Oscar, code de la PR 59)

Moyennes ; codestral = séries du 06/10 (`docs/benchmark_2026-10-06/`, code de la PR 36, 5 runs par cas). Les
deux séries ne mesurent pas le même code (contrôles SF3 ajoutés depuis), et codestral ne peut plus être remesuré
sans facturation. CSV détaillés restés sur le poste d'Oscar (`benchmark/resultats/`).

| Cas | Runs | Validés | Appels | Tokens | Corrections | Anomalies restantes | F1 fonctions | F1 liens | Codestral (06/10) |
|---|---|---|---|---|---|---|---|---|---|
| `drone_s2_provisoire` | 1 | 1/1 | 4 | 12 900 | 1 | 0 | - | - | 2 appels, 7 300 tokens |
| `aida_liens` | 5 | 5/5 | 2 | 26 100 | 0 | 0 | 1,0 | 0,92 | F1 liens 0,94 (0,88 à 0,98), 5,2 appels, 76 600 tokens |
| `aida_s2` | 5 | 5/5 | 3,2 | 27 000 | 0,6 | 0 | 0,58 | 0,47 | F1 fonctions 0,50, liens 0,29 (0,15 à 0,55 selon le run) |
| `ife_s3` | 2 | 2/2 | 6 | 68 300 | 3 | 7 | 0,77 | - | F1 fonctions 0,49, 11,6 anomalies restantes |
| `aida_s1` | 2 | 2/2 | 2 | 6 600 | 0 | 0 | 0,53 | - | F1 fonctions 0,32 |
| `ife_s1` | 2 | 2/2 | 2 | 6 900 | 0 | 0 | 0,20 | - | F1 fonctions 0,16 |

Lecture : au moins équivalent à codestral sur toutes les mesures, avec 2 à 6 fois moins de tokens et moins de
corrections. Les écarts favorables (F1 liens d'`aida_s2`, F1 fonctions) restent dans le bruit d'une série de 5 runs
ou moins : « au moins équivalent », pas « meilleur ». En `ife_s3`, les anomalies restantes sont surtout
`ELEMENT_IMPORTE_MODIFIE` (11 sur 2 runs), comme avec codestral.

Analyse complète jusqu'à Capella (`orchestration.run`, `aida_s2`, modèle vide, accord automatique) : SA de 16
fonctions (référence AIDA : 22), 4 tours de correction, 9 appels, 80 000 tokens, spécification Word rédigée ; **export
incomplet** : 2 échanges en boucle (une fonction reliée à elle-même) restés après les 4 tours, acceptés par l'accord
automatique, puis refusés par Capella (DCOM_23). Le message de SF3 (`BOUCLE`) ne disait pas quoi changer ; il nomme
depuis la fonction, la règle et le champ à corriger.

Relance après ce correctif (même commande, 29/11) : **exporté**, validation Capella **0 erreur**, 67 avertissements ;
SA de 18 fonctions, 12 échanges, 17 exigences et 22 liens ; 1 tour de correction (4 anomalies, puis 0), 5 appels,
42 000 tokens ; spécification Word rédigée. Évaluation de ce run : F1 fonctions 0,92, liens 0,67, capacités 0,29,
échanges 0,04 (codestral, 06/10 : capacités 0,0 et échanges 0 à 0,03 sur aida_s2 ; l'appariement des échanges par
nom reste très strict). Aucune boucle n'est apparue : ce run ne dit pas si le nouveau message suffit à les faire
corriger. Un seul run : à confirmer par l'usage.

## Décision (29/11)

L'équipe fait de `gemini-lite` le LLM par défaut : `PAR_DEFAUT` (`benchmark/fournisseurs.py`), Gemini en premier
dans l'encart de clé (`interface/cle_api.ACCES`, « gratuit, recommandé »), chiffres des documents remis remplacés
par ceux du 29/11, tuteur prévenu dans la note de livraison (il avait demandé Mistral en priorité). `codestral`
reste disponible avec une clé Mistral facturée, et ses chiffres du 06/10 restent cités comme historique.

Risques suivis : Google retire vite ses modèles (gemini-2.5-flash refusé aux nouveaux comptes au 29/11), quotas
gratuits non publiés par Google, aucun en-tête de limite dans les réponses de Gemini. Si gemini-3.5-flash-lite
disparaît : choisir un autre modèle (`sf8.diagnostic --modeles gemini-flash`), le mettre dans `gemini-lite` et
remesurer `aida_liens` et `aida_s2` sur 5 runs.
