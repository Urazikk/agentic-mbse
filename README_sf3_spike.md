# SF3, spike capellambse, cas d'usage et benchmark LLM

    pip install -r requirements.txt
    python -m pytest tests -q          # 19 tests

## Spike capellambse (risque slide 8)
    python spikes/spike_capellambse.py "chemin/modele_drone.aird"
Écrit capacité, fonctions, échange et exigence liée sur une copie, puis relit.
Résultat sur le modèle de test 7.0 : écriture et relecture OK, lien exigence-fonction OK,
.aird inchangé (les nouveaux éléments ne sont dans aucun diagramme).
À faire à la main : lancer sur le modèle drone puis ouvrir la copie dans Capella.

## SF3 (contrôles)
- `sf3/etat.py` : schéma de l'état partagé, IDs CAP/FCT/EXC/CHN/REQ-nnn, chaînes fonctionnelles, allocation système/acteur
- `sf3/controles.py` : niveau 1 structure (bloquant), niveau 2 traçabilité (correction demandée)

## Benchmark LLM gratuits
    export MISTRAL_API_KEY=...  GROQ_API_KEY=...  GEMINI_API_KEY=...
    python -m benchmark.run --runs 3                      # tous les cas de cas/definitions
    python -m benchmark.run --cas cas/definitions/ife_s1.json --fournisseurs mistral-small
    python -m benchmark.run --fournisseurs mistral-small ollama-qwen
Seuls les fournisseurs dont la clé est définie sont lancés (Ollama toujours tenté).
Mesures : JSON valide, anomalies SF3, latence, tokens, couverture des exigences, et F1 capacités/fonctions + rappel échanges quand le cas a une référence.
Sorties brutes et CSV dans `benchmark/resultats/` (ignoré par git).
Noms de modèles à vérifier dans `benchmark/fournisseurs.py`.
Cas d'usage : voir `cas/README.md`.
