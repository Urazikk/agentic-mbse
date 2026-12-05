#!/bin/sh
# Atelier MBSE V2 - web app serveur (Linux) : vérifie l'empreinte de l'image du paquet, la charge, démarre le
# conteneur en mode serveur et attend son état sain. Réglages dans mbse.env (modèle mbse.env.exemple).
set -eu
ICI=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export COMPOSE_DISABLE_ENV_FILE=1
ARCHIVE=atelier-mbse-v2-image.tar.gz
FICHIER=compose.serveur.dist.yaml
export MBSE_PORT="${MBSE_PORT:-8080}"
echec() { printf '[ERREUR] %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 || echec "Docker est introuvable sur ce serveur."
docker info >/dev/null 2>&1 || echec "Docker ne répond pas (service arrêté ou droits insuffisants)."
[ "$(docker info --format '{{.OSType}}' 2>/dev/null)" = linux ] || echec "Docker doit exécuter des conteneurs Linux."
docker compose version >/dev/null 2>&1 || echec "« docker compose » est indisponible : mettez Docker à jour."
[ -f "$ICI/$FICHIER" ] || echec "$FICHIER absent : extrayez tout le paquet."
[ -f "$ICI/$ARCHIVE" ] || echec "Archive $ARCHIVE introuvable : extrayez tout le paquet."

if [ ! -f "$ICI/mbse.env" ]; then
  cp "$ICI/mbse.env.exemple" "$ICI/mbse.env"
  chmod 600 "$ICI/mbse.env"
  echo "mbse.env créé depuis le modèle : seuls les exemples enregistrés sont disponibles tant que MBSE_LLM_URL est vide."
fi
# Mêmes règles que le serveur (studio/server.py, ModeServeur), vérifiées avant docker load : un réglage refusé par le
# conteneur ne se voyait qu'après 3 minutes d'attente (« Moteur pas prêt »).
renseigne() { grep -q "^$1=..*" "$ICI/mbse.env"; }
if renseigne MBSE_UTILISATEUR; then
  renseigne MBSE_MOT_DE_PASSE \
    || echec "MBSE_MOT_DE_PASSE est vide : MBSE_UTILISATEUR et MBSE_MOT_DE_PASSE vont ensemble dans mbse.env, renseignez les deux puis relancez."
elif renseigne MBSE_MOT_DE_PASSE; then
  echec "MBSE_UTILISATEUR est vide : MBSE_UTILISATEUR et MBSE_MOT_DE_PASSE vont ensemble dans mbse.env, renseignez les deux puis relancez."
else
  grep -q '^MBSE_AUTH_AMONT=1[[:space:]]*$' "$ICI/mbse.env" \
    || echec "Aucun identifiant : renseignez MBSE_UTILISATEUR et MBSE_MOT_DE_PASSE dans mbse.env (ou MBSE_AUTH_AMONT=1 si un proxy ou le SSO de l'entreprise contrôle l'accès), puis relancez."
  echo "[ATTENTION] Aucun identifiant (MBSE_AUTH_AMONT=1) : l'accès repose sur le proxy ou le SSO de l'entreprise."
fi

EXPECTED=$(awk -v file="$ARCHIVE" '$2 == file { print $1 }' "$ICI/SHA256SUMS.txt")
[ ${#EXPECTED} -eq 64 ] || echec "Empreinte SHA256 absente ou ambiguë."
if command -v sha256sum >/dev/null 2>&1; then ACTUAL=$(sha256sum "$ICI/$ARCHIVE" | cut -d ' ' -f 1)
else ACTUAL=$(shasum -a 256 "$ICI/$ARCHIVE" | cut -d ' ' -f 1); fi
[ "$ACTUAL" = "$EXPECTED" ] || echec "Archive corrompue : téléchargez de nouveau le paquet."
echo "Chargement de l'image du paquet..."
docker load -i "$ICI/$ARCHIVE" || echec "docker load a échoué."

cd "$ICI"
echo "Démarrage de la web app sur le port $MBSE_PORT ..."
docker compose -f "$FICHIER" up -d --no-build \
  || echec "docker compose up a échoué (port $MBSE_PORT occupé ? MBSE_PORT=8081 $0)."
CONTENEUR=$(docker compose -f "$FICHIER" ps -q atelier)
[ -n "$CONTENEUR" ] || echec "Le conteneur ne tourne pas : docker compose -f $FICHIER logs atelier"

echo "Attente du moteur (au plus 3 minutes)..."
i=0
while :; do
  SANTE=$(docker inspect -f '{{.State.Health.Status}}' "$CONTENEUR" 2>/dev/null || true)
  [ "$SANTE" = healthy ] && break
  [ "$SANTE" = unhealthy ] && echec "Le moteur ne répond pas : docker logs $CONTENEUR"
  i=$((i + 1)); [ "$i" -ge 90 ] && echec "Moteur pas prêt après 3 minutes : docker logs $CONTENEUR"
  sleep 2
done
echo "Atelier MBSE est prêt : http://<nom du serveur>:$MBSE_PORT/ (données dans le volume atelier-mbse-serveur-data)"
