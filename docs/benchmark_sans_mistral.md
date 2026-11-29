# Benchmark sans offre gratuite Mistral (à lancer, 12/2026)

## Constat (29/11/2026)

L'offre gratuite « Experiment » de Mistral n'existe plus : l'API répond `402` (`billing_no_api_budget_configured`,
« You need a subscription to access this API ») tant que la facturation à l'usage n'est pas activée, même avec une
limite de dépense réglée sur la clé. `codestral`, le LLM mesuré et choisi par défaut (30 runs validés sur 30,
F1 liens 0,94 sur `aida_liens`, `docs/benchmark_2026-10-06/`), n'est donc plus utilisable sans payer. Le défaut
reste `codestral` dans le code tant qu'aucun autre LLM n'est mesuré ; sans clé Mistral, l'interface choisit le
premier LLM dont la clé est définie (Gemini, puis Groq).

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
   Avec 20 requêtes par jour, une série de 5 runs AIDA demande 2 jours ou 2 clés.
4. Assembler les CSV de tous les membres dans un dossier, puis :
   ```
   python -m benchmark.graphe --fusionner <dossier>
   ```
5. Comparer aux chiffres codestral (`docs/benchmark_2026-10-06/README.md`) : runs validés, F1 liens sur
   `aida_liens`, F1 fonctions sur `aida_s2`, corrections, anomalies restantes (`codes_anomalies`). Copier les
   tableaux dans `docs/benchmark_<date>/` avec la méthode, comme le 06/10.

## Décision à prendre ensuite

- Si un LLM gratuit approche codestral, changer `PAR_DEFAUT` (`benchmark/fournisseurs.py`), l'ordre de
  `interface/cle_api.ACCES`, les chiffres des documents remis et prévenir le tuteur (il avait demandé Mistral en
  priorité).
- Sinon, garder codestral et demander une clé Mistral payante (quelques euros pour la fin du projet, sur le budget
  de 200 € TTC si l'école l'accepte, ou un accès Mistral de Thales), en le disant dans la note de livraison.
