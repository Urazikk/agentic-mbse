"""Benchmark des LLM gratuits sur la génération de l'état SRD.
Usage :
  export MISTRAL_API_KEY=... GROQ_API_KEY=... GEMINI_API_KEY=...
  python -m benchmark.run --cas benchmark/cas/drone_s2.json --runs 3
  python -m benchmark.run --fournisseurs mistral-small ollama-qwen
Sortie : benchmark/resultats/<date>.csv + tableau récapitulatif.
"""
from __future__ import annotations
import argparse
import csv
import datetime
import json
import os
import pathlib
import statistics
import time
import requests
from sf3.controles import charger, controler
from sf3.etat import EtatSRD
from cas.comparateur import comparer
from .fournisseurs import disponibles, resoudre
from .prompts import SYSTEME, utilisateur

CHAMPS = ["cas", "fournisseur", "modele", "run", "statut", "latence_s", "tokens_in", "tokens_out",
          "json_valide", "nb_structure", "nb_tracabilite", "nb_fonctions", "nb_exigences",
          "couverture_exigences", "exigences_liees", "f1_capacites", "f1_fonctions", "rappel_echanges", "erreur"]


def appeler(nom: str, messages: list[dict], timeout: int = 180) -> tuple[str, dict, float]:
    f = resoudre(nom)
    headers = {"Content-Type": "application/json"}
    if f["cle"]:
        headers["Authorization"] = f"Bearer {os.environ[f['cle']]}"
    body = {"model": f["modele"], "messages": messages, "temperature": 0.2,
            "response_format": {"type": "json_object"}}
    t0 = time.perf_counter()
    r = requests.post(f"{f['url']}/chat/completions", headers=headers, json=body, timeout=timeout)
    dt = time.perf_counter() - t0
    r.raise_for_status()
    d = r.json()
    return d["choices"][0]["message"]["content"], d.get("usage", {}), dt


def evaluer(texte: str, cas: dict, ref: EtatSRD | None = None) -> dict:
    etat, rapport = charger(texte)
    if etat is None:
        return {"json_valide": False, "nb_structure": len(rapport.anomalies), "nb_tracabilite": 0}
    r = controler(etat)
    liees = {l.exigence for l in etat.liens}
    n_req = len(etat.exigences)
    # exigences fournies (S2), numérotées REQ-001... : reprises comme exigence ou comme origine d'une contrainte
    fournies = [f"REQ-{i:03d}" for i in range(1, len(cas.get("exigences_fournies", [])) + 1)]
    reprises = {r.id for r in etat.exigences} | {ct.origine for ct in etat.contraintes if ct.origine}
    comp = {}
    if ref is not None:
        c = comparer(ref, etat)
        comp = {"f1_capacites": c["capacites"]["f1"], "f1_fonctions": c["fonctions"]["f1"],
                "rappel_echanges": c["echanges"]["rappel"]}
    return comp | {
        "json_valide": True,
        "nb_structure": sum(a.niveau == "structure" for a in r.anomalies),
        "nb_tracabilite": sum(a.niveau == "tracabilite" for a in r.anomalies),
        "nb_fonctions": len(etat.fonctions),
        "nb_exigences": n_req,
        # part des exigences fournies retrouvées par leur identifiant (S2), et part des exigences reliées
        "couverture_exigences": round(sum(f in reprises for f in fournies) / max(1, len(fournies)), 2),
        "exigences_liees": round(len(liees & {r.id for r in etat.exigences}) / max(1, n_req), 2),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cas", nargs="+", default=sorted(str(x) for x in pathlib.Path("cas/definitions").glob("*.json")))
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--fournisseurs", nargs="*")
    p.add_argument("--pause", type=float, default=2.0, help="secondes entre appels (quotas gratuits)")
    a = p.parse_args()

    noms = a.fournisseurs or disponibles()
    sortie = pathlib.Path("benchmark/resultats")
    sortie.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    lignes = []

    for chemin_cas in a.cas:
      cas = json.loads(lire(chemin_cas))
      nom_cas = pathlib.Path(chemin_cas).stem
      modele = lire(cas["modele_entree"]) if cas.get("modele_entree") else None
      ref = EtatSRD.model_validate_json(lire(cas["reference"])) if cas.get("reference") else None
      messages = [{"role": "system", "content": SYSTEME}, {"role": "user", "content": utilisateur(cas, modele)}]
      for nom in noms:
        for i in range(1, a.runs + 1):
            ligne = {"cas": nom_cas, "fournisseur": nom, "modele": resoudre(nom)["modele"], "run": i}
            try:
                texte, usage, dt = appeler(nom, messages)
                (sortie / f"{stamp}_{nom_cas}_{nom}_{i}.json").write_text(texte, encoding="utf-8")
                ligne |= {"statut": "ok", "latence_s": round(dt, 1),
                          "tokens_in": usage.get("prompt_tokens"), "tokens_out": usage.get("completion_tokens")}
                ligne |= evaluer(texte, cas, ref)
            except Exception as e:
                ligne |= {"statut": "erreur", "erreur": str(e)[:200]}
            lignes.append(ligne)
            print(ligne)
            time.sleep(a.pause)

    with open(sortie / f"{stamp}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CHAMPS)
        w.writeheader()
        for l in lignes:
            w.writerow({k: l.get(k, "") for k in CHAMPS})
    resume(lignes)


def lire(chemin: str) -> str:
    return pathlib.Path(chemin).read_text(encoding="utf-8")


def moyenne(cle: str, lignes: list[dict]) -> float | str:
    return round(statistics.mean(x[cle] for x in lignes), 1) if lignes else "-"


def resume(lignes: list[dict]):
    print(f"\n{'cas':22}{'fournisseur':16}{'ok':>5}{'json%':>7}{'lat moy':>9}{'struct':>8}{'traca':>7}{'f1 fct':>8}")
    for cle in dict.fromkeys((l["cas"], l["fournisseur"]) for l in lignes):
        ls = [l for l in lignes if (l["cas"], l["fournisseur"]) == cle]
        ok = [l for l in ls if l.get("statut") == "ok"]
        val = [l for l in ok if l.get("json_valide")]
        f1 = [x for x in val if x.get("f1_fonctions") is not None]
        print(f"{cle[0]:22}{cle[1]:16}{len(ok):>5}{round(100*len(val)/max(1,len(ls))):>6}%"
              f"{moyenne('latence_s', ok):>9}{moyenne('nb_structure', val):>8}{moyenne('nb_tracabilite', val):>7}"
              f"{moyenne('f1_fonctions', f1):>8}")


if __name__ == "__main__":
    main()
