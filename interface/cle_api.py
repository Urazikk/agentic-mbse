"""SF8 : configurer l'accès au LLM depuis l'interface, sans terminal ni édition de fichier (retours du 16/10).

Au premier lancement, sans clé, l'interface propose de coller une clé : Mistral (consigne du tuteur, LLM mesuré),
ou Gemini et Groq, qui gardent une offre gratuite (11/2026 : l'offre gratuite « Experiment » de Mistral n'existe
plus, son API répond 402 tant que la facturation à l'usage n'est pas activée). La clé est testée par un petit appel
réel (le même que `python -m sf8.diagnostic --appel <modèle>`), puis écrite dans .env (créé depuis .env.exemple
s'il n'existe pas). Seule la ligne de la clé change : commentaires et autres réglages sont gardés tels quels.
La clé n'est jamais affichée ni journalisée : un message d'erreur qui la contiendrait est masqué.
Logique sans Streamlit, testable sans réseau (l'appel de test se remplace par monkeypatch).
"""
from __future__ import annotations
import os
import pathlib
import re
import shutil
from collections.abc import Callable

RACINE = pathlib.Path(__file__).resolve().parent.parent
ENV = RACINE / ".env"
EXEMPLE = RACINE / ".env.exemple"
# Fournisseurs proposés par l'encart, dans l'ordre de préférence : le premier dont la clé est définie donne le LLM
# choisi par défaut (llm_par_defaut). « modele » = nom court de benchmark.fournisseurs, appelé pour tester la clé.
ACCES = {
    "mistral": {
        "nom": "Mistral", "libelle": "Mistral (payant à l'usage)", "cle": "MISTRAL_API_KEY", "modele": "codestral",
        "console": "https://console.mistral.ai/api-keys",
        "etapes": ("Ouvrir la console Mistral et se connecter (adresse e-mail ou Google).",
                   "L'offre gratuite « Experiment » n'existe plus : activer la facturation à l'usage (« Billing », "
                   "carte bancaire ; quelques centimes par analyse avec codestral), puis « API Keys » > « Create new "
                   "key ».",
                   "Copier la clé affichée (elle ne sera plus montrée par Mistral) et la coller ci-dessous.")},
    "gemini": {
        "nom": "Gemini", "libelle": "Gemini (gratuit, quota réduit)", "cle": "GEMINI_API_KEY",
        "modele": "gemini-flash", "console": "https://aistudio.google.com/apikey",
        "etapes": ("Ouvrir Google AI Studio et se connecter avec un compte Google.",
                   "« Create API key » (offre gratuite, sans carte : quelques requêtes par minute et un quota par "
                   "jour, soit quelques analyses par jour).",
                   "Copier la clé et la coller ci-dessous.")},
    "groq": {
        "nom": "Groq", "libelle": "Groq (gratuit)", "cle": "GROQ_API_KEY", "modele": "groq-gptoss",
        "console": "https://console.groq.com/keys",
        "etapes": ("Ouvrir la console Groq et se connecter (adresse e-mail, Google ou GitHub).",
                   "« API Keys » > « Create API Key » (offre gratuite, sans carte, quota de tokens par minute et "
                   "par jour).",
                   "Copier la clé affichée (elle ne sera plus montrée par Groq) et la coller ci-dessous.")},
}
# Mistral, fournisseur par défaut (benchmark.fournisseurs.PAR_DEFAUT) : noms gardés pour les appels existants
CLE = ACCES["mistral"]["cle"]
MODELE_TEST = ACCES["mistral"]["modele"]
CONSOLE = ACCES["mistral"]["console"]
ETAPES = ACCES["mistral"]["etapes"]
FORME = re.compile(r"^[A-Za-z0-9_\-.]{16,200}$")


def configuree(nom: str | None = None) -> bool:
    """Clé `nom` définie ; sans nom, au moins une clé des fournisseurs de l'encart."""
    noms = [nom] if nom else [a["cle"] for a in ACCES.values()]
    return any(os.getenv(n, "").strip() for n in noms)


def llm_par_defaut() -> str:
    """LLM sélectionné au lancement : celui du premier fournisseur de ACCES dont la clé est définie (codestral si
    la clé Mistral l'est), sinon « faux » (réponses enregistrées)."""
    return next((a["modele"] for a in ACCES.values() if configuree(a["cle"])), "faux")


def verifier_forme(valeur: str) -> str | None:
    """Message si la valeur collée ne peut pas être une clé (vide, espaces, guillemets, retour à la ligne)."""
    if not valeur:
        return "collez la clé dans le champ"
    if not FORME.match(valeur):
        return ("ce texte ne ressemble pas à une clé API (lettres et chiffres d'un seul tenant, sans espace ni "
                "guillemet) : recopiez-la depuis la console du fournisseur")
    return None


def masquer(texte: str, valeur: str) -> str:
    """Retire la clé (et ses 8 derniers caractères, parfois cités par les API) d'un message affiché."""
    for morceau in (valeur, valeur[-8:]):
        if len(morceau) >= 8:
            texte = texte.replace(morceau, "***")
    return texte


def ecrire_env(nom: str, valeur: str, env: pathlib.Path | None = None, exemple: pathlib.Path | None = None) -> None:
    """Écrit nom=valeur dans .env. Fichier créé depuis .env.exemple s'il n'existe pas ; une ligne active
    « nom=... » (ou « export nom=... ») est remplacée, sinon la ligne commentée « # nom=... » de l'exemple,
    sinon la clé est ajoutée à la fin. Toutes les autres lignes (commentaires, autres clés) restent identiques."""
    env = env or ENV
    exemple = exemple or EXEMPLE
    if "\n" in valeur or "\r" in valeur:
        raise ValueError("valeur sur plusieurs lignes refusée")
    if not env.exists():
        if exemple.is_file():
            shutil.copyfile(exemple, env)
        else:
            env.write_text("", encoding="utf-8")
        if os.name != "nt":
            env.chmod(0o600)   # fichier de secrets : lisible par son seul propriétaire
    texte = env.read_bytes().decode("utf-8-sig")   # sans traduction des fins de ligne
    fin = "\r\n" if "\r\n" in texte else "\n"
    lignes = texte.splitlines()
    nouvelle = f"{nom}={valeur}"
    active = re.compile(rf"^\s*(?:export\s+)?{re.escape(nom)}\s*=")
    commentee = re.compile(rf"^\s*#\s*{re.escape(nom)}\s*=")
    index = next((i for i, ligne in enumerate(lignes) if active.match(ligne)), None)
    if index is None:
        index = next((i for i, ligne in enumerate(lignes) if commentee.match(ligne)), None)
    if index is None:
        lignes.append(nouvelle)
    else:
        lignes[index] = nouvelle
        # doublons actifs plus bas : python-dotenv garderait la dernière valeur, l'ancienne clé
        lignes = [ligne for i, ligne in enumerate(lignes) if i <= index or not active.match(ligne)]
    temporaire = env.with_name(env.name + ".tmp")
    temporaire.write_text(fin.join(lignes) + fin, encoding="utf-8", newline="")
    if os.name != "nt":
        temporaire.chmod(env.stat().st_mode & 0o777)
    os.replace(temporaire, env)   # jamais de .env à moitié écrit


def _appel(modele: str) -> tuple[bool, str]:
    from sf8.diagnostic import appel_test
    return appel_test(modele)


def tester(valeur: str, acces: str = "mistral",
           appel: Callable[[str], tuple[bool, str]] | None = None) -> tuple[bool, str]:
    """Petit appel réel au LLM du fournisseur `acces` (clé de ACCES) avec la clé collée (variable d'environnement
    le temps de l'appel, rétablie ensuite). Renvoie (succès, message lisible), sans la clé."""
    f = ACCES[acces]
    nom = f["cle"]
    precedente = os.environ.get(nom)
    os.environ[nom] = valeur
    try:
        ok, message = (appel or _appel)(f["modele"])
    except Exception as e:   # l'interface affiche l'erreur, elle ne plante pas
        ok, message = False, f"{type(e).__name__} : {e}"
    finally:
        if precedente is None:
            os.environ.pop(nom, None)
        else:
            os.environ[nom] = precedente
    message = masquer(message, valeur)
    if ok:
        return True, message
    bas = message.lower()
    if "401" in message or "unauthorized" in bas or "authentication" in bas:
        return False, (f"clé refusée par {f['nom']} (401) : vérifiez qu'elle est copiée en entier, ou créez-en "
                       "une autre")
    if "402" in message or "billing" in bas or "payment" in bas:
        # 11/2026 : « billing_no_api_budget_configured » chez Mistral, offre gratuite « Experiment » supprimée
        return False, (f"clé reconnue, mais {f['nom']} demande d'activer la facturation à l'usage (402)"
                       + (" : l'offre gratuite « Experiment » n'existe plus. Activez « Billing » dans la console "
                          "Mistral, ou choisissez Gemini ou Groq (gratuits) ci-dessus" if acces == "mistral" else ""))
    if "429" in message or "rate limit" in bas or "quota" in bas:
        return False, ("clé reconnue mais quota momentanément atteint (429) : réessayez dans une minute"
                       + ("" if acces == "mistral" else " ; le quota gratuit est aussi journalier"))
    if "réponse http 200" in bas and ("timeout" in bas or "timed out" in bas):   # sf8.diagnostic.reponse_recue
        # la clé est bonne (réponse 200), seul le modèle est lent : elle est enregistrée, avec l'avertissement
        return True, (f"clé acceptée par {f['nom']}, mais réponse complète non reçue à temps : modèle lent ou "
                      "surchargé, les analyses risquent d'être longues")
    if "connect" in bas or "timeout" in bas or "timed out" in bas:
        return False, (f"{f['nom']} injoignable (réseau ou proxy) : vérifiez la connexion ; derrière un proxy "
                       "d'entreprise, définir HTTPS_PROXY. Détail : " + message)
    return False, message


def enregistrer(valeur: str, acces: str = "mistral", env: pathlib.Path | None = None,
                appel: Callable[[str], tuple[bool, str]] | None = None) -> tuple[bool, str]:
    """Teste la clé du fournisseur `acces` puis, si l'appel réussit, l'écrit dans .env et la rend active tout de
    suite (sans redémarrer). Une clé refusée n'est pas écrite."""
    valeur = (valeur or "").strip()
    if erreur := verifier_forme(valeur):
        return False, erreur
    ok, message = tester(valeur, acces, appel=appel)
    if not ok:
        return False, message
    nom = ACCES[acces]["cle"]
    try:
        ecrire_env(nom, valeur, env)
    except OSError as e:
        return False, f"clé valide mais .env impossible à écrire ({type(e).__name__}) : vérifier les droits du dossier"
    os.environ[nom] = valeur
    return True, f"Clé testée ({message}) et enregistrée dans .env."
