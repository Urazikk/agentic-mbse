"""Prompts des agents SA et Exigences (SF2). Les agents répondent en JSON, jamais en XML Capella."""
from __future__ import annotations
import json
from sf3.reparation import charger_json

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
  "exigences":   [{"id": "REQ-001", "nom": str, "texte": str, "nature": "fonctionnelle" | "non_fonctionnelle"}],
  "liens":       [{"exigence": "REQ-xxx", "fonction": "FCT-xxx"}],
  "contraintes": [{"exigence": "REQ-xxx", "element": "Systeme" | "CAP-xxx" | "FCT-xxx" | "CHN-xxx"}]
}
Règles : reprends le texte et l'identifiant (REQ-nnn) de CHAQUE exigence fournie, sans en fusionner ni en
omettre ; si aucune n'est fournie, rédige les exigences système à partir des fonctions du modèle SA
(« Le système doit ... ») ; chaque exigence fonctionnelle est reliée à au moins une fonction ; n'utilise que les
identifiants du catalogue des fonctions, n'en invente pas ; les liens vont dans la liste "liens", pas à
l'intérieur des exigences ; identifiants à trois chiffres (REQ-001) ; rien en dehors du JSON.
Méthode pour relier une exigence à ses fonctions sources :
1. repère ce que l'exigence impose : une action, un résultat, une performance, une surveillance ;
2. choisis la ou les fonctions DU SYSTÈME qui réalisent cette action ou produisent ce résultat ; une exigence
   de précision, de délai ou de qualité se relie à la fonction dont elle contraint le résultat ; une exigence
   de sûreté ou de panne se relie à la fonction qui détecte ou réagit ;
3. ne relie jamais une exigence système à une fonction d'acteur ; une exigence d'interface (informations
   échangées avec un acteur) se relie aux fonctions du Système qui produisent ou utilisent ces informations ;
4. si une fonction est décomposée, relie la sous-fonction la plus précise qui convient ;
5. une à trois fonctions par exigence : ne relie pas « par précaution » une fonction seulement voisine.
Exigences non fonctionnelles (contraintes Capella) :
- "nature": "non_fonctionnelle" pour une qualité globale qui ne décrit aucune action du système : sûreté de
  fonctionnement, fiabilité, taux de panne, disponibilité, sécurité, maintenabilité, environnement, masse,
  réglementation ; toute autre exigence (action, précision ou délai d'un résultat) est "fonctionnelle" ;
- une exigence non fonctionnelle n'a pas de lien : alloue-la dans "contraintes" à l'élément qu'elle contraint,
  "Systeme" si elle vaut pour tout le système, sinon la capacité, la chaîne ou la fonction concernée."""

CONSIGNE_S1 = """Aucune exigence ni modèle n'est fourni : déduis du seul besoin les capacités attendues
du système, puis les fonctions, échanges et chaînes qui les réalisent. Distingue les fonctions du système
de celles des acteurs externes (utilisateurs, systèmes voisins)."""

CONSIGNE_NIVEAUX = """Organise les fonctions du Système en deux niveaux :
- 4 à 10 fonctions principales (parent null), chacune couvrant un ensemble cohérent du besoin (par exemple
  se localiser, acquérir des données, les analyser, surveiller le système, échanger avec l'opérateur) ;
- des sous-fonctions (parent = identifiant de leur fonction principale) quand une exigence vise un détail.
Chaque exigence fournie doit être réalisée par au moins une fonction du Système. Les interactions avec
l'extérieur sont des fonctions des acteurs, reliées au Système par des échanges.
Règle ARCADIA : ne crée pas de fonction « Échanger ... » (refusée par les contrôles). Une information
échangée avec un acteur est un échange fonctionnel (liste "echanges") entre une fonction de l'acteur et la
fonction du Système qui produit ou utilise cette information.
Un échange relie deux fonctions sans sous-fonction (feuilles) : jamais une fonction principale décomposée."""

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
    if not existant:   # S1 et S2 : la SA est à construire ; en S3 on garde la structure du modèle existant
        txt += f"\n{CONSIGNE_NIVEAUX}\n"
    if existant and not precedent:
        txt += f"\n{CONSIGNE_S3}\n" + json.dumps(existant, ensure_ascii=False)
    elif existant:
        txt += f"\n{CONSIGNE_S3}\n(le modèle existant est inclus dans la proposition précédente)"
    if precedent:
        txt += "\nProposition précédente :\n" + json.dumps(precedent, ensure_ascii=False)
    return txt + _retour(retour) + ("\n\nProduis le modèle SA : capacités, fonctions, "
                                    "échanges fonctionnels et chaînes fonctionnelles.")


def catalogue_fonctions(sortie_sa: str) -> str:
    """Fonctions de la SA proposée, séparées Système / acteurs, pour choisir les fonctions sources.
    Vide si la sortie SA n'est pas un JSON lisible (le modèle brut reste fourni)."""
    try:
        d, _ = charger_json(sortie_sa)
        fonctions = [f for f in d.get("fonctions", []) if isinstance(f, dict)]
    except (json.JSONDecodeError, AttributeError):
        return ""
    def ligne(f: dict) -> str:
        parent = f" (sous-fonction de {f['parent']})" if f.get("parent") else ""
        return f"- {f.get('id')} : {f.get('nom')}{parent}"
    systeme = [ligne(f) for f in fonctions if str(f.get("allouee_a", "")).lower() in ("systeme", "système", "system")]
    acteurs = [ligne(f) + f" [{f.get('allouee_a')}]" for f in fonctions
               if str(f.get("allouee_a", "")).lower() not in ("systeme", "système", "system")]
    return ("Catalogue des fonctions du Système (fonctions sources possibles) :\n" + "\n".join(systeme or ["(aucune)"])
            + "\n\nFonctions des acteurs (à ne pas relier) :\n" + "\n".join(acteurs or ["(aucune)"]) + "\n\n")


def utilisateur_exigences(cas: dict, sortie_sa: str, retour: str = "", precedent: dict | None = None) -> str:
    txt = (f"Exigences système fournies :\n{_exigences(cas)}\n\n{catalogue_fonctions(sortie_sa)}"
           f"Modèle SA proposé :\n{sortie_sa}\n")
    if precedent:
        txt += "\nProposition précédente :\n" + json.dumps(precedent, ensure_ascii=False)
    return txt + _retour(retour) + "\n\nProduis les exigences identifiées, les liens exigence-fonction et les contraintes."
