"""SF8 : vérifier qu'une installation est prête, sur n'importe quelle machine.
Usage :
  python -m sf8.diagnostic                       # Python, dépendances, clés API
  python -m sf8.diagnostic --appel ministral-14b # + un petit appel réel au LLM
  python -m sf8.diagnostic --modeles groq-gptoss # modèles proposés par le fournisseur
Code de sortie 0 si tout est prêt, 1 sinon.
"""
from __future__ import annotations
import argparse
import importlib.metadata
import pathlib
import sys
import time

RACINE = pathlib.Path(__file__).resolve().parent.parent
PAQUETS = ["pydantic", "langgraph", "langgraph-checkpoint-sqlite", "langchain-core", "langchain-openai",
           "langchain-ollama", "python-dotenv", "capellambse", "requests", "pytest", "streamlit"]
PYTHON_MIN = (3, 11)
AUCUNE_CLE = "aucune clé API"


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


def appel_test(nom: str) -> tuple[bool, str]:
    from langchain_core.messages import HumanMessage
    from orchestration.llm import creer_llm, extraire_json
    import json
    try:
        llm = creer_llm(nom, timeout=60)
        t0 = time.perf_counter()
        texte = llm.invoke([HumanMessage('Réponds uniquement par ce JSON : {"ok": true}')]).content
        json.loads(extraire_json(texte))
        return True, f"{nom} répond en {time.perf_counter() - t0:.1f} s"
    except Exception as e:   # le diagnostic doit afficher l'erreur, pas planter
        return False, f"{nom} : {type(e).__name__} : {e}"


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
    p.add_argument("--appel", metavar="FOURNISSEUR", help="faire un appel réel, ex. ministral-14b")
    p.add_argument("--modeles", metavar="FOURNISSEUR", help="lister les modèles proposés par le fournisseur")
    a = p.parse_args()

    ok_py, msg_py = verifier_python()
    lignes = [(ok_py, msg_py)]
    paquets = verifier_paquets()
    lignes += paquets
    if all(ok for ok, _ in paquets):
        lignes.append(verifier_cles())
        if a.modeles:
            lignes.append(lister_modeles(a.modeles))
        if a.appel:
            lignes.append(appel_test(a.appel))
    for ok, msg in lignes:
        # l'absence de clé n'empêche pas la démo avec le faux LLM : simple avertissement
        print(f"[{'OK' if ok else '!!' if msg.startswith(AUCUNE_CLE) else 'KO'}] {msg}")
    sys.exit(0 if all(ok or msg.startswith(AUCUNE_CLE) for ok, msg in lignes) else 1)


if __name__ == "__main__":
    main()
