#!/usr/bin/env bash
# SF8 : installation en une commande (Linux, macOS).
# Usage : bash installer.sh
# Relançable sans risque : réutilise .venv, ne remplace jamais un .env existant.
# Pour imposer un interpréteur : PYTHON=/chemin/vers/python3.12 bash installer.sh
set -euo pipefail

cd "$(dirname "$0")"

LIEN_PYTHON="https://www.python.org/downloads/"
ETAPE=""

etape() {
    ETAPE="$1"
    echo
    echo "==> $1"
}

echec() {
    echo >&2
    echo "ERREUR pendant l'étape : ${ETAPE}" >&2
    echo "Corriger le problème ci-dessus puis relancer : bash installer.sh" >&2
}
trap 'echec' ERR

arret() {
    trap - ERR
    echo >&2
    echo "ERREUR : $1" >&2
    exit 1
}

version_ok() {   # vrai si l'interpréteur $1 est Python 3.11, 3.12 ou 3.13
    "$1" -c 'import sys; sys.exit(0 if sys.version_info[:2] in ((3, 11), (3, 12), (3, 13)) else 1)' >/dev/null 2>&1
}

etape "Recherche de Python 3.11, 3.12 ou 3.13"
PY=""
for candidat in ${PYTHON:-} python3.12 python3.13 python3.11 python3 python; do
    if command -v "$candidat" >/dev/null 2>&1 && version_ok "$candidat"; then
        PY="$(command -v "$candidat")"
        break
    fi
done
if [ -z "$PY" ]; then
    arret "Python 3.11, 3.12 ou 3.13 introuvable (3.12 recommandé).
Installer Python 3.12 depuis ${LIEN_PYTHON}
(Linux : paquet python3.12 et python3.12-venv de la distribution ; macOS : installateur officiel ou brew install python@3.12),
puis relancer : bash installer.sh"
fi
echo "Python trouvé : $PY ($("$PY" --version 2>&1))"

etape "Environnement virtuel .venv"
VENV_PY=".venv/bin/python"
if [ -x "$VENV_PY" ] && version_ok "$VENV_PY"; then
    echo ".venv existe déjà ($("$VENV_PY" --version 2>&1)) : réutilisé"
else
    if [ -e .venv ]; then
        arret ".venv existe mais ne contient pas Python 3.11, 3.12 ou 3.13 utilisable.
Le supprimer (rm -rf .venv) puis relancer : bash installer.sh"
    fi
    "$PY" -m venv .venv || arret "création de .venv impossible.
Sous Debian ou Ubuntu, installer le module venv (ex. sudo apt install python3.12-venv) puis relancer."
    echo ".venv créé"
fi

etape "Installation des dépendances (requirements.txt, versions figées de constraints.txt)"
"$VENV_PY" -m pip install --upgrade pip
"$VENV_PY" -m pip install -r requirements.txt -c constraints.txt

etape "Fichier de configuration .env"
if [ -f .env ]; then
    echo ".env existe déjà : conservé tel quel"
else
    cp .env.exemple .env
    echo ".env créé depuis .env.exemple (aucune clé renseignée)"
fi

etape "Diagnostic de l'installation"
"$VENV_PY" -m sf8.diagnostic

etape "Démo S2 hors ligne (faux LLM, accord automatique)"
"$VENV_PY" -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json --llm faux --auto accord

trap - ERR
if [ -n "${AGENTIC_LANCEUR:-}" ]; then   # appelé par « Lancer Agentic MBSE.command » : l'interface s'ouvre ensuite
    echo
    echo "==> Installation terminée. La clé Mistral se colle dans l'interface (encart « Configurer l'accès au LLM »)."
    exit 0
fi
cat <<'FIN'

==> Installation terminée.

Prochaines étapes :
  1. Coller une clé API dans l'interface, ou la renseigner dans .env :
       GEMINI_API_KEY=... ou GROQ_API_KEY=...  (offres gratuites)
       MISTRAL_API_KEY=...  (payant à l'usage : l'offre gratuite Experiment n'existe plus)
     puis la tester : .venv/bin/python -m sf8.diagnostic --appel gemini-flash  (ou groq-gptoss, codestral)
  2. Activer l'environnement dans chaque nouveau terminal :
       source .venv/bin/activate
  3. Lancer l'interface de validation :
       streamlit run interface/app.py
     ou la démo S2 avec le vrai LLM :
       python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json
FIN
