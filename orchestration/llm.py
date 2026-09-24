"""SF7 : choix du LLM. Tous les fournisseurs gratuits passent par l'API compatible OpenAI
(liste et modèles dans benchmark/fournisseurs.py), donc une seule dépendance : langchain-openai."""
from __future__ import annotations
import os
import pathlib
import re
from benchmark.fournisseurs import FOURNISSEURS, PAR_DEFAUT
from .faux_llm import REPONSES, depuis_fichier


def creer_llm(nom: str = PAR_DEFAUT, temperature: float = 0.2, timeout: int = 180,
              reponses_faux: str | pathlib.Path = REPONSES / "drone_s2.json", **options):
    """nom : "faux" ou une clé de FOURNISSEURS. Lève une erreur claire si la clé API manque.
    options : transmises à ChatOpenAI (ex. http_client pour les tests)."""
    if nom == "faux":
        return depuis_fichier(reponses_faux)
    if nom not in FOURNISSEURS:
        raise ValueError(f"fournisseur inconnu {nom!r}, choix : faux, {', '.join(FOURNISSEURS)}")
    f = FOURNISSEURS[nom]
    if f.get("type") == "ollama":
        return _ollama(f, temperature)
    cle = os.getenv(f["cle"]) if f["cle"] else "ollama"
    if not cle:
        raise RuntimeError(f"variable {f['cle']} absente : la définir dans .env (voir .env.exemple)")
    from langchain_openai import ChatOpenAI
    options.setdefault("http_socket_options", ())   # garder la détection du proxy (HTTPS_PROXY)
    if f.get("debit"):   # espacer les appels plutôt que de subir des erreurs 429
        from langchain_core.rate_limiters import InMemoryRateLimiter
        options.setdefault("rate_limiter", InMemoryRateLimiter(requests_per_second=f["debit"],
                                                               check_every_n_seconds=0.1))
    if f.get("sortie_max"):
        options.setdefault("max_tokens", f["sortie_max"])
    # 6 nouvelles tentatives espacées (Retry-After respecté) : les offres gratuites renvoient souvent 429
    llm = ChatOpenAI(model=f["modele"], base_url=f["url"], api_key=cle, temperature=temperature,
                     timeout=timeout, max_retries=6, **options)
    return llm.bind(response_format={"type": "json_object"})


def _ollama(f: dict, temperature: float):
    """Modèle local via l'API native d'Ollama : num_ctx fixé explicitement (l'interface compatible OpenAI
    ne le permet pas) et sortie JSON imposée. La limite est transmise aux agents pour l'alerte de troncature."""
    from langchain_ollama import ChatOllama
    base = re.sub(r"/v1/?$", "", f["url"])
    llm = ChatOllama(model=f["modele"], base_url=base, num_ctx=f["contexte"], format="json",
                     temperature=temperature)
    return llm.with_config(metadata={"contexte": f["contexte"]})


def erreur_api(e: Exception) -> str | None:
    """Message clair pour les erreurs du fournisseur les plus fréquentes, None pour les autres."""
    code = getattr(e, "status_code", None)
    if code == 429:
        return ("limite de débit ou quota du fournisseur atteint (429) malgré les nouvelles tentatives. "
                "Attendre quelques minutes ; chez Mistral, vérifier que l'offre gratuite Experiment est "
                "activée dans console.mistral.ai et qu'une clé neuve a eu le temps d'être prise en compte")
    if code == 503:
        return "modèle du fournisseur surchargé (503), problème temporaire : relancer plus tard"
    if code == 401:
        return "clé API refusée (401) : vérifier la valeur de la clé dans .env ou dans les secrets GitHub"
    return None


def extraire_json(texte: str) -> str:
    """Retire les balises ```json que certains modèles ajoutent malgré la consigne."""
    m = re.search(r"```(?:json)?\s*(.*?)```", texte, re.DOTALL)
    return (m.group(1) if m else texte).strip()
