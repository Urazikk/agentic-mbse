"""SF7 : choix du LLM. Tous les fournisseurs distants passent par l'API compatible OpenAI
(liste et modèles dans benchmark/fournisseurs.py), donc une seule dépendance : langchain-openai."""
from __future__ import annotations
import contextlib
import os
import pathlib
import re
from benchmark.fournisseurs import PAR_DEFAUT, resoudre
from . import quota
from .faux_llm import REPONSES, depuis_fichier


def creer_llm(nom: str = PAR_DEFAUT, temperature: float = 0.2, timeout: int = 180,
              reponses_faux: str | pathlib.Path = REPONSES / "drone_s2.json", **options):
    """nom : "faux", une clé de FOURNISSEURS ou "plateforme:modele". Erreur claire si la clé API manque.
    options : transmises à ChatOpenAI (ex. http_client pour les tests)."""
    if nom == "faux":
        return depuis_fichier(reponses_faux)
    f = resoudre(nom)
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
    if f.get("studio_no_redirect"):
        import httpx
        options.setdefault("http_client", httpx.Client(follow_redirects=False))
        options.setdefault("http_async_client", httpx.AsyncClient(follow_redirects=False))
    # 6 nouvelles tentatives espacées (Retry-After respecté) : les offres gratuites renvoient souvent 429. Le
    # diagnostic n'en fait aucune (max_retries=0) : chaque tentative compte dans un quota du jour (Gemini)
    options.setdefault("max_retries", 6)
    llm = ChatOpenAI(model=f["modele"], base_url=f["url"], api_key=cle, temperature=temperature,
                     timeout=timeout, **options)
    # SF7 : en-têtes de limite de l'offre captés à chaque réponse (sorties/quota.json), sans changer les appels ;
    # la plateforme notée dans la configuration sert au compteur de tokens du mois (noeuds.appeler)
    nom_quota = quota.plateforme(f["url"])
    with contextlib.suppress(Exception):   # client inattendu : l'appel au LLM passe avant le suivi de l'offre
        quota.brancher(llm.root_client._client)
    llm = llm.bind(response_format={"type": "json_object"})
    return llm.with_config(metadata={"plateforme": nom_quota}) if nom_quota else llm


def _ollama(f: dict, temperature: float):
    """Modèle local via l'API native d'Ollama : num_ctx fixé explicitement (l'interface compatible OpenAI
    ne le permet pas) et sortie JSON imposée. La limite est transmise aux agents pour l'alerte de troncature."""
    from langchain_ollama import ChatOllama
    base = re.sub(r"/v1/?$", "", f["url"])
    llm = ChatOllama(model=f["modele"], base_url=base, num_ctx=f["contexte"], format="json",
                     temperature=temperature,
                     client_kwargs={"follow_redirects": False} if f.get("studio_no_redirect") else {})
    return llm.with_config(metadata={"contexte": f["contexte"]})


def reponse_tronquee(e: Exception):
    """Réponse coupée par la limite de sortie (finish_reason « length ») : langchain-openai lève
    LengthFinishReasonError quand le JSON est imposé. On récupère le texte partiel et sa consommation pour que SF3
    en fasse une anomalie de format corrigeable, au lieu d'arrêter le run. None pour toute autre erreur."""
    if type(e).__name__ != "LengthFinishReasonError" or getattr(e, "completion", None) is None:
        return None
    from langchain_core.messages import AIMessage
    choix, usage = e.completion.choices[0], e.completion.usage
    meta = {"finish_reason": "length"}
    if usage is None:
        return AIMessage(content=choix.message.content or "", response_metadata=meta)
    return AIMessage(content=choix.message.content or "", response_metadata=meta,
                     usage_metadata={"input_tokens": usage.prompt_tokens, "output_tokens": usage.completion_tokens,
                                     "total_tokens": usage.total_tokens})


def erreur_api(e: Exception) -> str | None:
    """Message clair pour les erreurs du fournisseur les plus fréquentes, None pour les autres."""
    nom = type(e).__name__
    if nom in ("APITimeoutError", "ReadTimeout", "TimeoutException"):
        return "pas de réponse du fournisseur dans le délai (timeout) : relancer, ou choisir un modèle plus rapide"
    if nom in ("APIConnectionError", "ConnectError", "ConnectionError"):
        return ("fournisseur injoignable (réseau, proxy, ou serveur Ollama arrêté : lancer « ollama serve ») : "
                "vérifier la connexion puis relancer")
    if nom == "LengthFinishReasonError":
        return "réponse coupée par la limite de sortie du modèle : choisir un modèle à plus grande sortie"
    code = getattr(e, "status_code", None)
    if code == 402:   # 11/2026 : Mistral, « billing_no_api_budget_configured » ; jamais retenté par le client
        return ("facturation requise par le fournisseur (402) : chez Mistral, l'offre gratuite « Experiment » "
                "n'existe plus et l'API est payante à l'usage (activer « Billing » dans console.mistral.ai). "
                "Sinon, choisir gemini-lite (gratuit, LLM par défaut) avec une clé Gemini, ou « faux »")
    if code == 429:
        return ("limite de débit ou quota du fournisseur atteint (429) malgré les nouvelles tentatives. "
                "Attendre quelques minutes (une clé neuve peut aussi demander quelques minutes avant d'être prise "
                "en compte) ; les offres gratuites (Gemini, Groq) ont aussi un quota par jour : changer de LLM ou "
                "réessayer le lendemain")
    if code == 503:
        return "modèle du fournisseur surchargé (503), problème temporaire : relancer plus tard"
    if code == 401:
        return "clé API refusée (401) : vérifier la valeur de la clé dans .env ou dans les secrets GitHub"
    if code == 403:
        return ("accès refusé au modèle (403) : il n'est pas inclus dans l'offre de la clé ; choisir un autre "
                "modèle")
    if code == 404:
        return "modèle inconnu du fournisseur (404) : vérifier son nom avec python -m sf8.diagnostic --modeles <nom>"
    if code in (400, 422):
        return (f"requête refusée par le fournisseur ({code}) : prompt trop long pour ce modèle ou option non "
                "prise en charge (sortie JSON imposée)")
    return None


def extraire_json(texte: str) -> str:
    """Retire les balises ```json que certains modèles ajoutent malgré la consigne."""
    m = re.search(r"```(?:json)?\s*(.*?)```", texte, re.DOTALL)
    return (m.group(1) if m else texte).strip()
