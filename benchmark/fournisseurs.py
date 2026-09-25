"""Fournisseurs de LLM gratuits. Les API distantes passent par l'interface compatible OpenAI
(/chat/completions). Ollama (local) passe par son API native dans la chaîne, pour pouvoir fixer la
taille de contexte ("contexte", en tokens) : par défaut Ollama coupe les prompts longs sans prévenir.
Les noms de modèles évoluent : `python -m sf8.diagnostic --modeles <fournisseur>` liste ceux qui sont
disponibles ; GROQ_MODELE et GEMINI_MODELE (dans .env) remplacent le modèle par défaut sans toucher au code."""
import os

# "debit" : requêtes par seconde autorisées par l'offre gratuite (Mistral Experiment : 1 par seconde,
# Gemini : 5 par minute, on en garde 4 par sécurité)
# "sortie_max" : tokens de réponse autorisés. Groq coupe sinon à 3 072 tokens, raisonnement compris : la SA d'IFE (S3)
# était tronquée (benchmark du 24/09)

# Fournisseur utilisé quand aucun n'est précisé : Mistral, consigne du tuteur Thales. codestral retenu le 25/09 sur
# benchmark (3 passages par cas) : 12/12 validations sur AIDA et IFE, F1 liens 0,92 sur aida_liens (ministral-14b :
# 0,48, et 2 échecs sur 3 en S2), 4,5 fois moins de tokens. ministral-14b reste le secours sur l'offre gratuite.
PAR_DEFAUT = "codestral"

FOURNISSEURS = {
    "mistral-small": {"url": "https://api.mistral.ai/v1", "cle": "MISTRAL_API_KEY", "modele": "mistral-small-latest",
                      "debit": 1},
    "mistral-large": {"url": "https://api.mistral.ai/v1", "cle": "MISTRAL_API_KEY", "modele": "mistral-large-latest",
                      "debit": 1},
    # Offre gratuite Mistral (compte testé le 24/09) : mistral-small refusé (429), mistral-large hors offre (403),
    # les ministral répondent
    "codestral": {"url": "https://api.mistral.ai/v1", "cle": "MISTRAL_API_KEY", "modele": "codestral-latest",
                  "debit": 0.5},
    "ministral-14b": {"url": "https://api.mistral.ai/v1", "cle": "MISTRAL_API_KEY", "modele": "ministral-14b-latest",
                      "debit": 0.5},
    "ministral-8b": {"url": "https://api.mistral.ai/v1", "cle": "MISTRAL_API_KEY", "modele": "ministral-8b-latest",
                     "debit": 1},
    "groq-gptoss": {"url": "https://api.groq.com/openai/v1", "cle": "GROQ_API_KEY",
                    "modele": os.getenv("GROQ_MODELE", "openai/gpt-oss-120b"), "sortie_max": 12000},
    "gemini-flash": {"url": "https://generativelanguage.googleapis.com/v1beta/openai", "cle": "GEMINI_API_KEY",
                     "modele": os.getenv("GEMINI_MODELE", "gemini-3.8-flash"), "debit": 4 / 60},
    "ollama-qwen": {"url": os.getenv("OLLAMA_URL", "http://localhost:11434/v1"), "cle": None, "modele": "qwen2.5:7b",
                    "type": "ollama", "contexte": int(os.getenv("OLLAMA_NUM_CTX", "16384"))},
}


# Plateformes : n'importe quel modèle qu'elles proposent se teste avec "plateforme:modele", sans modifier ce
# fichier, ex. groq:qwen/qwen3.8-27b ou mistral:magistral-small-latest (liste : sf8.diagnostic --modeles groq)
PLATEFORMES = {
    "mistral": {"url": "https://api.mistral.ai/v1", "cle": "MISTRAL_API_KEY", "debit": 0.5},
    "groq": {"url": "https://api.groq.com/openai/v1", "cle": "GROQ_API_KEY", "sortie_max": 12000},
    "gemini": {"url": "https://generativelanguage.googleapis.com/v1beta/openai", "cle": "GEMINI_API_KEY",
               "debit": 4 / 60},
    # Autres offres gratuites, à activer en créant la clé (build.nvidia.com, openrouter.ai, cloud.cerebras.ai).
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
        return FOURNISSEURS[nom]
    plateforme, _, modele = nom.partition(":")
    if plateforme in PLATEFORMES and modele:
        return PLATEFORMES[plateforme] | {"modele": modele}
    raise ValueError(f"fournisseur inconnu {nom!r}, choix : faux, {', '.join(FOURNISSEURS)} "
                     f"ou plateforme:modele avec plateforme parmi {', '.join(PLATEFORMES)}")


def disponibles() -> list[str]:
    return [n for n, f in FOURNISSEURS.items() if f["cle"] is None or os.getenv(f["cle"])]
