"""Benchmark de la chaîne complète : chaque LLM passe par le vrai graphe (agents, réparation, contrôles,
boucle de correction) jusqu'à la pause humaine. Rien n'est validé ni écrit : on mesure ce que
l'ingénieur recevrait à valider, et ce que cela a coûté.

Complète benchmark.run (une seule réponse brute par modèle).
Usage :
  python -m benchmark.graphe                                   # fournisseurs dont la clé est définie
  python -m benchmark.graphe --fournisseurs ministral-14b groq-gptoss --runs 2
  python -m benchmark.graphe --fournisseurs faux               # sans réseau, pour vérifier l'outil
  python -m benchmark.graphe --fusionner resultats             # tableau unique à partir de plusieurs CSV
Sorties : benchmark/resultats/<date>_graphe.csv (écrit ligne à ligne) et .md (tableau récapitulatif).
"""
from __future__ import annotations
import argparse
import collections
import csv
import datetime
import json
import os
import pathlib
import statistics
import tempfile
import time
import uuid
from cas.comparateur import comparer
from orchestration.graphe import construire_graphe
from orchestration.llm import creer_llm
from orchestration.run import reponses_par_defaut
from sf3.etat import EtatSRD
from .fournisseurs import disponibles

CAS_PAR_DEFAUT = ["cas/definitions/drone_s2_provisoire.json", "cas/definitions/ife_s1.json",
                  "cas/definitions/ife_s3.json", "cas/definitions/aida_s1.json", "cas/definitions/aida_s2.json",
                  "cas/definitions/aida_s3.json", "cas/definitions/aida_liens.json"]
CHAMPS = ["cas", "fournisseur", "run", "statut", "duree_s", "appels", "tokens_entree", "tokens_sortie",
          "tokens_estimes", "corrections", "reparations", "anomalies_nouvelles", "anomalies_preexistantes",
          "codes_anomalies",
          "nb_fonctions", "nb_exigences", "exigences_liees", "f1_capacites", "f1_fonctions", "f1_echanges",
          "f1_liens",
          "erreur"]


def codes_anomalies(anomalies: list[dict]) -> str:
    """Codes des anomalies nouvelles restantes, comptés et triés : « EXIGENCE_ORPHELINE x3 ; REF_INCONNUE x1 »."""
    n = collections.Counter(a["code"] for a in anomalies if not a.get("preexistante"))
    return " ; ".join(f"{code} x{k}" for code, k in sorted(n.items()))


def _compter_codes(texte: str | None) -> collections.Counter:
    """Relit la colonne codes_anomalies (vide ou absente dans les anciens CSV)."""
    n: collections.Counter = collections.Counter()
    for morceau in (texte or "").split(" ; "):
        if " x" in morceau:
            code, k = morceau.rsplit(" x", 1)
            n[code] += int(k)
    return n


def executer(chemin_cas: pathlib.Path, fournisseur: str, max_corrections: int = 2, llm=None,
             details: pathlib.Path | None = None) -> dict:
    """Un passage de la chaîne jusqu'à la pause humaine. llm : pour les tests (sinon créé par nom).
    details : fichier JSON où garder l'état final et les anomalies (pour comprendre un échec)."""
    cas = json.loads(chemin_cas.read_text(encoding="utf-8"))
    ligne: dict = {"cas": chemin_cas.stem, "fournisseur": fournisseur}
    t0 = time.perf_counter()
    try:
        llm = llm or creer_llm(fournisseur, reponses_faux=reponses_par_defaut(chemin_cas, cas))
        with tempfile.TemporaryDirectory() as dossier:   # l'export n'est jamais atteint
            g = construire_graphe(llm, dossier)
            config = {"configurable": {"thread_id": uuid.uuid4().hex}}
            res = g.invoke({"cas": cas, "max_corrections": max_corrections}, config)
    except Exception as e:   # quota, réseau, clé : la ligne est gardée avec l'erreur
        return ligne | {"statut": "erreur", "duree_s": round(time.perf_counter() - t0, 1),
                        "erreur": f"{type(e).__name__}: {e}"[:300]}
    ligne["duree_s"] = round(time.perf_counter() - t0, 1)
    pause = res.get("__interrupt__")
    ligne["statut"] = "a_valider" if pause else res.get("statut", "?")
    etat = pause[0].value["etat"] if pause else res.get("etat")
    anomalies = pause[0].value["anomalies"] if pause else res.get("anomalies", [])
    conso = res.get("consommation", [])
    ligne |= {
        "appels": len(conso),
        "tokens_entree": sum(c["entree"] for c in conso),
        "tokens_sortie": sum(c["sortie"] for c in conso),
        "tokens_estimes": any(c["estime"] for c in conso),
        "corrections": res.get("corrections", 0),
        "reparations": res.get("reparations", 0),   # réparations une à une (le journal les regroupe par note)
        "anomalies_nouvelles": sum(not a.get("preexistante") for a in anomalies),
        "anomalies_preexistantes": sum(bool(a.get("preexistante")) for a in anomalies),
        "codes_anomalies": codes_anomalies(anomalies),
    }
    if details:
        details.parent.mkdir(parents=True, exist_ok=True)
        details.write_text(json.dumps({"statut": ligne["statut"], "anomalies": anomalies, "etat": etat,
                                       "journal": res.get("journal", [])}, ensure_ascii=False, indent=1,
                                      default=str), encoding="utf-8")
    if etat:
        srd = EtatSRD.model_validate(etat)
        liees = {l.exigence for l in srd.liens}
        ligne |= {"nb_fonctions": len(srd.fonctions), "nb_exigences": len(srd.exigences),
                  "exigences_liees": round(len(liees & {r.id for r in srd.exigences}) / len(srd.exigences), 2)
                  if srd.exigences else None}
        if cas.get("reference") and srd.fonctions:
            ref = EtatSRD.model_validate_json(pathlib.Path(cas["reference"]).read_text(encoding="utf-8"))
            s = comparer(ref, srd)
            ligne |= {"f1_capacites": s["capacites"]["f1"], "f1_fonctions": s["fonctions"]["f1"],
                      "f1_echanges": s["echanges"]["f1"], "f1_liens": s.get("liens", {}).get("f1")}
    return ligne


def _moy(lignes: list[dict], cle: str):
    val = [l[cle] for l in lignes if isinstance(l.get(cle), (int, float)) and not isinstance(l.get(cle), bool)]
    return round(statistics.mean(val), 2) if val else "-"


def resume(lignes: list[dict]) -> str:
    """Tableau Markdown agrégé par cas et fournisseur."""
    out = ["| Cas | Fournisseur | Validation atteinte | Appels | Tokens (entrée + sortie) | Corrections | "
           "Réparations | Anomalies restantes | Anomalies fréquentes | Exigences liées | F1 fonctions | F1 liens | "
           "Durée (s) |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for cle in dict.fromkeys((l["cas"], l["fournisseur"]) for l in lignes):
        ls = [l for l in lignes if (l["cas"], l["fournisseur"]) == cle]
        ok = [l for l in ls if l["statut"] == "a_valider"]
        tokens = [l["tokens_entree"] + l["tokens_sortie"] for l in ok]
        estime = " (estimés)" if any(l.get("tokens_estimes") for l in ok) else ""
        codes = sum((_compter_codes(l.get("codes_anomalies")) for l in ls), collections.Counter())
        frequentes = ", ".join(f"{c} x{k}" for c, k in sorted(codes.items(), key=lambda x: (-x[1], x[0]))[:3])
        out.append(f"| {cle[0]} | {cle[1]} | {len(ok)}/{len(ls)} | {_moy(ok, 'appels')} | "
                   f"{round(statistics.mean(tokens)) if tokens else '-'}{estime} | {_moy(ok, 'corrections')} | "
                   f"{_moy(ok, 'reparations')} | {_moy(ok, 'anomalies_nouvelles')} | {frequentes or '-'} | "
                   f"{_moy(ok, 'exigences_liees')} | {_moy(ok, 'f1_fonctions')} | {_moy(ok, 'f1_liens')} | "
                   f"{_moy(ls, 'duree_s')} |")
    erreurs = [l for l in lignes if l["statut"] == "erreur"]
    if erreurs:
        out += ["", "Erreurs :"] + [f"- {l['cas']} / {l['fournisseur']} / run {l['run']} : {l['erreur']}"
                                    for l in erreurs]
    echecs = [l for l in lignes if l["statut"] == "echec"]
    if echecs:
        out += ["", "Échecs (anomalies restantes après la dernière correction) :"]
        out += [f"- {l['cas']} / {l['fournisseur']} / run {l['run']} : {l.get('codes_anomalies') or '-'}"
                for l in echecs]
    return "\n".join(out)


def lire_csv(fichiers: list[pathlib.Path]) -> list[dict]:
    """Relit des CSV de benchmark (jobs parallèles de la CI) avec les types d'origine."""
    lignes = []
    for f in fichiers:
        with open(f, newline="", encoding="utf-8") as fh:
            for brut in csv.DictReader(fh):
                l: dict = {}
                for k, v in brut.items():
                    if k == "tokens_estimes":
                        l[k] = v == "True"
                    elif v == "" or k in ("cas", "fournisseur", "statut", "codes_anomalies", "erreur"):
                        l[k] = v or None
                    else:
                        l[k] = float(v) if "." in v else int(v)
                lignes.append(l)
    return lignes


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--cas", nargs="+", default=CAS_PAR_DEFAUT)
    p.add_argument("--fournisseurs", nargs="*", help="défaut : ceux dont la clé est définie (Ollama si OLLAMA_URL)")
    p.add_argument("--runs", type=int, default=1)
    p.add_argument("--max-corrections", type=int, default=2)
    p.add_argument("--pause", type=float, default=5.0, help="secondes entre deux passages (quotas gratuits)")
    p.add_argument("--sortie", default="benchmark/resultats")
    p.add_argument("--fusionner", metavar="DOSSIER", help="assembler les CSV d'un dossier en un seul tableau")
    a = p.parse_args()
    if a.fusionner:
        lignes = lire_csv(sorted(pathlib.Path(a.fusionner).rglob("*_graphe.csv")))
        print(resume(lignes) if lignes else "Aucun résultat.")
        return
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    noms = a.fournisseurs or [n for n in disponibles() if not n.startswith("ollama") or os.getenv("OLLAMA_URL")]
    if not noms:
        raise SystemExit("Aucun fournisseur : définir une clé (voir .env.exemple) ou passer --fournisseurs faux")
    sortie = pathlib.Path(a.sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    lignes = []
    # CSV écrit ligne à ligne : un run interrompu (délai de la CI) garde ses résultats
    with open(sortie / f"{stamp}_graphe.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CHAMPS)
        w.writeheader()
        for chemin in a.cas:
            for nom in noms:
                for i in range(1, a.runs + 1):
                    details = sortie / f"{stamp}_details" / f"{pathlib.Path(chemin).stem}_{nom}_{i}.json"
                    ligne = executer(pathlib.Path(chemin), nom, a.max_corrections, details=details) | {"run": i}
                    lignes.append(ligne)
                    w.writerow({k: ligne.get(k, "") for k in CHAMPS})
                    fh.flush()
                    print(f"{ligne['cas']:22}{nom:16}run {i}  {ligne['statut']:10}"
                          f"{ligne.get('appels', '-')} appels  {ligne.get('erreur') or ''}", flush=True)
                    if a.pause and nom != "faux":
                        time.sleep(a.pause)
    tableau = resume(lignes)
    (sortie / f"{stamp}_graphe.md").write_text(f"# Benchmark de la chaîne ({stamp})\n\n{tableau}\n",
                                               encoding="utf-8")
    print("\n" + tableau)


if __name__ == "__main__":
    main()
