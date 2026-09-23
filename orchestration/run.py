"""Lancer la chaîne sur un cas.
Usage :
  python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json
  python -m orchestration.run --cas ... --auto accord      # sans saisie (démo, CI)
  python -m orchestration.run --cas ... --llm faux         # sans réseau ni clé API
  python -m orchestration.run --cas ... --llm faux --reponses orchestration/reponses_faux_llm/scenarios/s2_forme.json
  python -m orchestration.run --cas ... --llm faux --decisions "refus:ajouter une fonction,accord"
  python -m orchestration.run --cas cas/definitions/ife_s3.json --llm faux   # S3 : compléter IFE
  python -m orchestration.run --cas cas/definitions/ife_s1.json --llm faux   # S1 : consigne seule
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


def lire_decisions(texte: str | None) -> list[dict]:
    """'refus:ajouter une fonction,accord' -> décisions à rejouer dans l'ordre aux pauses humaines."""
    decisions = []
    for brut in filter(None, (x.strip() for x in (texte or "").split(","))):
        verdict, _, commentaire = brut.partition(":")
        if verdict.strip() not in ("accord", "refus"):
            raise SystemExit(f"Erreur : décision {brut!r}, attendu accord ou refus[:commentaire]")
        decisions.append({"verdict": verdict.strip(), "commentaire": commentaire.strip()})
    return decisions


def demander(auto: str | None, decisions: list[dict] | None = None) -> dict:
    if decisions:
        d = decisions.pop(0)
        print(f"Décision scriptée : {d['verdict']} {d['commentaire']}".rstrip())
        return d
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
    p.add_argument("--decisions", help="décisions rejouées dans l'ordre, ex. 'refus:ajouter X,accord' "
                                        "(ensuite --auto ou saisie)")
    a = p.parse_args()
    load_dotenv()

    cas = json.loads(pathlib.Path(a.cas).read_text(encoding="utf-8"))
    run_id = uuid.uuid4().hex[:8]
    reponses = a.reponses or reponses_par_defaut(pathlib.Path(a.cas), cas)
    try:
        llm = creer_llm(a.llm, reponses_faux=reponses)
    except (ValueError, RuntimeError) as e:
        raise SystemExit(f"Erreur : {e}")
    graphe = construire_graphe(llm, pathlib.Path(a.sortie) / run_id, modele=a.modele)
    config = {"configurable": {"thread_id": run_id}}

    decisions = lire_decisions(a.decisions)
    res = graphe.invoke({"cas": cas, "max_corrections": a.max_corrections}, config)
    while "__interrupt__" in res:
        afficher(res["__interrupt__"][0].value)
        res = graphe.invoke(Command(resume=demander(a.auto, decisions)), config)

    print("\n".join(res.get("journal", [])))
    print(f"Bilan : {res.get('corrections', 0)} tour(s) de correction, "
          f"{res.get('reparations', 0)} réparation(s) automatique(s)")
    print("Statut :", res.get("statut"))
    for f in res.get("fichiers", []):
        print("Fichier :", f)
    consommation(res.get("consommation", []), pathlib.Path(a.sortie) / run_id)
    if cas.get("reference") and res.get("statut") == "exporte":
        evaluer(cas["reference"], res["etat"], pathlib.Path(a.sortie) / run_id)
    raise SystemExit(0 if res.get("statut") == "exporte" else 1)


def reponses_par_defaut(chemin_cas: pathlib.Path, cas: dict) -> pathlib.Path:
    """Jeu du faux LLM : celui qui porte le nom du cas s'il existe, sinon celui du scénario."""
    propre = REPONSES / f"{chemin_cas.stem}.json"
    if propre.is_file():
        return propre
    return REPONSES / {"S1": "ife_s1.json", "S3": "ife_s3.json"}.get(cas.get("scenario"), "drone_s2.json")


def consommation(appels: list[dict], dossier: pathlib.Path) -> None:
    """SF7 : tokens consommés par agent, pour suivre les quotas gratuits."""
    if not appels:
        return
    total = {"appels": len(appels), "entree": sum(c["entree"] for c in appels),
             "sortie": sum(c["sortie"] for c in appels), "estime": any(c["estime"] for c in appels),
             "par_agent": {}}
    for c in appels:
        a = total["par_agent"].setdefault(c["agent"], {"appels": 0, "entree": 0, "sortie": 0})
        a["appels"] += 1
        a["entree"] += c["entree"]
        a["sortie"] += c["sortie"]
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "consommation.json").write_text(json.dumps(total, indent=2), encoding="utf-8")
    print(f"Consommation : {total['appels']} appels, {total['entree']} tokens en entrée, "
          f"{total['sortie']} en sortie" + (" (estimés)" if total["estime"] else ""))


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
