#!/bin/sh
# Atelier MBSE V2 - démarrage Docker (macOS, Linux). Dépôt : construit depuis les sources (compose.yaml) ;
# paquet extrait : image préchargée (docker load) puis compose.dist.yaml sans construction. Aucun .env lu.
set -eu
ICI=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export COMPOSE_DISABLE_ENV_FILE=1
IMAGE=atelier-mbse-v2:docker-preview
ARCHIVE=atelier-mbse-v2-image.tar.gz
export ATELIER_MBSE_PORT="${ATELIER_MBSE_PORT:-18742}"
ADRESSE="http://127.0.0.1:${ATELIER_MBSE_PORT}/"
echec() { printf '[ERREUR] %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 || echec "Docker est introuvable : installez puis démarrez Docker Desktop."
docker info >/dev/null 2>&1 || echec "Docker ne répond pas : démarrez Docker Desktop puis relancez."
[ "$(docker info --format '{{.OSType}}' 2>/dev/null)" = linux ] || echec "Docker doit exécuter des conteneurs Linux."
docker compose version >/dev/null 2>&1 || echec "« docker compose » est indisponible : mettez Docker à jour."

if [ -f "$ICI/../../Dockerfile" ] && [ -f "$ICI/../../compose.yaml" ]; then
  DOSSIER="$ICI/../.."; FICHIER=compose.yaml; OPTIONS=--build
  echo "Dépôt détecté : construction de l'image depuis les sources."
else
  DOSSIER="$ICI"; FICHIER=compose.dist.yaml; OPTIONS=--no-build
  [ -f "$ICI/compose.dist.yaml" ] || echec "compose.dist.yaml absent : extrayez tout le paquet."
  [ -f "$ICI/$ARCHIVE" ] || echec "Archive $ARCHIVE introuvable : extrayez tout le paquet."
  EXPECTED=$(awk -v file="$ARCHIVE" '$2 == file { print $1 }' "$ICI/SHA256SUMS.txt")
  [ ${#EXPECTED} -eq 64 ] || echec "Empreinte SHA256 absente ou ambiguë."
  if command -v sha256sum >/dev/null 2>&1; then ACTUAL=$(sha256sum "$ICI/$ARCHIVE" | cut -d ' ' -f 1)
  else ACTUAL=$(shasum -a 256 "$ICI/$ARCHIVE" | cut -d ' ' -f 1); fi
  [ "$ACTUAL" = "$EXPECTED" ] || echec "Archive corrompue : téléchargez de nouveau le paquet."
  echo "Chargement de l'image de ce paquet (remplace aussi une ancienne image V2)..."
  docker load -i "$ICI/$ARCHIVE" || echec "docker load a échoué."

fi

cd "$DOSSIER"
echo "Démarrage d'Atelier MBSE V2 sur $ADRESSE ..."
docker compose -f "$FICHIER" up -d $OPTIONS \
  || echec "docker compose up a échoué (port $ATELIER_MBSE_PORT occupé ? ATELIER_MBSE_PORT=18743 $0)."
CONTENEUR=$(docker compose -f "$FICHIER" ps -q atelier)
[ -n "$CONTENEUR" ] || echec "Le conteneur ne tourne pas : docker compose logs atelier"

echo "Attente du moteur (au plus 3 minutes)..."
i=0
while :; do
  SANTE=$(docker inspect -f '{{.State.Health.Status}}' "$CONTENEUR" 2>/dev/null || true)
  [ "$SANTE" = healthy ] && break
  [ "$SANTE" = unhealthy ] && echec "Le moteur ne répond pas : docker logs $CONTENEUR"
  i=$((i + 1)); [ "$i" -ge 90 ] && echec "Moteur pas prêt après 3 minutes : docker logs $CONTENEUR"
  sleep 2
done
echo "Atelier MBSE V2 est prêt : $ADRESSE (données dans le volume atelier-mbse-v2-data)"
if [ "${ATELIER_MBSE_NAVIGATEUR:-1}" = 1 ]; then
  if command -v open >/dev/null 2>&1; then open "$ADRESSE"; elif command -v xdg-open >/dev/null 2>&1; then xdg-open "$ADRESSE" >/dev/null 2>&1 || true; fi
fi
