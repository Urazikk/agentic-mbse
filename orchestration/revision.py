"""Révision d'une analyse exportée (aller-retour après l'export, demande du tuteur Thales du 13/12).

Une révision est une nouvelle analyse : même cas que l'origine (scénario, besoin, exigences fournies, modèle
d'entrée S3), plus la version approuvée de l'origine et la demande de l'ingénieur ; elle repart de cette version
(noeuds.revision_de_depart), montre les écarts à la validation (sf3.ecarts) et n'écrit une nouvelle copie Capella et
une nouvelle spécification qu'après un nouvel accord. L'origine et ses fichiers ne sont jamais modifiés.
"""
from __future__ import annotations
import json
import pathlib


def cas_de_revision(meta: dict, dossier_origine: pathlib.Path, run_id: str, demande: str) -> dict:
    """meta : paramètres du run d'origine (sorties/reprise/<id>.json) ; dossier_origine : son dossier d'export.
    La version approuvée est incluse dans le cas : la révision ne dépend plus des fichiers de l'origine."""
    if not demande.strip():
        raise ValueError("révision impossible : décrivez ce qu'il faut changer")
    if meta.get("en_place"):   # le projet contient déjà la version approuvée : la copie la dupliquerait
        raise ValueError("révision impossible : cette analyse a été importée directement dans votre projet ; "
                         "déposez le projet modifié pour le compléter, ou révisez une analyse exportée en copie")
    approuve_json = dossier_origine / "etat_approuve.json"
    if not approuve_json.is_file():
        raise ValueError("révision impossible : seule une analyse exportée peut être révisée "
                         "(version approuvée etat_approuve.json introuvable)")
    approuve = json.loads(approuve_json.read_text(encoding="utf-8"))
    if not approuve.get("decisions") or approuve["decisions"][-1].get("verdict") != "accord":
        raise ValueError("révision impossible : la version enregistrée n'a pas été approuvée")
    approuve.pop("journal", None)   # journal de l'origine : sans intérêt pour les agents, souvent long
    cas = json.loads(pathlib.Path(meta["cas"]).read_text(encoding="utf-8"))
    return {k: v for k, v in cas.items() if k != "revision"} | {
        "revision": {"depuis": run_id, "demande": demande.strip(), "etat": approuve}}


def afficher_modifications(pause: dict) -> list[str]:
    """Lignes de la pause (ligne de commande, proposition.md) : demande de révision et écarts."""
    from sf3.ecarts import resume
    m = pause.get("modifications")
    if not m:
        return []
    lignes = [f"Révision demandée : {pause.get('demande_revision', '')}",
              f"Par rapport à la version approuvée : {resume(m)}"]
    for cle, mot in (("ajoutes", "ajouté"), ("modifies", "modifié"), ("supprimes", "supprimé")):
        lignes += [f"  {mot} : {x['type']} {x['id']} {x['nom']}" for x in m.get(cle, [])]
    if m.get("titre"):
        lignes.append(f"  titre : {m['titre']['avant']} -> {m['titre']['apres']}")
    return lignes
