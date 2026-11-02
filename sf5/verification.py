"""SF5, étape 3 de la roadmap : vérifie qu'une copie Capella exportée peut se rouvrir dans Capella.

Contrôles faits sans Capella (automatiques, en CI) sur les fichiers de la copie :
1. chaque fichier .capella, .aird et .afm est un XML bien formé ;
2. chaque préfixe utilisé (balises, xsi:type) est déclaré, sinon Capella ne sait pas lire l'élément ;
3. chaque référence interne « #id » du .capella pointe vers un élément qui existe ;
4. le .aird déclare bien le .capella et le .afm comme ressources sémantiques, et le dossier a un .project
   de nature Capella (sans lui, Capella ne peut pas importer le dossier comme projet) ;
5. le .afm déclare les viewpoints Exigences si la copie contient des exigences ;
6. le .aird ne référence que des plugins du Capella public (org.polarsys, org.eclipse), et chaque vue
   de selectedViews existe ;
7. aucun élément OA, LA ou PA n'a été ajouté par rapport au modèle d'origine (périmètre SA) ;
8. capellambse rouvre la copie ;
9. les diagrammes écrits par Agentic MBSE (essai CAPELLA_DIAGRAMMES, sf5.diagrammes_capella) sont cohérents :
   descripteur vers un diagramme existant, identifiants uniques, notation GMF et arêtes vers des éléments
   existants, cibles présentes dans le .capella, diagrammes relus et dessinés par capellambse.
La réouverture dans l'application Capella reste à faire à la main : voir docs/verification_capella.md.

Usage : python -m sf5.verification chemin/copie.aird [--origine cas/modeles/vide/empty.aird]
"""
from __future__ import annotations
import argparse
import pathlib
import re
from urllib.parse import unquote
import xml.etree.ElementTree as ET

VIEWPOINTS_EXIGENCES = ("org.polarsys.kitalpha.vp.requirements", "org.polarsys.capella.vp.requirements")
_PREFIXE_TYPE = re.compile(r'xsi:type="([^":]+):')
_BALISE = re.compile(r"<([A-Za-z_][\w.\-]*):[A-Za-z_]")
_DECLARATION = re.compile(r'xmlns:([\w.\-]+)="')
_REFERENCES = re.compile(r'="((?:#[^"\s]+\s*)+)"')
_ID = re.compile(r'\bid="([^"]+)"')
_PLUGIN = re.compile(r'platform:/plugin/([^/"]+)/')
PLUGINS_PUBLICS = ("org.polarsys.", "org.eclipse.")
_COUCHE = re.compile(r'xsi:type="org\.polarsys\.capella\.core\.data\.(oa|la|pa):')   # hors SA


def _fichiers(aird: pathlib.Path) -> dict[str, pathlib.Path]:
    return {ext: aird.with_suffix(ext) for ext in (".aird", ".capella", ".afm")}


def elements_la_pa(capella: pathlib.Path) -> int:
    return len(_COUCHE.findall(capella.read_text(encoding="utf-8")))


def verifier(aird: str | pathlib.Path, origine: str | pathlib.Path | None = None) -> list[str]:
    """Liste des problèmes qui empêcheraient la réouverture dans Capella (vide si tout va bien)."""
    aird = pathlib.Path(aird)
    fichiers = _fichiers(aird)
    problemes = [f"fichier absent : {p.name}" for p in fichiers.values() if not p.is_file()]
    if problemes:
        return problemes
    textes = {ext: p.read_text(encoding="utf-8") for ext, p in fichiers.items()}
    for ext, texte in textes.items():
        try:
            ET.fromstring(texte.encode("utf-8"))
        except ET.ParseError as e:
            problemes.append(f"{fichiers[ext].name} : XML mal formé ({e})")
    if problemes:
        return problemes

    for ext, texte in textes.items():
        declares = set(_DECLARATION.findall(texte)) | {"xmi", "xsi", "xml"}
        utilises = set(_PREFIXE_TYPE.findall(texte)) | set(_BALISE.findall(texte))
        problemes += [f"{fichiers[ext].name} : préfixe « {p} » utilisé sans déclaration xmlns"
                      for p in sorted(utilises - declares)]

    capella = textes[".capella"]
    ids = set(_ID.findall(capella))
    orphelines = sorted({t[1:] for refs in _REFERENCES.findall(capella) for t in refs.split()} - ids)
    problemes += [f"{fichiers['.capella'].name} : référence vers un élément inexistant #{r}" for r in orphelines]

    # noms encodés en URL par Capella (« In-Flight%20Entertainment%20System.capella »)
    ressources = {unquote(r) for r in re.findall(r"<semanticResources>([^<]+)</semanticResources>", textes[".aird"])}
    problemes += [f"{aird.name} : ressource sémantique {p.name} non déclarée"
                  for p in (fichiers[".capella"], fichiers[".afm"]) if p.name not in ressources]

    problemes += [f"{aird.name} : plugin {p} absent du Capella public (« Some extensions are missing »)"
                  for p in sorted(set(_PLUGIN.findall(textes[".aird"]))) if not p.startswith(PLUGINS_PUBLICS)]

    vues = set(re.findall(r'<ownedViews\b[^>]*\buid="([^"]+)"', textes[".aird"]))
    choisies = re.search(r'selectedViews="([^"]*)"', textes[".aird"])
    problemes += [f"{aird.name} : vue sélectionnée {u} inexistante (la migration Capella échoue : Value 'null')"
                  for u in (choisies.group(1).split() if choisies else []) if u not in vues]

    projet = aird.parent / ".project"
    if not projet.is_file():
        problemes.append(f"{aird.parent.name} : pas de fichier .project, import dans Capella impossible")
    elif "org.polarsys.capella.project.nature" not in projet.read_text(encoding="utf-8"):
        problemes.append(f"{aird.parent.name}/.project : nature Capella absente")

    if "Requirements:" in capella:
        problemes += [f"{fichiers['.afm'].name} : viewpoint {vp} non déclaré alors que la copie contient des exigences"
                      for vp in VIEWPOINTS_EXIGENCES if vp not in textes[".afm"]]

    if origine is not None:
        avant = elements_la_pa(pathlib.Path(origine).with_suffix(".capella"))
        apres = elements_la_pa(fichiers[".capella"])
        if apres != avant:
            problemes.append(f"éléments OA, LA ou PA : {avant} dans le modèle d'origine, {apres} dans la copie "
                             "(le projet se limite à la SA)")

    try:
        import capellambse
        capellambse.MelodyModel(str(aird))
    except Exception as e:   # tout échec de relecture est un obstacle à la réouverture
        problemes.append(f"capellambse ne rouvre pas la copie : {type(e).__name__}: {e}")
        return problemes
    from sf5.diagrammes_capella import controler
    return problemes + controler(aird)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("aird", help="fichier .aird de la copie exportée")
    p.add_argument("--origine", help="fichier .aird du modèle d'origine (contrôle : aucun élément OA, LA ou PA ajouté)")
    a = p.parse_args()
    problemes = verifier(a.aird, a.origine)
    for pb in problemes:
        print(f"[!!] {pb}")
    if problemes:
        raise SystemExit(f"{len(problemes)} problème(s) : la copie risque de ne pas se rouvrir dans Capella")
    print("[OK] copie Capella cohérente : XML, préfixes, références, ressources, viewpoints, relecture capellambse, "
          "diagrammes")


if __name__ == "__main__":
    main()
