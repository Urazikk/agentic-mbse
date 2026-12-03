# Agentic MBSE : web app pour un serveur de l'entreprise (V2 « Atelier MBSE » en mode serveur).
# Les ingénieurs l'ouvrent dans leur navigateur : rien à installer sur les postes.
# Construction : docker build -t agentic-mbse .      Lancement : docker compose up -d (voir docker/README.md)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PFE_MBSE_ROOT=/donnees \
    MBSE_MODE_SERVEUR=1

WORKDIR /app

# Dépendances d'abord (couche réutilisée tant que les versions figées ne changent pas).
# Proxy d'entreprise qui inspecte le HTTPS : fournir son autorité au moment de la construction seulement,
#   docker build --secret id=ca,src=autorite.pem -t agentic-mbse .
# (secret BuildKit : jamais copié dans l'image).
COPY requirements.txt constraints.txt ./
RUN --mount=type=secret,id=ca,required=false \
    if [ -s /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; \
    pip install -r requirements.txt -c constraints.txt

# Code du moteur et de l'interface web ; ni docs, ni tests, ni clés (.dockerignore).
COPY benchmark/ benchmark/
COPY cas/ cas/
COPY interface/ interface/
COPY orchestration/ orchestration/
COPY sf3/ sf3/
COPY sf5/ sf5/
COPY sf8/ sf8/
COPY studio/ studio/
COPY pyproject.toml ./

# Utilisateur sans droits ; données (analyses, exports, historique) dans un volume.
RUN useradd --create-home --uid 10001 mbse \
    && mkdir -p /donnees && chown mbse:mbse /donnees
USER mbse
VOLUME ["/donnees"]

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health', timeout=4)"]

CMD ["python", "-m", "studio.server", "--hote", "0.0.0.0", "--port", "8080"]
