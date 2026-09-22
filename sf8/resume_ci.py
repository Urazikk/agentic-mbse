"""Résumé Markdown d'un run pour la page GitHub Actions (lisible sur téléphone).
Usage : python -m sf8.resume_ci dossier_sorties journal.txt >> "$GITHUB_STEP_SUMMARY"
"""
from __future__ import annotations
import json
import os
import pathlib
import sys


def resume(sorties: pathlib.Path, journal: pathlib.Path) -> str:
    env = os.environ
    lignes = [f"## Démo : cas `{env.get('CAS', '?')}`, LLM `{env.get('LLM', '?')}`, "
              f"modèle `{env.get('MODELE', '?')}`", "",
              "> Validation humaine remplacée par `--auto accord` : le lancement du workflow vaut accord.", ""]
    texte = journal.read_text(encoding="utf-8", errors="replace") if journal.is_file() else "(pas de journal)"
    statut = next((l.split(":", 1)[1].strip() for l in texte.splitlines() if l.startswith("Statut")), "échec")
    lignes += [f"**Statut : {statut}**", "", "<details><summary>Journal</summary>", "", "```",
               texte[-6000:], "```", "</details>", ""]
    runs = sorted(sorties.glob("*/"), key=lambda p: p.stat().st_mtime) if sorties.is_dir() else []
    if runs:
        dernier = runs[-1]
        evaluation = dernier / "evaluation.json"
        if evaluation.is_file():
            scores = json.loads(evaluation.read_text(encoding="utf-8"))
            lignes += ["### Comparaison à la référence", "", "| Élément | Rappel | Précision | F1 |",
                       "|---|---|---|---|"]
            lignes += [f"| {k} | {v['rappel']} | {v['precision']} | {v['f1']} |" for k, v in scores.items()]
            lignes.append("")
        conso = dernier / "consommation.json"
        if conso.is_file():
            c = json.loads(conso.read_text(encoding="utf-8"))
            lignes += ["### Consommation du LLM" + (" (estimée)" if c["estime"] else ""), "",
                       "| Agent | Appels | Tokens en entrée | Tokens en sortie |", "|---|---|---|---|"]
            lignes += [f"| {k} | {v['appels']} | {v['entree']} | {v['sortie']} |" for k, v in c["par_agent"].items()]
            lignes += [f"| **Total** | {c['appels']} | {c['entree']} | {c['sortie']} |", ""]
        spec = dernier / "specification.md"
        if spec.is_file():
            lignes += ["### Spécification produite", "", spec.read_text(encoding="utf-8")]
    lignes.append("\nFichiers complets (JSON approuvé, copie Capella) : artefact en bas de la page du run.")
    return "\n".join(lignes)


if __name__ == "__main__":
    print(resume(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])))
