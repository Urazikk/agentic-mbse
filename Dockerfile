# Atelier MBSE V2 — image Docker Linux (amd64 visé : Docker Desktop Windows en mode conteneurs Linux).
# Contenu : moteur V2 (studio), interface web locale, démo hors ligne. Sans Capella (pas d'interface graphique) :
# l'export du modèle (capellambse), Word, PNG, Markdown et JSON fonctionnent ; vérification et ouverture dans Capella
# se font sur le poste. Aucune clé, aucun .env, aucun workspace ni donnée d'analyse dans l'image : tout vit dans le
# volume nommé monté sur /data.
FROM python:3.12.13-slim-bookworm
ARG VCS_REF=unknown
LABEL org.opencontainers.image.revision=$VCS_REF

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dépendances : mêmes fichiers que l'installation de l'équipe (versions figées par constraints.txt).
COPY requirements.txt constraints.txt ./
# Réseau d'entreprise qui inspecte le HTTPS (proxy) : autorité de certification facultative, passée en secret de
# construction, jamais copiée dans l'image :
# docker build --secret id=ca,src=autorite.pem .
RUN --mount=type=secret,id=ca,required=false \
    if [ -s /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi \
 && pip install --no-cache-dir -r requirements.txt -c constraints.txt

# Sources en liste positive : seulement ce que le moteur V2 et l'interface web chargent.
COPY benchmark/__init__.py benchmark/fournisseurs.py benchmark/
COPY cas/ cas/
COPY interface/session.py interface/document.py interface/
COPY orchestration/ orchestration/
COPY sf3/ sf3/
COPY sf5/ sf5/
COPY sf8/__init__.py sf8/rapport_usage.py sf8/
COPY studio/__init__.py studio/server.py studio/service.py studio/providers.py \
     studio/docker_entry.py studio/docker_health.py studio/
COPY studio/web/ studio/web/

# Bytecode précompilé (système de fichiers en lecture seule à l'exécution), utilisateur non root, volume préparé :
# un volume nommé neuf reprend le propriétaire et les droits de /data.
RUN python -m compileall -q /app \
 && groupadd --system --gid 10001 atelier \
 && useradd --system --uid 10001 --gid atelier --no-create-home --home-dir /tmp/atelier \
        --shell /usr/sbin/nologin atelier \
 && mkdir -p /data \
 && chown 10001:10001 /data \
 && chmod 0700 /data

ENV PFE_MBSE_ROOT=/data \
    HOME=/tmp/atelier \
    XDG_CACHE_HOME=/tmp/atelier/cache \
    MPLCONFIGDIR=/tmp/atelier/mpl \
    ATELIER_MBSE_PUBLIC_PORT=18742

USER 10001:10001
VOLUME ["/data"]
EXPOSE 18741

HEALTHCHECK --interval=15s --timeout=6s --start-period=60s --retries=4 \
    CMD ["python", "-m", "studio.docker_health"]

CMD ["python", "-m", "studio.docker_entry"]
