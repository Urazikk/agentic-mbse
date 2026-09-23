"""Tous les fournisseurs passent par l'API compatible OpenAI (/chat/completions).
Les noms de modèles évoluent : vérifier sur la doc de chaque fournisseur avant de lancer."""
import os

# Fournisseur utilisé quand aucun n'est précisé : Mistral, consigne du tuteur Thales
PAR_DEFAUT = "mistral-small"

FOURNISSEURS = {
    "mistral-small": {"url": "https://api.mistral.ai/v1", "cle": "MISTRAL_API_KEY", "modele": "mistral-small-latest"},
    "mistral-large": {"url": "https://api.mistral.ai/v1", "cle": "MISTRAL_API_KEY", "modele": "mistral-large-latest"},
    "groq-llama70b": {"url": "https://api.groq.com/openai/v1", "cle": "GROQ_API_KEY", "modele": "llama-3.3-70b-versatile"},
    "gemini-flash": {"url": "https://generativelanguage.googleapis.com/v1beta/openai", "cle": "GEMINI_API_KEY", "modele": "gemini-2.5-flash"},
    "ollama-qwen": {"url": os.getenv("OLLAMA_URL", "http://localhost:11434/v1"), "cle": None, "modele": "qwen2.5:7b"},
}


def disponibles() -> list[str]:
    return [n for n, f in FOURNISSEURS.items() if f["cle"] is None or os.getenv(f["cle"])]
