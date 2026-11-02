# Agentic MBSE : choix des composants et preuves associées

État au 15/10/2026. Les trois composants structurants sont le LLM, l'orchestration et l'écriture du modèle Capella.

## Composants structurants

| Composant | Choix retenu | Alternatives étudiées | Preuve / mesure | Compromis assumé |
|---|---|---|---|---|
| **LLM** | `codestral-latest` (Mistral, offre gratuite), `ministral-14b` en secours | ministral-14b, ministral-8b, mistral-small, mistral-large, Groq `gpt-oss-120b`, Gemini, Ollama local (Qwen) | Benchmark du 25/09 (3 runs par cas) : codestral 12/12 validations, F1 liens 0,92 contre 0,48 pour ministral-14b (2 échecs sur 3 en S2), 4,5 fois moins de tokens. Re-mesuré le 06/10 sur le code livré : 30/30 runs validés sur 6 cas, F1 liens **0,94** sur `aida_liens`. Écartés sur preuve : mistral-small refusé (429), mistral-large hors offre (403), ministral-8b ne corrige jamais une référence inconnue, Gemini limité à 5 requêtes/min avec des 503. | Modèle orienté code, choisi pour la stabilité de son JSON plutôt que sa qualité rédactionnelle. Groq `gpt-oss` donnait 0 correction en 2 appels (24/09) mais Mistral est demandé par le tuteur. Dépendance à un quota gratuit (voir risques). |
| **Orchestration** | LangGraph 1.2 (graphe explicite, `interrupt()`, checkpoint SQLite), LLM via LangChain | chaîne LangChain simple ; frameworks multi-agents autonomes (CrewAI, AutoGen) ; script Python maison | Le graphe est déterministe : l'export n'est atteignable que depuis la validation humaine avec un accord, revérifié dans le nœud d'export (tests). Pause et reprise sans rappeler les agents (tests `--differer` / `--reprendre`). Correction ciblée : une anomalie sur une exigence ne relance que l'agent Exigences. | Un framework où les agents décident du flux aurait pu contourner la validation humaine (critère 3) : rejeté. LangGraph ajoute une dépendance jeune (API qui évolue), figée dans `constraints.txt`. |
| **Écriture Capella** | `capellambse` 0.8.1 sur une **copie** du modèle ; le LLM ne produit qu'un JSON validé (pydantic) | LLM qui écrit le XML Capella ; Python4Capella (scripts dans Capella) ; export ReqIF des seules exigences | Drone S2 avec codestral : **5/5 copies validées par Capella, 0 erreur** (15/10). IFE S3 : 0 erreur nouvelle sur le modèle officiel (07/10). `sf5.verification` contrôle chaque copie sans Capella (XML, références, aucun élément LA/PA). | Bibliothèque peu documentée : 4 contournements écrits dans le code (type explicite à `create()`, sinon des `LogicalFunction` LA apparaissaient dans la SA ; implications de capacité explicites ; viewpoint Exigences déclaré ; vue Thales « Diagram Styler » retirée). Aucun diagramme écrit (`.aird`). |

## Composants secondaires

| Composant | Choix | Justification |
|---|---|---|
| Validation Capella | `capellac` (ligne de commande de Capella 7.0.1), import automatique dans le workspace | Capella n'a pas d'API REST. Seul moyen d'appliquer les vraies règles de Capella sans clic : c'est lui qui a révélé DCOM_20 (14/10), invisible pour nos contrôles. Testé sous Windows seulement. |
| Contrôles | Python + pydantic v2 (`EtatSRD`, contrôles SF3 à deux niveaux, réparation de forme) | Contrat unique entre agents ; un défaut de forme du LLM est réparé sans appel (journalisé), le reste repart vers l'agent. |
| Interface | Streamlit 1.64 | Raison de confort, assumée : équipe Python, pas de développeur web. Risque mesuré : rechargements complets, corrigés en partie (fragments, résumés). Remplaçable : la logique est dans `interface/session.py`, testée sans navigateur. |
| Documents d'entrée | pypdf (mode « layout »), python-docx | Extraction locale, rien n'est envoyé ailleurs que le LLM. Le mode par défaut de pypdf rendait un mot par ligne sur un PDF Google Docs (corrigé le 30/09). |
| Dictée | Voxtral (Mistral), même clé | Pas de nouveau fournisseur ; la transcription revient dans la zone de saisie pour relecture, jamais envoyée directement. |
| Installation | scripts `installer.ps1` / `installer.sh`, versions figées (`constraints.txt`) | Critère 4 ; vérifié sous Python 3.11, 3.12, 3.13 depuis un clone neuf. |
