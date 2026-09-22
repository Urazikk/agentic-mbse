# Agentic MBSE

Chaîne d'agents LLM qui produit l'analyse système ARCADIA (couche SA), les exigences système et la
spécification système, sous le contrôle de l'ingénieur. PFE ECE Paris 2026, sujet proposé par Thales.

Le LLM propose un JSON, le code le contrôle, l'ingénieur valide, et seul l'état approuvé est exporté.
Le LLM ne touche jamais au modèle Capella.

## Installation

Prérequis : Python 3.11 ou 3.12 (3.12 recommandé) et git. Aucun droit administrateur nécessaire.

**Linux / macOS**
```
git clone https://github.com/Urazikk/agentic-mbse.git
cd agentic-mbse
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell)**
```
git clone https://github.com/Urazikk/agentic-mbse.git
cd agentic-mbse
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
Si PowerShell refuse d'activer l'environnement : `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

**Vérifier l'installation**
```
python -m sf8.diagnostic
python -m pytest tests -q
```
Le diagnostic affiche `[OK]`, `[!!]` (avertissement) ou `[KO]` (à corriger) pour Python, chaque
dépendance et les clés API. Les tests ne demandent ni réseau ni clé.

## Clé API (LLM gratuit)

```
cp .env.exemple .env        # Windows : copy .env.exemple .env
```
Renseigner au moins `MISTRAL_API_KEY` (clé gratuite sur console.mistral.ai). Groq, Gemini et Ollama
(local, sans clé) sont aussi disponibles, voir `benchmark/fournisseurs.py`. Le fichier `.env` n'est
jamais commité.

Tester la clé avec un petit appel : `python -m sf8.diagnostic --appel mistral-small`

Derrière un proxy d'entreprise, définir `HTTPS_PROXY` avant de lancer : il est pris en compte.

## Utilisation (scénario S2 : exigences fournies)

```
python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json
```
La chaîne propose capacités, fonctions, échanges, chaînes fonctionnelles, exigences et liens, les
contrôle, corrige si besoin, puis s'arrête pour demander `accord` ou `refus`. Un refus (avec
commentaire) relance les agents. Après accord, `sorties/<run>/` contient `etat_approuve.json` et
`specification.md`.

Options utiles :
- `--llm faux` : démo sans réseau ni clé
- `--llm groq-llama70b` : autre fournisseur
- `--auto accord` : sans saisie
- `--max-corrections 3` : borne de la boucle de correction

## Organisation

| Dossier | Rôle |
|---|---|
| `orchestration/` | graphe LangGraph (SF6), nœuds, prompts des agents (SF2), choix du LLM (SF7) |
| `sf3/` | état partagé `EtatSRD` et contrôles automatiques |
| `sf8/` | diagnostic d'installation |
| `cas/` | cas d'usage, extracteur Capella, comparateur face à une référence |
| `benchmark/` | comparaison des LLM gratuits |
| `spikes/` | essais techniques (écriture capellambse) |

Détails : `CLAUDE.md` (contexte projet), `README_sf3_spike.md`, `cas/README.md`.

## Problèmes fréquents

| Symptôme | Solution |
|---|---|
| `variable MISTRAL_API_KEY absente` | créer `.env` depuis `.env.exemple` |
| `ModuleNotFoundError` | activer `.venv` puis `pip install -r requirements.txt` |
| Délai dépassé, erreur de connexion | vérifier `HTTPS_PROXY`, ou tester `--llm faux` |
| `429 Too Many Requests` | quota gratuit atteint : attendre ou changer de fournisseur |
