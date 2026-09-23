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
    llm = ChatOpenAI(model=f["modele"], base_url=f["url"], api_key=cle, temperature=temperature,
                     timeout=timeout, max_retries=2, **options)
    return llm.bind(response_format={"type": "json_object"})


def _ollama(f: dict, temperature: float):
    """Modèle local via l'API native d'Ollama : num_ctx fixé explicitement (l'interface compatible OpenAI
    ne le permet pas) et sortie JSON imposée. La limite est transmise aux agents pour l'alerte de troncature."""
    from langchain_ollama import ChatOllama
    base = re.sub(r"/v1/?$", "", f["url"])
    llm = ChatOllama(model=f["modele"], base_url=base, num_ctx=f["contexte"], format="json",
                     temperature=temperature)
    return llm.with_config(metadata={"contexte": f["contexte"]})


def extraire_json(texte: str) -> str:
    """Retire les balises ```json que certains modèles ajoutent malgré la consigne."""
    m = re.search(r"```(?:json)?\s*(.*?)```", texte, re.DOTALL)
    return (m.group(1) if m else texte).strip()
