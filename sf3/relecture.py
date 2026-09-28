"""SF3 niveau 3 : fiche de relecture humaine des liens exigence-fonction face à la référence.

Le F1 des liens apparie les fonctions par similarité de noms : une reformulation juste (« Se localiser »
pour « Fournir les données de navigation ») compte comme une erreur. Cette fiche met côte à côte, pour
chaque exigence notée, les fonctions sources proposées et celles de la référence, pour que l'ingénieur
tranche : lien juste mal mesuré, ou lien faux.

Usage : python -m sf3.relecture --cas cas/definitions/aida_s2.json --etat sorties/<id>/etat_approuve.json
        (sans --etat : dernier état approuvé du dossier sorties/)
"""
from __future__ import annotations
import argparse
import json
import pathlib
from cas.comparateur import apparier, fonctions_comparees
from sf3.etat import EtatSRD


def _fonctions_sources(etat: EtatSRD, exigence: str) -> list[str]:
    return ([l.fonction for l in etat.liens if l.exigence == exigence]
            + [c.element for c in etat.contraintes if c.exigence == exigence and c.element.startswith("FCT")])


def fiche(etat: EtatSRD, ref: EtatSRD, seuil: float = 0.5) -> str:
    """Fiche Markdown : correspondance des fonctions puis, par exigence notée, liens proposés et attendus."""
    nom_gen = {f.id: f.nom for f in etat.fonctions}
    nom_ref = {f.id: f.nom for f in ref.fonctions}
    vers_ref = {g: r for r, g in apparier(*fonctions_comparees(ref, etat), seuil).items()}   # comme le F1
    parents = {f.id: f.parent for f in etat.fonctions}

    def en_ref(fct: str) -> str | None:   # comme le comparateur : l'ancêtre apparié compte
        vus = set()
        while fct and fct not in vus:
            if fct in vers_ref:
                return vers_ref[fct]
            vus.add(fct)
            fct = parents.get(fct)
        return None

    lignes = ["## Relecture des liens exigence-fonction (SF3, niveau 3)", "",
              "Colonne « mesure » : ce que compte le F1 automatique (appariement par noms). "
              "Colonne « avis » : à remplir par l'ingénieur (juste / faux / discutable).", "",
              "### Fonctions principales proposées et leur correspondance automatique", "",
              "| Fonction proposée | Allouée à | Appariée à (référence) |", "|---|---|---|"]
    for f in etat.fonctions:
        if not f.parent:
            r = vers_ref.get(f.id)
            lignes.append(f"| {f.id} {f.nom} | {f.allouee_a} | {f'{r} {nom_ref[r]}' if r else 'aucune'} |")
    textes = {r.id: r.texte for r in ref.exigences} | {r.id: r.texte for r in etat.exigences}
    notees = sorted({l.exigence for l in ref.liens})
    lignes += ["", "### Liens par exigence notée", "",
               "| Exigence | Fonctions sources proposées | Fonctions sources de référence | Mesure | Avis |",
               "|---|---|---|---|---|"]
    justes = 0
    for req in notees:
        attendues = set(_fonctions_sources(ref, req))
        proposees = _fonctions_sources(etat, req)
        retrouvees = {en_ref(f) for f in proposees} & attendues
        mesure = "juste" if retrouvees == attendues and len(proposees) == len(attendues) else \
                 "partiel" if retrouvees else "faux"
        justes += mesure == "juste"
        texte = textes.get(req, "")
        texte = texte if len(texte) <= 90 else texte[:87] + "..."
        prop = "<br>".join(f"{f} {nom_gen.get(f, '?')}" for f in proposees) or "aucune"
        att = "<br>".join(f"{f} {nom_ref.get(f, '?')}" for f in sorted(attendues))
        lignes.append(f"| {req} {texte} | {prop} | {att} | {mesure} | |")
    lignes += ["", f"Mesure automatique : {justes} exigence(s) sur {len(notees)} jugée(s) justes."]
    return "\n".join(lignes) + "\n"


def dernier_etat(sorties: pathlib.Path) -> pathlib.Path:
    etats = sorted(sorties.glob("*/etat_approuve.json"), key=lambda p: p.stat().st_mtime)
    if not etats:
        raise SystemExit(f"Erreur : aucun etat_approuve.json dans {sorties}")
    return etats[-1]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--cas", required=True, help="définition du cas (sa référence doit contenir des liens)")
    p.add_argument("--etat", help="état approuvé à relire (défaut : le dernier de --sorties)")
    p.add_argument("--sorties", default="sorties")
    a = p.parse_args()
    cas = json.loads(pathlib.Path(a.cas).read_text(encoding="utf-8"))
    if not cas.get("reference"):
        raise SystemExit("Erreur : ce cas n'a pas de référence")
    ref = EtatSRD.model_validate_json(pathlib.Path(cas["reference"]).read_text(encoding="utf-8"))
    if not ref.liens:
        raise SystemExit("Erreur : la référence de ce cas ne contient aucun lien exigence-fonction")
    chemin = pathlib.Path(a.etat) if a.etat else dernier_etat(pathlib.Path(a.sorties))
    print(fiche(EtatSRD.model_validate_json(chemin.read_text(encoding="utf-8")), ref))


if __name__ == "__main__":
    main()
