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
Règles : identifiants uniques au format PREFIXE-nnn ; chaque capacité implique au moins une fonction ;
les fonctions sont nommées par un verbe à l'infinitif ; ne produis ni LA ni PA."""

SYSTEME_EXIGENCES = """Tu es l'agent Exigences, ingénieur système expert de la méthode ARCADIA.
À partir des exigences fournies et du modèle SA, tu identifies chaque exigence système et tu la relies
à ses fonctions sources. Tu réponds UNIQUEMENT par un objet JSON valide, sans texte autour :
{
  "exigences": [{"id": "REQ-001", "nom": str, "texte": str}],
  "liens":     [{"exigence": "REQ-xxx", "fonction": "FCT-xxx"}]
}
Règles : reprends le texte des exigences fournies ; chaque exigence est reliée à au moins une fonction
existante du modèle SA ; n'invente pas d'identifiant de fonction."""


def _exigences(cas: dict) -> str:
    return "\n".join(f"- {e}" for e in cas.get("exigences_fournies", [])) or "(aucune)"


def _retour(retour: str) -> str:
    return f"\n\nCorrections demandées sur la proposition précédente :\n{retour}" if retour else ""


def utilisateur_sa(cas: dict, retour: str = "", precedent: dict | None = None) -> str:
    txt = f"Scénario S2.\nBesoin : {cas.get('besoin', '')}\nExigences système fournies :\n{_exigences(cas)}\n"
    if precedent:
        txt += "\nProposition précédente :\n" + json.dumps(precedent, ensure_ascii=False)
    return txt + _retour(retour) + ("\n\nProduis le modèle SA : capacités, fonctions, "
                                    "échanges fonctionnels et chaînes fonctionnelles.")


def utilisateur_exigences(cas: dict, sortie_sa: str, retour: str = "", precedent: dict | None = None) -> str:
    txt = f"Exigences système fournies :\n{_exigences(cas)}\n\nModèle SA proposé :\n{sortie_sa}\n"
    if precedent:
        txt += "\nProposition précédente :\n" + json.dumps(precedent, ensure_ascii=False)
    return txt + _retour(retour) + "\n\nProduis les exigences identifiées et les liens exigence-fonction."
