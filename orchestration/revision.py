"""Révision d'une analyse exportée (aller-retour après l'export, demande du tuteur Thales du 13/12).

Une révision est une nouvelle analyse : même cas que l'origine (scénario, besoin, exigences fournies, modèle
d'entrée S3), plus la version approuvée de l'origine et la demande de l'ingénieur ; elle repart de cette version
(noeuds.revision_de_depart), montre les écarts à la validation (sf3.ecarts) et n'écrit une nouvelle copie Capella et
une nouvelle spécification qu'après un nouvel accord. L'origine et ses fichiers ne sont jamais modifiés.
"""
from __future__ import annotations
import json
import pathlib
from sf3.etat import EtatSRD

PORTEES = ("modele", "redaction")   # modele : agents SA et Exigences ; redaction : prose de la spécification seule
# Spécification précédente transmise à l'agent documentaire : jamais tronquée. Au-delà, elle n'est pas transmise (la
# révision du modèle reste possible, la révision de la rédaction seule est refusée).
LIMITE_SPECIFICATION = 40_000


def _lire_json(chemin: pathlib.Path, quoi: str):
    try:
        return json.loads(chemin.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"révision impossible : {quoi} introuvable ({chemin.name})") from None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(f"révision impossible : {quoi} illisible ({chemin.name} : {e})") from None


def _specification_precedente(dossier: pathlib.Path) -> tuple[str | None, str]:
    """(texte, "") ou (None, raison). Seul le specification.md du dossier de l'analyse d'origine est lu (jamais un
    chemin donné par l'ingénieur ou par le LLM) ; il est transmis entier ou pas du tout."""
    chemin = dossier / "specification.md"
    try:
        if not chemin.resolve().is_relative_to(dossier.resolve()):   # lien symbolique vers l'extérieur
            return None, "specification.md hors du dossier de l'analyse"
        texte = chemin.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None, "specification.md absente du dossier de l'analyse d'origine"
    except (OSError, UnicodeDecodeError):
        return None, "specification.md illisible"
    if not texte.strip():
        return None, "specification.md vide"
    if len(texte) > LIMITE_SPECIFICATION:
        return None, (f"specification.md trop longue pour être transmise à l'agent documentaire "
                      f"({len(texte)} caractères, limite {LIMITE_SPECIFICATION})")
    return texte, ""


def cas_de_revision(meta: dict, dossier_origine: pathlib.Path, run_id: str, demande: str, *,
                    portee: str = "modele") -> dict:
    """meta : paramètres du run d'origine (sorties/reprise/<id>.json) ; dossier_origine : son dossier d'export.
    La version approuvée est incluse dans le cas : la révision ne dépend plus des fichiers de l'origine.
    portee : "modele" (défaut : les agents SA et Exigences appliquent la demande) ou "redaction" (modèle, exigences,
    liens et contraintes strictement inchangés ; seule la prose de la spécification est réécrite). Toute erreur de
    source donne une ValueError lisible."""
    if portee not in PORTEES:
        raise ValueError(f"révision impossible : portée inconnue {portee!r} (attendu : {', '.join(PORTEES)})")
    if not demande.strip():
        raise ValueError("révision impossible : décrivez ce qu'il faut changer")
    if meta.get("en_place"):   # le projet contient déjà la version approuvée : la copie la dupliquerait
        raise ValueError("révision impossible : cette analyse a été importée directement dans votre projet ; "
                         "déposez le projet modifié pour le compléter, ou révisez une analyse exportée en copie")
    approuve_json = dossier_origine / "etat_approuve.json"
    if not approuve_json.is_file():
        raise ValueError("révision impossible : seule une analyse exportée peut être révisée "
                         "(version approuvée etat_approuve.json introuvable)")
    approuve = _lire_json(approuve_json, "version approuvée")
    if not isinstance(approuve, dict):
        raise ValueError("révision impossible : version approuvée illisible (objet JSON attendu)")
    try:   # le modèle d'abord : decisions peut être corrompu (liste de chaînes, chaîne...)
        srd = EtatSRD.model_validate(approuve)
    except ValueError as e:
        raise ValueError(f"révision impossible : version approuvée invalide ({str(e).splitlines()[0]})") from None
    if not srd.decisions or srd.decisions[-1].verdict != "accord":
        raise ValueError("révision impossible : la version enregistrée n'a pas été approuvée")
    if not srd.fonctions:
        raise ValueError("révision impossible : la version approuvée ne contient aucune fonction")
    approuve.pop("journal", None)   # journal de l'origine : sans intérêt pour les agents, souvent long
    if not meta.get("cas"):
        raise ValueError("révision impossible : cas d'origine non enregistré")
    cas = _lire_json(pathlib.Path(meta["cas"]), "cas d'origine")
    if not isinstance(cas, dict) or not cas.get("scenario"):
        raise ValueError("révision impossible : cas d'origine invalide")
    revision = {"depuis": run_id, "demande": demande.strip(), "etat": approuve, "portee": portee}
    texte, raison = _specification_precedente(dossier_origine)
    if texte is not None:
        revision["specification_precedente"] = texte
    elif portee == "redaction":
        raise ValueError(f"révision de la rédaction impossible : {raison} ; demandez plutôt une révision du modèle")
    else:
        revision["specification_note"] = raison
    return {k: v for k, v in cas.items() if k != "revision"} | {"revision": revision}


def _valeur(v) -> str:
    texte = ", ".join(map(str, v)) if isinstance(v, list) else str(v)
    return f"« {texte} »" if texte else "(vide)"


def afficher_modifications(pause: dict) -> list[str]:
    """Lignes de la pause (ligne de commande, proposition.md) : demande de révision et écarts."""
    from sf3.ecarts import resume
    m = pause.get("modifications")
    if not m:
        return []
    lignes = [f"Révision demandée : {pause.get('demande_revision', '')}",
              f"Par rapport à la version approuvée : {resume(m)}"]
    if pause.get("portee") == "redaction":
        lignes.append("Portée : rédaction de la spécification seulement ; modèle, exigences, liens et contraintes "
                      "inchangés (aucun agent du modèle n'est appelé).")
    for cle, mot in (("ajoutes", "ajouté"), ("modifies", "modifié"), ("supprimes", "supprimé")):
        for x in m.get(cle, []):
            lignes.append(f"  {mot} : {x['type']} {x['id']} {x['nom']}")
            lignes += [f"      {d['champ']} : {_valeur(d['avant'])} -> {_valeur(d['apres'])}"
                       for d in x.get("details", [])]
    if m.get("titre"):
        lignes.append(f"  titre : {m['titre']['avant']} -> {m['titre']['apres']}")
    return lignes
