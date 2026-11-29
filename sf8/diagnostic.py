"""SF8 : vérifier qu'une installation est prête, sur n'importe quelle machine.
Usage :
  python -m sf8.diagnostic                       # Python, dépendances, clés API, Capella (import automatique)
  python -m sf8.diagnostic --appel codestral     # + un petit appel réel au LLM et les en-têtes de limite reçus
  python -m sf8.diagnostic --modeles groq-gptoss # modèles proposés par le fournisseur
Code de sortie 0 si tout est prêt, 1 sinon.
"""
from __future__ import annotations
import argparse
import importlib.metadata
import pathlib
import sys
import time

from sf8 import VERSION

RACINE = pathlib.Path(__file__).resolve().parent.parent
PAQUETS = ["pydantic", "langgraph", "langgraph-checkpoint-sqlite", "langchain-core", "langchain-openai",
           "langchain-ollama", "python-dotenv", "capellambse", "requests", "pytest", "streamlit",
           "pypdf", "python-docx"]
PYTHON_MIN = (3, 11)
AUCUNE_CLE = "aucune clé API"
# avertissements : signalés sans bloquer (la démo marche sans clé, l'export sans import automatique)
AVERTISSEMENTS = (AUCUNE_CLE, "import automatique Capella", "Capella : ")
VERSION_EQUIPE = "7.0"   # version de Capella de l'équipe (validée par le tuteur)


def verifier_python() -> tuple[bool, str]:
    v = sys.version_info
    return v >= PYTHON_MIN, f"Python {v.major}.{v.minor}.{v.micro} (minimum {PYTHON_MIN[0]}.{PYTHON_MIN[1]})"


def verifier_paquets() -> list[tuple[bool, str]]:
    res = []
    for p in PAQUETS:
        try:
            res.append((True, f"{p} {importlib.metadata.version(p)}"))
        except importlib.metadata.PackageNotFoundError:
            res.append((False, f"{p} absent : pip install -r requirements.txt"))
    return res


def verifier_cles() -> tuple[bool, str]:
    from dotenv import load_dotenv
    from benchmark.fournisseurs import disponibles
    env = RACINE / ".env"
    load_dotenv(env)
    dispo = [n for n in disponibles() if not n.startswith("ollama")]
    if dispo:
        return True, f"clés trouvées pour : {', '.join(dispo)}"
    aide = "créer .env depuis .env.exemple" if not env.exists() else "renseigner une clé dans .env"
    return False, f"{AUCUNE_CLE} ({aide}) ; seul --llm faux ou Ollama local fonctionnera"


def verifier_capella() -> list[tuple[bool, str]]:
    """Import automatique dans Capella (sf5.import_capella), si CAPELLA_HOME et CAPELLA_WORKSPACE sont dans .env :
    installation complète, add-on Requirements compilé, version de l'équipe, workspace libre."""
    import os
    from sf5 import import_capella as ic
    conf = ic.configuration()
    if conf is None:
        return [(False, "import automatique Capella non configuré (CAPELLA_HOME et CAPELLA_WORKSPACE dans .env, "
                        "voir README) : la copie Capella sera à importer à la main")]
    home, ws = conf
    exe = home / ("capellac.exe" if os.name == "nt" else "capella")
    if not exe.is_file():
        return [(False, f"Capella : CAPELLA_HOME={home} : {exe.name} introuvable "
                        "(dossier qui contient capella.exe attendu)")]
    installes = ic.plugins(home)
    if len(installes) < 500 or not (home / "jre").is_dir():
        return [(False, f"Capella : installation incomplète dans {home} ({len(installes)} plugins, jre "
                        f"{'présent' if (home / 'jre').is_dir() else 'absent'}) : extraction du zip coupée par Windows "
                        "(chemins trop longs) ; réextraire dans un chemin court, ex. C:\\Capella70")]
    version = ic.version_capella(home) or "?"
    res = [(True, f"Capella {version} dans {home}")]
    if not version.startswith(VERSION_EQUIPE + "."):
        res.append((False, f"Capella : {version} au lieu de {VERSION_EQUIPE} (version de l'équipe) : les copies "
                           f"migrées en {version} ne s'ouvriront pas chez les collègues en {VERSION_EQUIPE}"))
    sources = [d.name for d in (home / "dropins").glob("*") if (d / "pom.xml").is_file()]
    if sources:
        res.append((False, f"Capella : dropins/{sources[0]} contient les sources de l'add-on (pom.xml), pas "
                           "l'add-on compilé : le retirer et installer Requirements-dropins-0.14.0 "
                           "(download.eclipse.org)"))
    if ic.PLUGIN_EXIGENCES in installes:
        res.append((True, "add-on Requirements Viewpoint installé"))
    else:
        res.append((False, "Capella : add-on Requirements Viewpoint absent : Capella refusera les modèles avec "
                           "exigences ; dézipper Requirements-dropins-0.14.0 (download.eclipse.org) dans dropins"))
    if ic.workspace_verrouille(ws):
        res.append((False, f"Capella : ouvert sur le workspace {ws} : le fermer avant un export"))
    else:
        res.append((True, f"workspace {ws}{' (sera créé)' if not ws.exists() else ''}"))
    return res


DELAI_APPEL = 120   # secondes : un modèle qui raisonne avant de répondre peut dépasser une minute (offre gratuite)


def appel_test(nom: str, **options) -> tuple[bool, str]:
    """Un seul appel réel : ni nouvelle tentative ni espacement, car une offre gratuite compte chaque tentative dans
    son quota du jour (Gemini : environ 20 requêtes ; avant le 30/11, jusqu'à 7 tentatives par test). En cas d'échec,
    dit si le fournisseur a répondu (statut HTTP, délai des en-têtes, orchestration.quota.capter) : un timeout après
    une réponse 200 = modèle lent, pas réseau. options : transmises à creer_llm (tests)."""
    from langchain_core.messages import HumanMessage
    from orchestration import quota
    from orchestration.llm import creer_llm, extraire_json
    import json
    plateforme = _plateforme(nom)
    if plateforme:   # seule une réponse de cet appel comptera (sous Windows, l'horloge avance par paliers de 15 ms)
        quota.DERNIERES.pop(plateforme, None)
    t0 = time.monotonic()
    try:
        llm = creer_llm(nom, timeout=DELAI_APPEL, max_retries=0, rate_limiter=None, **options)
        texte = llm.invoke([HumanMessage('Réponds uniquement par ce JSON : {"ok": true}')]).content
        json.loads(extraire_json(texte))
        return True, f"{nom} répond en {time.monotonic() - t0:.1f} s"
    except Exception as e:   # le diagnostic doit afficher l'erreur, pas planter
        return False, f"{nom} : {type(e).__name__} : {e}{reponse_recue(plateforme, t0, e)}"


def _plateforme(nom: str) -> str | None:
    from benchmark.fournisseurs import resoudre
    from orchestration import quota
    try:
        return quota.plateforme(resoudre(nom)["url"])
    except ValueError:
        return None


def reponse_recue(plateforme: str | None, t0: float, erreur: Exception) -> str:
    """Précision ajoutée à un échec de appel_test : ce que le fournisseur a renvoyé pendant cet appel (appel_test
    oublie la réponse précédente de la plateforme avant d'appeler)."""
    from orchestration import quota
    if not plateforme:
        return ""
    vu = quota.DERNIERES.get(plateforme)
    duree = f"après {time.monotonic() - t0:.0f} s"
    if not vu:
        return f" ({duree}, aucune réponse du fournisseur)"
    texte = f" ({duree} ; réponse HTTP {vu['statut']} reçue en {max(0.0, vu['recu'] - t0):.1f} s"
    if vu["statut"] == 200 and "Timeout" in type(erreur).__name__:
        texte += (f" : le fournisseur a accepté la requête mais n'a pas fini sa réponse en {DELAI_APPEL} s, modèle "
                  "lent, surchargé ou qui raisonne longtemps")
    return texte + ")"


def entetes_de_limite(nom: str) -> str | None:
    """En-têtes de limite reçus au dernier appel (orchestration.quota.capter), pour vérifier leurs vrais noms avec une
    vraie clé : noms et valeurs des seuls en-têtes « ratelimit » (jamais d'autorisation ni de clé), plus les noms
    des autres en-têtes reçus, au cas où la limite porterait un autre nom."""
    from benchmark.fournisseurs import resoudre
    from orchestration import quota
    try:
        plateforme = quota.plateforme(resoudre(nom)["url"])
    except ValueError:
        return None
    vu = quota.DERNIERES.get(plateforme or "")
    if vu is None:
        return None
    if not vu["entetes"]:
        lignes = ["aucun en-tête de limite (ratelimit) dans la réponse"]
    else:
        lignes = [f"  {k}: {v}" for k, v in sorted(vu["entetes"].items())]
        compris = {(x["nom"], x["type"], x["periode"], x["unite"]) for x in vu["limites"]}
        lignes += [f"  -> {n} : {t}" + (f", par {p}" if p else "") + (f", en {u}" if u else "")
                   for n, t, p, u in sorted(compris, key=lambda c: tuple(str(x) for x in c))]
    autres = [n for n in vu.get("noms", []) if n not in vu["entetes"]]
    if autres:
        lignes.append("autres en-têtes reçus (noms seuls) : " + ", ".join(autres))
    return f"en-têtes de limite reçus de {plateforme} :\n     " + "\n     ".join(lignes)


def lister_modeles(nom: str) -> tuple[bool, str]:
    """Modèles proposés par le fournisseur (GET /models) : les noms changent souvent chez les offres gratuites."""
    import os
    import requests
    from benchmark.fournisseurs import PLATEFORMES, resoudre
    try:   # "groq" seul : liste sans vérifier de modèle configuré
        f = PLATEFORMES[nom] | {"modele": None} if nom in PLATEFORMES else resoudre(nom)
    except ValueError as e:
        return False, str(e)
    if not f["cle"]:
        return False, f"{nom} : modèle local, pas de liste distante"
    try:
        r = requests.get(f.get("liste", f"{f['url']}/models"),
                         headers={"Authorization": f"Bearer {os.getenv(f['cle'], '')}"}, timeout=30)
        r.raise_for_status()
        donnees = r.json()   # liste directe (catalogue GitHub Models) ou {"data": [...]} (API OpenAI)
        ids = sorted(m["id"].removeprefix("models/") for m in (donnees if isinstance(donnees, list)
                                                               else donnees.get("data", [])))
    except Exception as e:
        return False, f"{nom} : liste des modèles indisponible ({type(e).__name__} : {e})"
    if f["modele"] is None:
        return True, f"{nom} : {len(ids)} modèles\n     " + ", ".join(ids)
    present = "présent" if f["modele"] in ids else "ABSENT, choisir un modèle ci-dessous"
    return f["modele"] in ids, f"{nom} : modèle configuré {f['modele']} {present}\n     " + ", ".join(ids)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--appel", metavar="FOURNISSEUR", help="faire un appel réel, ex. codestral")
    p.add_argument("--modeles", metavar="FOURNISSEUR", help="lister les modèles proposés par le fournisseur")
    a = p.parse_args()
    print(f"Agentic MBSE {VERSION}")

    ok_py, msg_py = verifier_python()
    lignes = [(ok_py, msg_py)]
    paquets = verifier_paquets()
    lignes += paquets
    if all(ok for ok, _ in paquets):
        lignes.append(verifier_cles())
        lignes += verifier_capella()
        if a.modeles:
            lignes.append(lister_modeles(a.modeles))
        if a.appel:
            lignes.append(appel_test(a.appel))
            if limites := entetes_de_limite(a.appel):   # vrais noms des en-têtes de limite (SF7), sans secret
                lignes.append((True, limites))
    for ok, msg in lignes:
        # l'absence de clé n'empêche pas la démo avec le faux LLM : simple avertissement
        print(f"[{'OK' if ok else '!!' if msg.startswith(AVERTISSEMENTS) else 'KO'}] {msg}")
    sys.exit(0 if all(ok or msg.startswith(AVERTISSEMENTS) for ok, msg in lignes) else 1)


if __name__ == "__main__":
    main()
