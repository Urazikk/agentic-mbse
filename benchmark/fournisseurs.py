"""Fournisseurs de LLM. Les API distantes passent par l'interface compatible OpenAI
(/chat/completions). Ollama (local) passe par son API native dans la chaîne, pour pouvoir fixer la
taille de contexte ("contexte", en tokens) : par défaut Ollama coupe les prompts longs sans prévenir.
Les noms de modèles évoluent : `python -m sf8.diagnostic --modeles <fournisseur>` liste ceux qui sont
disponibles ; GROQ_MODELE et GEMINI_MODELE (dans .env) remplacent le modèle par défaut sans toucher au code."""
import contextlib
import os

# "debit" : requêtes par seconde autorisées (Mistral : 1 par seconde sur l'ancienne offre gratuite « Experiment »,
# gardé ; Gemini gratuit : 5 par minute, on en garde 4 par sécurité)
# "sortie_max" : tokens de réponse autorisés. Groq coupe sinon à 3 072 tokens, raisonnement compris : la SA d'IFE (S3)
# était tronquée (benchmark du 24/09)

# Fournisseur utilisé quand aucun n'est précisé. Jusqu'au 29/11 : Mistral, consigne du tuteur Thales ; codestral
# retenu le 25/09 sur benchmark (3 passages par cas) : 12/12 validations sur AIDA et IFE, F1 liens 0,92 sur
# aida_liens (ministral-14b : 0,48, et 2 échecs sur 3 en S2), 4,5 fois moins de tokens.
# 29/11 : l'offre gratuite « Experiment » de Mistral n'existe plus (API payante à l'usage, 402 sans facturation).
# gemini-lite (gratuit) mesuré au moins au niveau de codestral sur 17 runs et une analyse complète validée par
# Capella (docs/benchmark_sans_mistral.md) : défaut choisi par l'équipe le 29/11. codestral reste disponible avec
# une clé Mistral facturée.
PAR_DEFAUT = "gemini-lite"

FOURNISSEURS = {
    "mistral-small": {"url": "https://api.mistral.ai/v1", "cle": "MISTRAL_API_KEY", "modele": "mistral-small-latest",
                      "debit": 1},
    "mistral-large": {"url": "https://api.mistral.ai/v1", "cle": "MISTRAL_API_KEY", "modele": "mistral-large-latest",
                      "debit": 1},
    # Ancienne offre gratuite Mistral (compte testé le 24/09) : mistral-small refusé (429), mistral-large hors offre
    # (403), les ministral répondent
    "codestral": {"url": "https://api.mistral.ai/v1", "cle": "MISTRAL_API_KEY", "modele": "codestral-latest",
                  "debit": 0.5},
    "ministral-14b": {"url": "https://api.mistral.ai/v1", "cle": "MISTRAL_API_KEY", "modele": "ministral-14b-latest",
                      "debit": 0.5},
    "ministral-8b": {"url": "https://api.mistral.ai/v1", "cle": "MISTRAL_API_KEY", "modele": "ministral-8b-latest",
                     "debit": 1},
    "groq-gptoss": {"url": "https://api.groq.com/openai/v1", "cle": "GROQ_API_KEY",
                    "modele": "openai/gpt-oss-120b", "sortie_max": 12000},
    "gemini-flash": {"url": "https://generativelanguage.googleapis.com/v1beta/openai", "cle": "GEMINI_API_KEY",
                     "modele": "gemini-3.8-flash", "debit": 4 / 60},
    # Clé gratuite essayée le 29/11 (sf8.diagnostic --appel) : gemini-3.8-flash muet pendant 120 s, gemini-2.5-flash
    # refusé aux nouveaux comptes (404), gemma-4-31b-it surchargé (503), gemini-3.5-flash-lite et
    # gemini-flash-lite-latest répondent en 1 s. Nom fixe plutôt que « latest » : une mesure doit rester reproductible
    "gemini-lite": {"url": "https://generativelanguage.googleapis.com/v1beta/openai", "cle": "GEMINI_API_KEY",
                    "modele": "gemini-3.5-flash-lite", "debit": 4 / 60},
    "ollama-qwen": {"url": "http://localhost:11434/v1", "cle": None, "modele": "qwen2.5:7b",
                    "type": "ollama", "contexte": 16384},
}

# Réglages de .env qui remplacent les valeurs ci-dessus. Lus à chaque résolution : load_dotenv() est appelé par
# run.py, benchmark.graphe et sf8.diagnostic APRÈS l'import de ce module (lus à l'import, ils étaient ignorés).
REGLAGES_ENV = {"groq-gptoss": {"modele": "GROQ_MODELE"}, "gemini-flash": {"modele": "GEMINI_MODELE"},
                "ollama-qwen": {"url": "OLLAMA_URL", "contexte": "OLLAMA_NUM_CTX"}}


# Plateformes : n'importe quel modèle qu'elles proposent se teste avec "plateforme:modele", sans modifier ce
# fichier, ex. groq:qwen/qwen3.8-27b ou mistral:magistral-small-latest (liste : sf8.diagnostic --modeles groq)
PLATEFORMES = {
    "mistral": {"url": "https://api.mistral.ai/v1", "cle": "MISTRAL_API_KEY", "debit": 0.5},
    "groq": {"url": "https://api.groq.com/openai/v1", "cle": "GROQ_API_KEY", "sortie_max": 12000},
    "gemini": {"url": "https://generativelanguage.googleapis.com/v1beta/openai", "cle": "GEMINI_API_KEY",
               "debit": 4 / 60},
    # Autres offres (gratuites au 09/2026, à revérifier), à activer en créant la clé (build.nvidia.com,
    # openrouter.ai, cloud.cerebras.ai).
    # GitHub Models utilise le jeton GitHub : aucune clé à créer en CI (permission models: read)
    "nvidia": {"url": "https://integrate.api.nvidia.com/v1", "cle": "NVIDIA_API_KEY", "debit": 0.5},
    "openrouter": {"url": "https://openrouter.ai/api/v1", "cle": "OPENROUTER_API_KEY", "debit": 0.3},
    "cerebras": {"url": "https://api.cerebras.ai/v1", "cle": "CEREBRAS_API_KEY", "debit": 0.5},
    "github": {"url": "https://models.github.ai/inference", "cle": "GITHUB_TOKEN", "debit": 0.2,
               "liste": "https://models.github.ai/catalog/models"},
}


def resoudre(nom: str) -> dict:
    """Configuration d'un fournisseur : nom court de FOURNISSEURS ou "plateforme:modele"."""
    if nom in FOURNISSEURS:
        f = dict(FOURNISSEURS[nom])
        for champ, variable in REGLAGES_ENV.get(nom, {}).items():
            if os.getenv(variable):
                f[champ] = int(os.environ[variable]) if champ == "contexte" else os.environ[variable]
        return _debit_mistral(f)
    plateforme, _, modele = nom.partition(":")
    if plateforme in PLATEFORMES and modele:
        return _debit_mistral(PLATEFORMES[plateforme] | {"modele": modele})
    raise ValueError(f"fournisseur inconnu {nom!r}, choix : faux, {', '.join(FOURNISSEURS)} "
                     f"ou plateforme:modele avec plateforme parmi {', '.join(PLATEFORMES)}")


def disponibles() -> list[str]:
    return [n for n, f in FOURNISSEURS.items() if f["cle"] is None or os.getenv(f["cle"])]


def _debit_mistral(f: dict) -> dict:
    """MISTRAL_REQUETES_MINUTE (.env) : limite de requêtes par minute de la clé Mistral, lue dans l'en-tête
    x-ratelimit-limit-req-minute (sf8.diagnostic --appel codestral). Un compte créé en novembre n'en avait que 2,
    contre 30 à 60 sur l'ancien : au rythme par défaut, 429 dès le troisième appel d'une analyse."""
    valeur = os.getenv("MISTRAL_REQUETES_MINUTE", "").strip()
    if f.get("cle") == "MISTRAL_API_KEY" and valeur:
        with contextlib.suppress(ValueError):   # valeur illisible : rythme par défaut
            f = f | {"debit": float(valeur.replace(",", ".")) / 60}
    return f
