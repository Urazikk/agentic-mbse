"""Profils de connexion du Studio, indépendants des réglages de la V1."""
from __future__ import annotations

import hashlib
import ipaddress
import json
import re
from urllib.parse import urlsplit, urlunsplit

import httpx

from benchmark.fournisseurs import FOURNISSEURS


CATALOGUE = {
    # Adresse, modèle et débit repris du moteur de l'équipe (une seule définition de gemini-lite).
    "gemini-lite": {
        **FOURNISSEURS["gemini-lite"],
        "label": "Google Gemini · Flash-Lite", "console_url": "https://aistudio.google.com/apikey",
        "description": "Modèle retenu par l’équipe après ses essais du 29 novembre. Quotas selon votre compte.",
    },
    **{name: dict(value) for name, value in FOURNISSEURS.items() if name != "gemini-lite"},
    "openai": {
        "label": "OpenAI", "modele": "gpt-4.1-mini", "url": "https://api.openai.com/v1",
        "cle": "OPENAI_API_KEY", "console_url": "https://platform.openai.com/api-keys",
        "description": "Une clé API et un modèle accessibles sur votre compte OpenAI.",
    },
    "openrouter": {
        "label": "OpenRouter", "modele": "openrouter/free", "url": "https://openrouter.ai/api/v1",
        "cle": "OPENROUTER_API_KEY", "console_url": "https://openrouter.ai/settings/keys",
        "description": "Choisissez un modèle compatible avec les réponses JSON. Disponibilité selon le fournisseur.",
    },
    "custom": {
        "label": "Autre API compatible OpenAI", "modele": "", "url": "", "cle": "STUDIO_CUSTOM_API_KEY",
        "custom_url": True, "console_url": "",
        "description": "Pour une API prenant en charge Chat Completions et les réponses JSON.",
    },
}

CONSOLES = {"MISTRAL_API_KEY": "https://console.mistral.ai/api-keys",
            "GROQ_API_KEY": "https://console.groq.com/keys",
            "GEMINI_API_KEY": "https://aistudio.google.com/apikey"}
SECRET_KEYS = {p["cle"] for p in CATALOGUE.values() if p.get("cle")}
MODEL = re.compile(r"^[A-Za-z0-9._:/+@-]{1,200}$")
CONFIG_FIELDS = {"url", "modele", "cle", "type", "contexte", "debit", "sortie_max", "studio_no_redirect"}


def local_url(url: str) -> bool:
    host = urlsplit(url).hostname
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host or "").is_loopback
    except ValueError:
        return False


def validate_url(value: str) -> str:
    """Pas de clé dans l'URL, de redirection, ni de HTTP en clair hors du poste."""
    if not isinstance(value, str) or not value or len(value) > 500 or any(c.isspace() for c in value):
        raise ValueError("Indiquez une adresse d’API complète, sans espace.")
    try:
        parsed = urlsplit(value)
        _ = parsed.port  # valide aussi le port
    except ValueError:
        raise ValueError("L’adresse de l’API ou son port n’est pas valide.") from None
    if (parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username is not None
            or parsed.password is not None or parsed.query or parsed.fragment or "\\" in value
            or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise ValueError("Utilisez une adresse HTTPS sans identifiant, clé, paramètres ni fragment.")
    if parsed.scheme != "https" and not local_url(value):
        raise ValueError("HTTPS est requis pour une API distante. HTTP est réservé à ce poste.")
    return urlunsplit((parsed.scheme, parsed.netloc.lower(), parsed.path.rstrip("/"), "", ""))


def settings(provider: str, values: dict) -> dict:
    profile = CATALOGUE[provider]
    config = {key: value for key, value in profile.items() if key in CONFIG_FIELDS}
    config["modele"] = values.get("STUDIO_MODEL_" + provider, profile["modele"])
    config["url"] = values.get("STUDIO_URL_" + provider, profile["url"])
    config["studio_no_redirect"] = True
    return config


def register(config: dict) -> str:
    """Un nom immuable par couple adresse/modèle ; aucune clé enregistrée dans les analyses."""
    clean = {key: value for key, value in config.items() if key in CONFIG_FIELDS}
    digest = hashlib.sha256(json.dumps(clean, sort_keys=True).encode()).hexdigest()[:24]
    name = "studio-" + digest
    FOURNISSEURS[name] = clean
    return name


def ollama_availability(config: dict) -> dict:
    """Sonde locale sans génération : le serveur et le modèle doivent tous deux être présents."""
    try:
        base = validate_url(config["url"])
        if not local_url(base):
            return {"available": False, "availability_message": "Le serveur Ollama doit se trouver sur ce poste."}
        with httpx.Client(timeout=0.5, follow_redirects=False, trust_env=False) as client:
            response = client.get(re.sub(r"/v1$", "", base) + "/api/tags")
        if response.status_code != 200:
            return {"available": False, "availability_message": "Ollama ne répond pas sur ce poste."}
        data = response.json()
        names = {str(model.get("name", model.get("model", ""))) for model in data["models"]}
        wanted = config["modele"]
        present = wanted in names or (":" not in wanted and wanted + ":latest" in names)
        message = ("Ollama et le modèle sont disponibles sur ce poste." if present
                   else "Ollama est présent, mais ce modèle n’est pas téléchargé.")
        return {"available": present, "availability_message": message}
    except (httpx.RequestError, ValueError, KeyError, TypeError, AttributeError):
        return {"available": False, "availability_message": "Ollama n’est pas lancé ou installé sur ce poste."}


def connection(config: dict, api_key: str) -> dict:
    """Un seul petit appel, sans données métier, sans retry ni redirection."""
    model, base = config["modele"], validate_url(config["url"])
    prompt = [{"role": "user", "content": 'Réponds uniquement avec cet objet JSON : {"ok": true}.'}]
    if config.get("type") == "ollama":
        target = re.sub(r"/v1$", "", base) + "/api/chat"
        payload = {"model": model, "messages": prompt, "stream": False, "format": "json",
                   "options": {"num_predict": 64}}
        headers = {}
    else:
        target = base + "/chat/completions"
        payload = {"model": model, "messages": prompt, "max_tokens": 64,
                   "response_format": {"type": "json_object"}}
        headers = {"Authorization": "Bearer " + api_key} if api_key else {}
    try:
        with httpx.Client(timeout=20, follow_redirects=False) as client:
            response = client.post(target, json=payload, headers=headers)
        status = response.status_code
        messages = {
            400: "Le modèle refuse le format de test. Vérifiez sa compatibilité Chat Completions et JSON.",
            401: "Clé refusée. Vérifiez la clé du fournisseur sélectionné.",
            402: "Le fournisseur demande d’activer la facturation ou de créditer le compte.",
            403: "Votre compte n’a pas accès à ce modèle.",
            404: "Adresse d’API ou nom de modèle introuvable.",
            429: "Quota ou limite de débit atteint. Réessayez plus tard ou choisissez un autre modèle.",
        }
        if 300 <= status < 400:
            return {"ok": False, "message": "L’API demande une redirection. Indiquez directement son adresse finale."}
        if not 200 <= status < 300:
            return {"ok": False, "message": messages.get(status, f"Le fournisseur est indisponible (HTTP {status}).")}
        data = response.json()
        if config.get("type") == "ollama":
            content = data["message"]["content"]
        else:
            content = data["choices"][0]["message"]["content"]
        if not isinstance(json.loads(content), dict):
            raise ValueError("Objet JSON attendu")
        return {"ok": True, "message": "Connexion réussie : le modèle répond au format JSON."}
    except httpx.TimeoutException:
        return {"ok": False, "message": "Aucune réponse en 20 secondes. Réessayez ou choisissez un autre modèle."}
    except httpx.RequestError:
        return {"ok": False, "message": "Connexion impossible. Vérifiez le réseau et l’adresse de l’API."}
    except (ValueError, KeyError, IndexError, TypeError):
        return {"ok": False, "message": "Le serveur répond, mais sa réponse n’est pas un objet JSON compatible."}
