#!/usr/bin/env bash
# SF8 : lancement par double-clic sous macOS (Finder), sans commande à taper.
# Premier lancement (ou dépendances changées) : installation par installer.sh (idempotent), puis l'interface
# s'ouvre dans le navigateur. Garder la fenêtre Terminal ouverte : la fermer arrête l'application.
cd "$(dirname "$0")" || exit 1
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"   # Python de python.org ou de Homebrew
LIEN_PYTHON="https://www.python.org/downloads/macos/"

fermer() {   # la fenêtre reste ouverte le temps de lire le message
    echo
    read -r -p "Appuyer sur Entrée pour fermer cette fenêtre." _
    exit 1
}

python_present() {
    for p in python3.12 python3.13 python3.11 python3; do
        if command -v "$p" >/dev/null 2>&1 && \
           "$p" -c 'import sys; sys.exit(0 if sys.version_info[:2] in ((3, 11), (3, 12), (3, 13)) else 1)' \
               >/dev/null 2>&1; then
            return 0
        fi
    done
    return 1
}

installation_a_jour() {   # .venv présent, requirements.txt et constraints.txt inchangés depuis l'installation
    [ -x .venv/bin/python ] && cmp -s requirements.txt .venv/installe/requirements.txt \
        && cmp -s constraints.txt .venv/installe/constraints.txt
}

if ! installation_a_jour; then
    echo "============================================================"
    echo " Agentic MBSE : premier lancement, installation en cours."
    echo " Comptez 3 à 10 minutes selon la connexion. Ne pas fermer."
    echo "============================================================"
    if ! python_present; then
        echo
        echo "ERREUR : Python 3.11, 3.12 ou 3.13 est introuvable sur ce Mac."
        echo " 1. Installer Python 3.12 depuis ${LIEN_PYTHON} (installateur officiel « macOS 64-bit universal2 »)."
        echo " 2. Double-cliquer de nouveau sur « Lancer Agentic MBSE.command »."
        echo "La page de téléchargement va s'ouvrir."
        open "$LIEN_PYTHON" 2>/dev/null
        fermer
    fi
    if ! AGENTIC_LANCEUR=1 bash installer.sh; then
        echo
        echo "ERREUR : l'installation n'a pas abouti (message ci-dessus)."
        echo " - Pas de connexion Internet ou proxy d'entreprise : l'installation télécharge les dépendances ;"
        echo "   vérifier la connexion puis relancer."
        echo " - Sinon : voir docs/guide_demarrage.md (section « En cas de problème »)."
        fermer
    fi
    mkdir -p .venv/installe && cp requirements.txt constraints.txt .venv/installe/
fi

echo
echo "============================================================"
echo " Agentic MBSE démarre : le navigateur va s'ouvrir."
echo " S'il ne s'ouvre pas : http://localhost:8501"
echo " Garder cette fenêtre ouverte ; la fermer arrête l'application."
echo "============================================================"
echo
.venv/bin/python -m streamlit run interface/app.py --server.address localhost --server.headless false --server.showEmailPrompt false || {
    echo
    echo "ERREUR : l'interface s'est arrêtée (message ci-dessus)."
    echo "Si l'erreur parle d'un module absent, supprimer le dossier .venv puis relancer (installation refaite)."
    fermer
}
