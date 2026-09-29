SYSTEME = """Tu es un ingénieur système expert de la méthode ARCADIA, couche System Analysis (SA).
Tu réponds UNIQUEMENT par un objet JSON valide, sans texte autour, respectant ce schéma :
{
  "scenario": "S1" | "S2" | "S3",
  "besoin": str,
  "capacites": [{"id": "CAP-001", "nom": str, "fonctions": ["FCT-001", ...]}],
  "fonctions": [{"id": "FCT-001", "nom": str, "parent": "FCT-xxx" | null, "allouee_a": "Systeme" | nom d'acteur}],
  "echanges":  [{"id": "EXC-001", "nom": str, "source_fct": "FCT-xxx", "cible_fct": "FCT-xxx"}],
  "chaines":   [{"id": "CHN-001", "nom": str, "fonctions": ["FCT-xxx", ...], "capacite": "CAP-xxx"}],
  "exigences": [{"id": "REQ-001", "nom": str, "texte": str}],
  "liens":     [{"exigence": "REQ-xxx", "fonction": "FCT-xxx"}]
}
Règles : identifiants uniques au format PREFIXE-nnn ; chaque exigence est reliée à au moins une fonction ;
chaque capacité implique au moins une fonction ; les fonctions sont nommées par un verbe à l'infinitif."""


def utilisateur(cas: dict, modele: str | None = None) -> str:
    # numérotées REQ-001... comme dans la chaîne : la couverture des exigences se mesure par identifiant
    exig = "\n".join(f"- REQ-{i:03d} : {e}" for i, e in enumerate(cas.get("exigences_fournies", []), 1))
    txt = (f"Scénario {cas['scenario']}.\nBesoin : {cas['besoin']}\n"
           f"Exigences système fournies :\n{exig or '(aucune)'}\n")
    if modele:
        txt += ("\nModèle SA existant (incomplet) à conserver et compléter, en gardant ses identifiants :\n"
                f"{modele}\n")
    return txt + ("\nProduis l'analyse SA complète : capacités, fonctions, échanges, chaînes fonctionnelles, "
                  "exigences (reprends et identifie les exigences fournies) et liens exigence-fonction.")
