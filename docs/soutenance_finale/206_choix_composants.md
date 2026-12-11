---
titre: Choix des composants et preuves associées
numero: 206
date: 11/12/2026
---

Séquence 2, état au 04/11/2026 ; évolution depuis : dernière section. Les trois composants structurants sont le LLM, l'orchestration et l'écriture du modèle Capella.

## Composants structurants

| Composant | Choix retenu | Alternatives étudiées | Preuve / mesure | Compromis assumé |
|---|---|---|---|---|
| **LLM** | `codestral-latest` (Mistral, offre gratuite), `ministral-14b` en secours | ministral-14b, ministral-8b, mistral-small, mistral-large, Groq `gpt-oss-120b`, Gemini, Ollama local (Qwen) | Benchmark du 25/09 (3 runs par cas) : codestral 12/12 validations, F1 liens 0,92 contre 0,48 pour ministral-14b (2 échecs sur 3 en S2), 4,5 fois moins de tokens. Re-mesuré le 06/10 sur le code livré : 30/30 runs validés sur 6 cas, F1 liens **0,94** sur `aida_liens`. Écartés sur preuve : mistral-small refusé (429), mistral-large hors offre (403), ministral-8b ne corrige jamais une référence inconnue, Gemini limité à 5 requêtes/min avec des 503. | Modèle orienté code, choisi pour la stabilité de son JSON plutôt que sa qualité rédactionnelle. Groq `gpt-oss` donnait 0 correction en 2 appels (24/09) mais Mistral est demandé par le tuteur. Dépendance à un quota gratuit (voir risques). |
| **Orchestration** | LangGraph 1.2 (graphe explicite, `interrupt()`, checkpoint SQLite), LLM via LangChain | chaîne LangChain simple ; frameworks multi-agents autonomes (CrewAI, AutoGen) ; script Python maison | Le graphe est déterministe : l'export n'est atteignable que depuis la validation humaine avec un accord, revérifié dans le nœud d'export (tests). Pause et reprise sans rappeler les agents (tests `--differer` / `--reprendre`). Correction ciblée : une anomalie sur une exigence ne relance que l'agent Exigences. | Un framework où les agents décident du flux aurait pu contourner la validation humaine (critère 3) : rejeté. LangGraph ajoute une dépendance jeune (API qui évolue), figée dans `constraints.txt`. |
| **Écriture Capella** | `capellambse` 0.8.1 sur une **copie** du modèle ; le LLM ne produit qu'un JSON validé (pydantic) | LLM qui écrit le XML Capella ; Python4Capella (scripts dans Capella) ; export ReqIF des seules exigences | Drone S2 avec codestral : **5/5 copies validées par Capella, 0 erreur** (15/10). IFE S3 : 0 erreur nouvelle sur le modèle officiel (07/10). `sf5.verification` contrôle chaque copie sans Capella (XML, références, aucun élément LA/PA). | Bibliothèque peu documentée : 4 contournements écrits dans le code (type explicite à `create()`, sinon des `LogicalFunction` LA apparaissaient dans la SA ; implications de capacité explicites ; viewpoint Exigences déclaré ; vue Thales « Diagram Styler » retirée). capellambse ne crée pas de diagramme : nous écrivons [SAB] et [SDFB] nous-mêmes (activés dans la V2 ; V1 : désactivés). |

## Composants secondaires

| Composant | Choix | Justification |
|---|---|---|
| Validation Capella | `capellac` (ligne de commande de Capella 7.0.1), import automatique dans le workspace | Capella n'a pas d'API REST. Seul moyen d'appliquer les vraies règles de Capella sans clic : c'est lui qui a révélé DCOM_20 (14/10), invisible pour nos contrôles. Testé sous Windows seulement. |
| Contrôles | Python + pydantic v2 (`EtatSRD`, contrôles SF3 à deux niveaux, réparation de forme) | Contrat unique entre agents ; un défaut de forme du LLM est réparé sans appel (journalisé), le reste repart vers l'agent. |
| Interface | Streamlit 1.64 | Raison de confort, assumée : équipe Python, pas de développeur web. Risque mesuré : rechargements complets, corrigés en partie (fragments, résumés). Remplaçable : la logique est dans `interface/session.py`, testée sans navigateur. |
| Documents d'entrée | pypdf (mode « layout »), python-docx | Extraction locale, rien n'est envoyé ailleurs que le LLM. Le mode par défaut de pypdf rendait un mot par ligne sur un PDF Google Docs (corrigé le 30/09). |
| Dictée | Voxtral (Mistral), même clé | Pas de nouveau fournisseur ; la transcription revient dans la zone de saisie pour relecture, jamais envoyée directement. |
| Schémas | disposition calculée par nous (`sf5/disposition.py`), rendu SVG et PNG (Pillow) | `capellambse-context-diagrams` écarté : il télécharge un binaire elk.js depuis GitHub à l'exécution, contraire à ENF-03 (aucun flux sortant hors LLM). Graphviz écarté : binaire à installer chez l'ingénieur. |
| Suivi du quota | en-têtes `ratelimit` lus par un crochet du client httpx, compteur local en secours | Aucune API de quota publique chez Mistral ; le crochet ne modifie pas les appels et ne lève jamais (tests). Noms exacts des en-têtes à vérifier avec une vraie clé. |
| Installation | scripts `installer.ps1` / `installer.sh`, lanceurs double-clic, versions figées (`constraints.txt`) | Critère 4 ; vérifié sous Python 3.11, 3.12, 3.13 depuis un clone neuf et en CI sur machines vierges (Ubuntu, macOS, Windows). |

## Évolution depuis la séquence 2 (jusqu'au 08/12)

| Composant | Nouveau choix | Alternatives considérées | Preuve qui a motivé le choix |
|---|---|---|---|
| **LLM par défaut** | `gemini-lite` (gemini-3.5-flash-lite, offre gratuite Google), codestral gardé avec une clé Mistral facturée | Mistral payant (moins de 0,05 $ par analyse AIDA) ; gemini-3.8-flash ; gemini-2.5-flash ; gemma-4-31b-it ; Groq gpt-oss-120b ; Ollama local | 29/11 : l'offre gratuite Mistral n'existe plus (402) et le budget école est nul. Essais du jour : gemini-3.8-flash muet en 120 s, gemini-2.5-flash refusé aux nouveaux comptes (404), gemma surchargé (503) ; Groq limité à 8 000 tokens par minute (relevé de tiers), moins qu'un seul appel AIDA. Mesuré avant de changer : 17 runs sur 17 validés, F1 liens 0,92 sur `aida_liens` (codestral 0,94), F1 fonctions 0,58 sur AIDA S2 (0,50), 2 à 6 fois moins de tokens (`docs/benchmark_sans_mistral.md`). Compromis : Google retire vite ses modèles et ne publie pas ses quotas dans les réponses |
| Application de bureau (V2, Hugo) | moteur figé par PyInstaller, fenêtre native (pywebview sous Windows, lanceur Swift sous Mac), interface web locale sans dépendance, Capella 7.0.1 + Requirements inclus | interface Streamlit seule (exige Python et un terminal au premier lancement) | Installation sans Python ni terminal : installeur Windows vérifié en intégration continue (installe et rejoue la démo), Mac ARM sur poste ; même moteur, aucune règle métier dupliquée |
| Web app Docker | une seule image (Python figé, système de fichiers en lecture seule, utilisateur non root), sur le poste ou sur un serveur, LLM interne imposé | installation sur chaque poste Thales | Demande du professeur pour Thales : rien à installer, aucun texte vers un LLM public. Essai du 03/12 : conteneur sain, 401 sans identifiants, 403 sur un hôte inconnu, S2 réel exporté en 52 s |
| Diagrammes Capella natifs | XML Sirius/GMF écrit par notre code ([SAB], [SDFB]), dans la copie seulement | capellambse-context-diagrams (télécharge un binaire depuis GitHub à l'exécution) ; aucun diagramme | Recette Windows du 21/11 : 6 points sur 8 ; 29/11 : 7 sur 8 ; reste D5 (libellés peu lisibles en thème sombre). Activés dans la V2, désactivés par défaut dans la V1 |
