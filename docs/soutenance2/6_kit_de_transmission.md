# Agentic MBSE : kit de transmission (guide de prise en main)

État au 04/11/2026. Dépôt : `github.com/Urazikk/agentic-mbse`, branche `main`. Le détail est dans `README.md` ; ce
document dit par où commencer.

## Installer et lancer

Le plus simple : suivre `docs/fiche_prise_en_main.pdf` (2 pages) : télécharger, double-cliquer sur `Lancer Agentic MBSE` (`.bat` sous Windows, `.command` sur Mac), coller sa clé Mistral dans l'interface, lancer une analyse. Vidéo de présentation et capsules : `docs/videos/`. Le détail ci-dessous reste valable pour une installation en ligne de commande.


1. Prérequis : Python 3.11, 3.12 ou 3.13 ; Git. Pour l'import automatique dans Capella : Windows, Capella 7.0.x
   extrait dans un chemin court (`C:\Capella70`) et l'add-on Requirements 0.14 compilé dans `dropins` (README,
   « Import automatique dans Capella »).
2. Installation en une commande : `installer.ps1` (Windows) ou `bash installer.sh` (Linux, macOS). Le script crée
   `.venv`, installe les versions figées, crée `.env` depuis `.env.exemple`, lance le diagnostic et une démo hors ligne.
3. Clé API : `MISTRAL_API_KEY` dans `.env` (offre gratuite, console.mistral.ai). Sans clé, tout tourne avec le
   faux LLM (réponses enregistrées).
4. Vérifier : `python -m sf8.diagnostic --appel codestral` (lignes `[OK]`, un appel réel).
5. Lancer l'interface : `python -m streamlit run interface/app.py`. Ligne de commande :
   `python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json --modele cas/modeles/vide/empty.aird`.
6. Démo de soutenance pas à pas : `docs/demo_soutenance.md`.

## Dépendances

LangGraph 1.2, LangChain (langchain-openai, langchain-ollama), capellambse 0.8.1, pydantic 2, Streamlit 1.64, pypdf,
python-docx, lxml ; versions exactes dans `constraints.txt` (procédure de mise à jour en tête du fichier). Matériel :
aucun GPU, un poste de bureau suffit. Seul appel réseau : l'API du LLM (Mistral par défaut ; Groq, Gemini,
OpenRouter, GitHub Models, Ollama local configurables par `plateforme:modele`).

## Carte du code

| Dossier | Contenu |
|---|---|
| `sf3/etat.py` | **Le contrat** entre tous les agents (`EtatSRD`) : à lire en premier, à modifier avec les tests |
| `orchestration/` | graphe LangGraph (`graphe.py`), nœuds (`noeuds.py`), prompts, LLM (`llm.py`), CLI (`run.py`) |
| `sf3/` | réparation de forme, contrôles, fiche de relecture humaine |
| `sf5/` | export capellambse, vérification, import `capellac`, agent documentaire |
| `interface/` | Streamlit : affichage (`app.py`), logique testable (`session.py`), documents, voix |
| `cas/` | cas publics (IFE, AIDA, drone), références, extracteur Capella, comparateur F1 |
| `benchmark/` | mesure de la chaîne par LLM (`graphe.py`) ; résultats archivés dans `docs/benchmark_*` |
| `tests/` | 406 tests, sans réseau ni clé (`python -m pytest tests -q`) ; lint `ruff check .` |

## Limites connues

- Qualité de la SA générée de bout en bout encore moyenne (AIDA S2 : F1 fonctions 0,50) ; les liens sont bons quand
  la SA est donnée (F1 0,94). Résultats variables d'un run à l'autre : mesurer sur 5 runs avec un témoin.
- Par défaut, aucun diagramme natif dans la copie : l'essai [SAB]/[SDFB] (`CAPELLA_DIAGRAMMES=1`) n'a pas encore été ouvert dans Capella. Les schémas sont livrés en images dans la spécification.
- Suivi du quota : noms des en-têtes de limite de Mistral non vérifiés ; sinon, compteur local et `LIMITE_TOKENS_MOIS`.
- Import automatique dans Capella testé sous Windows seulement.
- Chaînes fonctionnelles : continuité non contrôlée (choix : le modèle IFE officiel a des chaînes discontinues).
- S3 : l'agent modifie parfois des éléments importés (signalé par SF3, non appliqué à l'export).
- Codé en dur : modèle vide de référence (`cas/modeles/vide/`), borne de 3 corrections par défaut, débit Mistral
  à 1 requête par seconde.
- Fragile : dépendance à une offre gratuite (quota) et à capellambse 0.8 (4 contournements documentés dans
  `sf5/export_capella.py`).

## Si le projet s'arrêtait aujourd'hui

Un repreneur doit savoir d'abord trois choses. **Un** : la règle qui tient tout le projet est que le LLM ne produit
qu'un JSON validé, jamais le modèle Capella, et que rien n'est écrit sans accord ; ne pas la casser. **Deux** : toute
retouche de prompt doit être mesurée (`python -m benchmark.graphe`, 5 runs et un témoin), sinon les chiffres ne
veulent plus rien dire ; les nôtres sont dans `docs/benchmark_2026-10-06/`. **Trois** : la validation par le vrai
Capella (`capellac`) est le juge final ; nos contrôles n'en connaissent qu'une partie des règles, et chaque nouvelle
règle découverte doit devenir un contrôle SF3 ou une règle d'export, avec son test.
