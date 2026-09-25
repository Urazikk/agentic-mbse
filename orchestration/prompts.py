"""Prompts des agents SA et Exigences (SF2). Les agents répondent en JSON, jamais en XML Capella."""
from __future__ import annotations
import json

SYSTEME_SA = """Tu es l'agent SA, ingénieur système expert de la méthode ARCADIA, couche System Analysis.
Tu réponds UNIQUEMENT par un objet JSON valide, sans texte autour, respectant ce schéma :
{
  "capacites": [{"id": "CAP-001", "nom": str, "fonctions": ["FCT-001", ...]}],
  "fonctions": [{"id": "FCT-001", "nom": str, "parent": "FCT-xxx" | null, "allouee_a": "Systeme" | nom d'acteur}],
  "echanges":  [{"id": "EXC-001", "nom": str, "source_fct": "FCT-xxx", "cible_fct": "FCT-xxx"}],
  "chaines":   [{"id": "CHN-001", "nom": str, "fonctions": ["FCT-xxx", ...], "capacite": "CAP-xxx"}]
}
Règles : identifiants uniques au format PREFIXE-nnn avec trois chiffres (FCT-001, jamais FCT-1) ;
les références (fonctions d'une capacité ou d'une chaîne, source_fct, cible_fct, parent) utilisent les
identifiants, jamais les noms ; chaque capacité implique au moins une fonction ; les fonctions sont
nommées par un verbe à l'infinitif ; allouee_a vaut exactement "Systeme" ou le nom d'un acteur ;
ne produis ni LA ni PA ; n'écris rien en dehors de l'objet JSON."""

SYSTEME_EXIGENCES = """Tu es l'agent Exigences, ingénieur système expert de la méthode ARCADIA.
À partir des exigences fournies et du modèle SA, tu identifies chaque exigence système et tu la relies
à ses fonctions sources. Tu réponds UNIQUEMENT par un objet JSON valide, sans texte autour :
{
  "exigences": [{"id": "REQ-001", "nom": str, "texte": str}],
  "liens":     [{"exigence": "REQ-xxx", "fonction": "FCT-xxx"}]
}
Règles : reprends le texte et l'identifiant (REQ-nnn) de chaque exigence fournie, sans en fusionner ; si aucune n'est fournie, rédige les exigences système
à partir des fonctions du modèle SA (« Le système doit ... ») ; chaque exigence est reliée à au moins une
fonction existante du modèle SA ; n'invente pas d'identifiant de fonction ; les liens vont dans la liste
"liens", pas à l'intérieur des exigences ; identifiants à trois chiffres (REQ-001) ; rien en dehors du JSON."""

CONSIGNE_S1 = """Aucune exigence ni modèle n'est fourni : déduis du seul besoin les capacités attendues
du système, puis les fonctions, échanges et chaînes qui les réalisent. Distingue les fonctions du système
de celles des acteurs externes (utilisateurs, systèmes voisins)."""

CONSIGNE_S3 = """Modèle SA existant (issu de Capella) à COMPLÉTER. Règles impératives :
- conserve tous ses éléments avec leurs identifiants et leurs noms, n'en supprime aucun ;
- ajoute les fonctions, échanges et chaînes manquants avec de nouveaux identifiants (numéros supérieurs
  aux existants) ;
- complète les capacités sans fonction et les chaînes de moins de 2 fonctions."""


def _exigences(cas: dict) -> str:
    """Exigences fournies numérotées REQ-001... : l'agent Exigences garde ces identifiants (traçabilité)."""
    return "\n".join(f"- REQ-{i:03d} : {e}" for i, e in enumerate(cas.get("exigences_fournies", []), 1)) \
        or "(aucune)"


def _retour(retour: str) -> str:
    return f"\n\nCorrections demandées sur la proposition précédente :\n{retour}" if retour else ""


def utilisateur_sa(cas: dict, retour: str = "", precedent: dict | None = None,
                   existant: dict | None = None) -> str:
    txt = (f"Scénario {cas.get('scenario', 'S2')}.\nBesoin : {cas.get('besoin', '')}\n"
           f"Exigences système fournies :\n{_exigences(cas)}\n")
    if cas.get("scenario") == "S1":
        txt += f"\n{CONSIGNE_S1}\n"
    if existant and not precedent:
        txt += f"\n{CONSIGNE_S3}\n" + json.dumps(existant, ensure_ascii=False)
    elif existant:
        txt += f"\n{CONSIGNE_S3}\n(le modèle existant est inclus dans la proposition précédente)"
    if precedent:
        txt += "\nProposition précédente :\n" + json.dumps(precedent, ensure_ascii=False)
    return txt + _retour(retour) + ("\n\nProduis le modèle SA : capacités, fonctions, "
                                    "échanges fonctionnels et chaînes fonctionnelles.")


def utilisateur_exigences(cas: dict, sortie_sa: str, retour: str = "", precedent: dict | None = None) -> str:
    txt = f"Exigences système fournies :\n{_exigences(cas)}\n\nModèle SA proposé :\n{sortie_sa}\n"
    if precedent:
        txt += "\nProposition précédente :\n" + json.dumps(precedent, ensure_ascii=False)
    return txt + _retour(retour) + "\n\nProduis les exigences identifiées et les liens exigence-fonction."
