"""Schéma de l'état partagé (slide 7). Les agents proposent, SF3 contrôle, SF4 valide."""
from __future__ import annotations
from enum import Enum
from typing import Literal
from pydantic import BaseModel, Field

ID_PATTERN = r"^(CAP|FCT|EXC|CHN|REQ)-\d{3,}$"


class Scenario(str, Enum):
    S1 = "S1"  # consigne seule
    S2 = "S2"  # exigences seules
    S3 = "S3"  # modèle SA seul


class Element(BaseModel):
    id: str = Field(pattern=ID_PATTERN)
    nom: str = Field(min_length=1)
    source: str = "agent"          # agent qui a produit l'élément, ou "import"
    uuid_capella: str | None = None  # renseigné si l'élément existe déjà dans le modèle


class Capacite(Element):
    fonctions: list[str] = []      # IDs FCT impliqués


class Fonction(Element):
    parent: str | None = None       # ID FCT parent (décomposition)
    allouee_a: str = "Systeme"      # "Systeme" ou nom de l'acteur


class Echange(Element):
    source_fct: str
    cible_fct: str


class Chaine(Element):
    fonctions: list[str] = []       # IDs FCT dans l'ordre du parcours
    capacite: str | None = None     # ID CAP illustrée


class Exigence(Element):
    texte: str = Field(min_length=1)
    # non fonctionnelle (sûreté, fiabilité, taux de panne, environnement...) : écrite comme Constraint Capella,
    # allouée par "contraintes" ; fonctionnelle : requirement relié à ses fonctions sources par "liens"
    nature: Literal["fonctionnelle", "non_fonctionnelle"] = "fonctionnelle"


class Lien(BaseModel):
    exigence: str
    fonction: str


class Contrainte(BaseModel):
    """Allocation d'une exigence non fonctionnelle (Constraint Capella) à un élément contraint."""
    exigence: str
    element: str                    # "Systeme" ou ID CAP, FCT ou CHN


class Decision(BaseModel):
    iteration: int
    verdict: Literal["accord", "refus"]
    commentaire: str = ""


class EtatSRD(BaseModel):
    scenario: Scenario
    besoin: str = ""
    capacites: list[Capacite] = []
    fonctions: list[Fonction] = []
    echanges: list[Echange] = []
    chaines: list[Chaine] = []
    exigences: list[Exigence] = []
    liens: list[Lien] = []
    contraintes: list[Contrainte] = []
    decisions: list[Decision] = []
    journal: list[str] = []
    iteration: int = 0
