#!/bin/sh
# Atelier MBSE V2 - arrêt de la web app serveur : « docker compose down » SANS -v, les données sont conservées.
set -eu
ICI=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export COMPOSE_DISABLE_ENV_FILE=1
command -v docker >/dev/null 2>&1 || { echo "[ERREUR] Docker est introuvable." >&2; exit 1; }
cd "$ICI"
docker compose -f compose.serveur.dist.yaml down
echo "Web app arrêtée. Données conservées dans le volume atelier-mbse-serveur-data."
