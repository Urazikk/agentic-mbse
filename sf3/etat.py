"""Schéma de l'état partagé (slide 7). Les agents proposent, SF3 contrôle, SF4 valide."""
from __future__ import annotations
from enum import Enum
from typing import Literal
from pydantic import BaseModel, Field

ID_PATTERN = r"^(CAP|FCT|EXC|CHN|REQ|CTR)-\d{3,}$"
SYSTEME = "Systeme"   # cible d'une contrainte allouée au système lui-même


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
    echanges: list[str] = []        # IDs EXC parcourus, dans l'ordre (chacun relie deux fonctions de la chaîne)
    capacite: str | None = None     # ID CAP illustrée


class Exigence(Element):
    texte: str = Field(min_length=1)


class Contrainte(Element):
    """Exigence non fonctionnelle (sûreté, performance, taux de panne...) : une « Constraint » Capella,
    allouée au système, à des capacités, des chaînes ou des fonctions (cadrage du tuteur Thales, 28/09)."""
    texte: str = Field(min_length=1)
    origine: str | None = None      # ID REQ de l'exigence fournie dont elle vient (S2), sinon None
    elements: list[str] = []        # "Systeme" ou IDs CAP, CHN, FCT contraints


class Lien(BaseModel):
    exigence: str
    fonction: str


class Decision(BaseModel):
    iteration: int
    verdict: Literal["accord", "refus"]
    commentaire: str = ""


class EtatSRD(BaseModel):
    scenario: Scenario
    besoin: str = ""
    titre: str = ""                 # idée principale du système en quelques mots (agent SA) : nom du projet Capella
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
