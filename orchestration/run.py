"""Lancer la chaîne sur un cas.
Usage :
  python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json
  python -m orchestration.run --cas ... --auto accord      # sans saisie (démo, CI)
  python -m orchestration.run --cas ... --llm faux         # sans réseau ni clé API
  python -m orchestration.run --cas cas/definitions/ife_s3.json --llm faux   # S3 : compléter IFE
  python -m orchestration.run --cas ... --modele cas/modeles/vide/empty.aird   # + copie Capella
LLM par défaut : mistral-small. Les clés API sont lues dans .env (voir .env.exemple).
"""
from __future__ import annotations
import argparse
import json
import pathlib
import uuid
from dotenv import load_dotenv
from langgraph.types import Command
from cas.comparateur import comparer
from sf3.etat import EtatSRD
from .faux_llm import REPONSES
from .graphe import construire_graphe
from .llm import PAR_DEFAUT, creer_llm


def afficher(pause: dict) -> None:
    e = pause["etat"]
    print(f"\n{len(e['capacites'])} capacités, {len(e['fonctions'])} fonctions, "
          f"{len(e['echanges'])} échanges, {len(e['exigences'])} exigences, {len(e['liens'])} liens")
    for a in pause["anomalies"]:
        print(f"  [{a['code']}] {a['element']} : {a['message']}"
              + (" (déjà dans le modèle d'entrée)" if a.get("preexistante") else ""))


def demander(auto: str | None) -> dict:
    if auto:
        return {"verdict": auto, "commentaire": "mode automatique"}
    verdict = ""
    while verdict not in ("accord", "refus"):
        verdict = input("Verdict (accord/refus) : ").strip().lower()
    return {"verdict": verdict, "commentaire": input("Commentaire : ").strip()}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--cas", required=True)
    p.add_argument("--llm", default=PAR_DEFAUT, help="faux ou un nom de benchmark/fournisseurs.py")
    p.add_argument("--reponses", help="jeu de réponses du faux LLM (défaut selon le scénario)")
    p.add_argument("--sortie", default="sorties")
    p.add_argument("--modele", help=".aird Capella : l'état approuvé est écrit dans une copie")
    p.add_argument("--max-corrections", type=int, default=3)
    p.add_argument("--auto", choices=["accord", "refus"])
    a = p.parse_args()
    load_dotenv()

    cas = json.loads(pathlib.Path(a.cas).read_text(encoding="utf-8"))
    run_id = uuid.uuid4().hex[:8]
    reponses = a.reponses or REPONSES / ("ife_s3.json" if cas.get("scenario") == "S3" else "drone_s2.json")
    try:
        llm = creer_llm(a.llm, reponses_faux=reponses)
    except (ValueError, RuntimeError) as e:
        raise SystemExit(f"Erreur : {e}")
    graphe = construire_graphe(llm, pathlib.Path(a.sortie) / run_id, modele=a.modele)
    config = {"configurable": {"thread_id": run_id}}

    res = graphe.invoke({"cas": cas, "max_corrections": a.max_corrections}, config)
    while "__interrupt__" in res:
        afficher(res["__interrupt__"][0].value)
        res = graphe.invoke(Command(resume=demander(a.auto)), config)

    print("\n".join(res.get("journal", [])))
    print("Statut :", res.get("statut"))
    for f in res.get("fichiers", []):
        print("Fichier :", f)
    if cas.get("reference") and res.get("statut") == "exporte":
        evaluer(cas["reference"], res["etat"], pathlib.Path(a.sortie) / run_id)
    raise SystemExit(0 if res.get("statut") == "exporte" else 1)


def evaluer(reference: str, etat: dict, dossier: pathlib.Path) -> None:
    """Compare l'état approuvé à la référence du cas (rappel, précision, F1) et l'enregistre."""
    ref = EtatSRD.model_validate_json(pathlib.Path(reference).read_text(encoding="utf-8"))
    scores = comparer(ref, EtatSRD.model_validate(etat))
    scores.pop("paires_fonctions")
    (dossier / "evaluation.json").write_text(json.dumps(scores, indent=2), encoding="utf-8")
    for k, v in scores.items():
        print(f"Référence {k} : rappel {v['rappel']}, précision {v['precision']}, F1 {v['f1']}")


if __name__ == "__main__":
    main()
