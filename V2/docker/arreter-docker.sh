#!/bin/sh
# Atelier MBSE V2 - arrêt Docker : « docker compose down » SANS -v, le volume de données est conservé.
set -eu
ICI=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export COMPOSE_DISABLE_ENV_FILE=1
command -v docker >/dev/null 2>&1 || { echo "[ERREUR] Docker est introuvable." >&2; exit 1; }
docker info >/dev/null 2>&1 || { echo "[ERREUR] Docker ne répond pas." >&2; exit 1; }
if [ -f "$ICI/../../Dockerfile" ] && [ -f "$ICI/../../compose.yaml" ]; then
  cd "$ICI/../.."; FICHIER=compose.yaml
else
  cd "$ICI"; FICHIER=compose.dist.yaml
fi
docker compose -f "$FICHIER" down
echo "Atelier MBSE V2 est arrêté. Données conservées dans le volume atelier-mbse-v2-data."
