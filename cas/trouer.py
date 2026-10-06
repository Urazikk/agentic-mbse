"""Fabrique une entrée S3 en retirant une part du modèle de référence.
L'agent doit compléter ; on compare ensuite sa sortie à la référence complète.
Usage : python -m cas.trouer cas/references/ife_sa.json cas/entrees/ife_s3_troue.json --part 0.5 --graine 1
"""
from __future__ import annotations
import argparse
import json
import pathlib
import random
from sf3.etat import EtatSRD


def trouer(ref: EtatSRD, part: float, graine: int) -> EtatSRD:
    rng = random.Random(graine)
    feuilles = [f.id for f in ref.fonctions if f.allouee_a == "Systeme"
                and not any(g.parent == f.id for g in ref.fonctions)]
    retirees = set(rng.sample(feuilles, int(len(feuilles) * part)))
    d = json.loads(ref.model_dump_json())
    d["fonctions"] = [f for f in d["fonctions"] if f["id"] not in retirees]
    d["echanges"] = [e for e in d["echanges"] if e["source_fct"] not in retirees and e["cible_fct"] not in retirees]
    for c in d["capacites"] + d["chaines"]:
        c["fonctions"] = [f for f in c["fonctions"] if f not in retirees]
    restants = {e["id"] for e in d["echanges"]}
    for ch in d["chaines"]:
        ch["echanges"] = [e for e in ch.get("echanges", []) if e in restants]
    d["liens"] = [l for l in d["liens"] if l["fonction"] not in retirees]
    for ct in d.get("contraintes", []):
        ct["elements"] = [e for e in ct["elements"] if e not in retirees]
    return EtatSRD.model_validate(d)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("ref")
    p.add_argument("sortie")
    p.add_argument("--part", type=float, default=0.3)
    p.add_argument("--graine", type=int, default=1)
    a = p.parse_args()
    ref = EtatSRD.model_validate_json(pathlib.Path(a.ref).read_text(encoding="utf-8"))
    t = trouer(ref, a.part, a.graine)
    pathlib.Path(a.sortie).write_text(t.model_dump_json(indent=2, exclude_none=True), encoding="utf-8")
    print(f"{len(ref.fonctions) - len(t.fonctions)} fonctions retirées sur {len(ref.fonctions)}")
