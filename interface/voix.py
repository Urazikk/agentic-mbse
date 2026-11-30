"""Dictée vocale dans l'interface : alternative au clavier pour décrire le besoin, dicter des exigences ou
répondre à une proposition. L'audio enregistré par le micro du navigateur (st.chat_input(accept_audio=True))
est transcrit par Voxtral de Mistral (même clé que le LLM, environ 1 s pour une phrase ; payant à l'usage depuis
la fin de l'offre gratuite « Experiment » en 11/2026, 402 sans facturation activée),
puis remis dans la zone de saisie sans être envoyé : l'ingénieur relit, corrige une erreur de transcription ou
complète, puis envoie par Entrée (depouiller). Seul appel sortant ajouté : l'audio part chez Mistral, comme le texte
du message partirait au LLM.
Modèle : TRANSCRIPTION_MODELE dans .env (voxtral-mini-latest par défaut).
"""
from __future__ import annotations
import os
import re
import time
import requests

URL = "https://api.mistral.ai/v1/audio/transcriptions"
MODELE = "voxtral-mini-latest"
CLE = "MISTRAL_API_KEY"


class DicteeImpossible(Exception):
    """Message lisible pour l'ingénieur (clé absente, quota, réseau)."""


def disponible() -> bool:
    return bool(os.getenv(CLE))


ABREVIATIONS = {"m", "mm", "mme", "mmes", "mlle", "dr", "pr", "st", "ste", "cf", "etc", "ex", "réf", "no", "vol"}


def en_lignes(texte: str) -> str:
    """Une phrase par ligne : des exigences dictées à la suite (« Le système doit ... . Le système doit ... »)
    deviennent des lignes distinctes, que le chat lit comme autant d'exigences (scénario S2). Pas de coupure
    après une abréviation (« M. Dupont ») ou une initiale."""
    def couper(m: re.Match) -> str:
        avant = re.search(r"(\w+)[.]$", m.string[:m.start()])
        if avant and (avant.group(1).lower() in ABREVIATIONS or len(avant.group(1)) == 1):
            return m.group(0)
        return "\n"
    return re.sub(r"(?<=[.!?;])\s+(?=[A-ZÀ-ÖØ-Ý])", couper, texte.strip())


def transcrire(audio: bytes, nom: str = "dictee.wav", essais: int = 3) -> str:
    """Texte dicté, une phrase par ligne. Lève DicteeImpossible avec un message clair."""
    cle = os.getenv(CLE)
    if not cle:
        raise DicteeImpossible(f"dictée indisponible : {CLE} absente de .env (voir .env.exemple)")
    for essai in range(essais):
        try:
            r = requests.post(URL, headers={"Authorization": f"Bearer {cle}"},
                              files={"file": (nom, audio, "audio/wav")},
                              data={"model": os.getenv("TRANSCRIPTION_MODELE", MODELE), "language": "fr"},
                              timeout=60)
        except requests.RequestException as e:
            raise DicteeImpossible(f"dictée impossible, Mistral injoignable : {e}") from None
        if r.status_code == 402:   # 11/2026 : facturation à l'usage non activée sur le compte Mistral
            raise DicteeImpossible("dictée indisponible : la transcription Mistral est payante à l'usage depuis la "
                                   "fin de l'offre gratuite « Experiment » (402). Activer « Billing » dans "
                                   "console.mistral.ai, ou taper le texte")
        if r.status_code == 429:   # limite de débit du compte
            if essai < essais - 1:
                time.sleep(2)
                continue
            raise DicteeImpossible("quota Mistral atteint : réessayer dans quelques secondes")
        if r.status_code != 200:
            raise DicteeImpossible(f"dictée refusée par Mistral (HTTP {r.status_code}) : {r.text[:200]}")
        try:
            texte = en_lignes(str(r.json().get("text") or ""))
        except (ValueError, AttributeError):   # réponse qui n'est pas l'objet JSON attendu
            raise DicteeImpossible("réponse de transcription illisible : réessayer") from None
        if not texte:
            raise DicteeImpossible("rien n'a été compris : parler plus près du micro puis réessayer")
        return texte
    raise DicteeImpossible("quota Mistral atteint : réessayer dans quelques secondes")


def depouiller(saisie, transcrire=transcrire) -> tuple[str | None, str | None, str | None]:
    """Valeur de st.chat_input -> (message à envoyer, texte à remettre dans la zone de saisie, erreur de dictée).
    Un message tapé est envoyé tel quel. Une dictée n'est jamais envoyée directement : sa transcription, après le
    texte déjà tapé, revient dans la zone de saisie pour être relue, corrigée ou complétée, puis envoyée par
    Entrée. Si la transcription échoue, le texte tapé revient dans la zone (rien n'est perdu ni envoyé)."""
    if saisie is None or isinstance(saisie, str):
        return saisie or None, None, None
    if getattr(saisie, "audio", None) is None:
        return (getattr(saisie, "text", "") or "").strip() or None, None, None
    texte, erreur = lire(saisie, transcrire)
    return None, texte, erreur


def lire(saisie, transcrire=transcrire) -> tuple[str | None, str | None]:
    """Valeur de st.chat_input -> (texte du message, erreur de dictée). Texte écrit seul, texte dicté seul, ou
    les deux (le texte dicté suit le texte écrit)."""
    if saisie is None or isinstance(saisie, str):
        return saisie, None
    texte = (getattr(saisie, "text", "") or "").strip()
    audio = getattr(saisie, "audio", None)
    if audio is None:
        return texte or None, None
    try:
        dicte = transcrire(audio.getvalue())
    except DicteeImpossible as e:
        return texte or None, str(e)
    return f"{texte}\n{dicte}".strip() or None, None
