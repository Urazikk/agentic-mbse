"""SF5 : agent documentaire, production de la Spécification Système (sujet : « un agent documentaire pour la
production automatique de la Spécification Système »).

Partage du travail, comme pour le modèle Capella (le LLM ne touche jamais au contenu qui engage) :
- le LLM rédige la prose : introduction, contexte et acteurs, description de chaque capacité ;
- le code écrit tout ce qui doit être exact : exigences mot pour mot, fonctions, échanges, chaînes, contraintes,
  matrice de traçabilité, anomalies acceptées.
L'agent travaille sur l'état approuvé par l'ingénieur, après l'export. Un paragraphe qui cite un identifiant
inexistant est écarté ; sans rédaction utilisable (LLM indisponible, JSON illisible), le document garde les
mêmes sections exactes avec des textes génériques : la spécification est toujours produite.
"""
from __future__ import annotations
import datetime
import json
import pathlib
import re
from sf3.etat import EtatSRD

ID = re.compile(r"\b(?:CAP|FCT|EXC|CHN|REQ|CTR)-\d{3,}\b")
LONGUEUR_MAX = 2500   # caractères par paragraphe rédigé : au-delà, le LLM s'égare
# Caractères interdits en XML 1.0 : python-docx lève ValueError dessus, et la spécification Word n'était pas écrite.
# Ils peuvent venir d'un document déposé (texte extrait d'un PDF) ou du LLM ; le Markdown les garde.
INTERDITS_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _xml(texte: str) -> str:
    return INTERDITS_XML.sub("", texte)


def entree_llm(srd: EtatSRD) -> dict:
    """Ce que l'agent documentaire reçoit : l'état approuvé, sans uuid ni journal (inutiles à la rédaction)."""
    return {
        "besoin": srd.besoin, "titre": srd.titre,
        "acteurs": sorted({f.allouee_a for f in srd.fonctions} - {"Systeme"}),
        "capacites": [{"id": c.id, "nom": c.nom, "fonctions": c.fonctions} for c in srd.capacites],
        "fonctions": [{"id": f.id, "nom": f.nom, "parent": f.parent, "allouee_a": f.allouee_a} for f in srd.fonctions],
        "echanges": [{"id": x.id, "nom": x.nom, "source": x.source_fct, "cible": x.cible_fct} for x in srd.echanges],
        "chaines": [{"id": c.id, "nom": c.nom, "capacite": c.capacite, "fonctions": c.fonctions}
                    for c in srd.chaines],
        "exigences": [{"id": r.id, "texte": r.texte} for r in srd.exigences],
        "contraintes": [{"id": c.id, "texte": c.texte} for c in srd.contraintes],
    }


def valider_redaction(brut: object, srd: EtatSRD) -> tuple[dict, list[str]]:
    """Garde les paragraphes utilisables de la réponse du LLM. Écarté (noté) : paragraphe vide, trop long, ou qui
    cite un identifiant absent de l'état approuvé (le document ne doit rien affirmer que le modèle ne contient
    pas). Renvoie {"introduction": str, "contexte": str, "capacites": {CAP: str}} et les notes."""
    connus = {e.id for groupe in (srd.capacites, srd.fonctions, srd.echanges, srd.chaines, srd.exigences,
                                  srd.contraintes) for e in groupe}
    d = brut if isinstance(brut, dict) else {}
    notes: list[str] = []

    def garder(texte: object, ou: str) -> str:
        if not isinstance(texte, str) or not texte.strip():
            return ""
        texte = texte.strip()
        inconnus = sorted(set(ID.findall(texte)) - connus)
        if inconnus:
            notes.append(f"{ou} écarté : identifiant(s) inexistant(s) {', '.join(inconnus)}")
            return ""
        if len(texte) > LONGUEUR_MAX:
            notes.append(f"{ou} écarté : trop long ({len(texte)} caractères)")
            return ""
        return texte

    capacites = {}
    for c in d.get("capacites") or []:
        if (isinstance(c, dict) and c.get("id") in {x.id for x in srd.capacites}
                and (texte := garder(c.get("description"), f"description de {c['id']}"))):
            capacites[c["id"]] = texte
    return {"introduction": garder(d.get("introduction"), "introduction"),
            "contexte": garder(d.get("contexte"), "contexte"), "capacites": capacites}, notes


def _cellule(texte: str) -> str:
    return " ".join(str(texte).split()).replace("|", "/")


def blocs(srd: EtatSRD, anomalies: list[dict] | None = None, redaction: dict | None = None,
          redacteur: str = "", images: list[tuple] | None = None) -> list[tuple]:
    """Contenu de la Spécification Système, indépendant du format : ("titre", niveau, texte), ("para", texte),
    ("note", texte), ("citation", texte), ("puce", texte), ("tableau", entetes, lignes), ("image", lien du SVG
    pour le Markdown, chemin du PNG pour le Word ou None, légende). « **x** » met x en gras.
    redaction : paragraphes validés de l'agent documentaire (None : textes génériques). anomalies : rapport SF3 au
    moment de l'accord, gardé en annexe. images : vues produites à l'export (sf5.images), (lien, png, légende)."""
    r = redaction or {"introduction": "", "contexte": "", "capacites": {}}
    nom = {e.id: e.nom for groupe in (srd.capacites, srd.fonctions, srd.echanges, srd.chaines) for e in groupe}
    titre = srd.titre or (srd.capacites[0].nom if srd.capacites else "Système")
    acteurs = sorted({f.allouee_a for f in srd.fonctions} - {"Systeme"})
    def chaine(ch) -> tuple:
        return "puce", f"Chaîne fonctionnelle **{ch.id} {ch.nom}** : " + " → ".join(nom.get(f, f) for f in ch.fonctions)

    redige = ("note", "Rédigé par l'agent documentaire" + (f" ({redacteur})" if redacteur else "") + " : à relire.")
    B: list[tuple] = [
        ("titre", 1, f"Spécification Système : {titre}"),
        ("para", f"Document produit par Agentic MBSE le {datetime.date.today():%d/%m/%Y}, à partir du modèle SA "
                 f"approuvé par l'ingénieur (scénario {srd.scenario.value}). Les sections 3 à 7 sont tirées du modèle "
                 "mot pour mot ; les textes marqués comme rédigés sont à relire.")]

    B.append(("titre", 2, "1. Introduction"))
    if r["introduction"]:
        B += [("para", r["introduction"]), redige]
    else:
        B.append(("para", f"Ce document spécifie le système « {titre} » au niveau System Analysis (méthode ARCADIA) : "
                          "ses capacités, ses fonctions et les exigences qui s'y rattachent."))
    if srd.besoin:
        B += [("para", "**Besoin exprimé :**"), ("citation", _cellule(srd.besoin))]

    B.append(("titre", 2, "2. Contexte et acteurs"))
    if r["contexte"]:
        B += [("para", r["contexte"]), redige]
    B.append(("tableau", ["Acteur", "Fonctions allouées"],
              [[a, ", ".join(f.nom for f in srd.fonctions if f.allouee_a == a)] for a in acteurs]
              or [["(aucun acteur)", ""]]))

    B.append(("titre", 2, "3. Capacités du système"))
    for c in srd.capacites:
        B.append(("titre", 3, f"{c.id} {c.nom}"))
        if c.id in r["capacites"]:
            B += [("para", r["capacites"][c.id]), redige]
        B.append(("para", "Fonctions impliquées : "
                          + (", ".join(f"{f} {nom.get(f, '?')}" for f in c.fonctions) or "aucune")))
        B += [chaine(ch) for ch in srd.chaines if ch.capacite == c.id]
    B += [chaine(ch) for ch in srd.chaines if ch.capacite not in {c.id for c in srd.capacites}]

    B += [("titre", 2, "4. Architecture fonctionnelle"), ("titre", 3, "4.1 Fonctions"),
          ("tableau", ["Fonction", "Nom", "Fonction mère", "Allouée à"],
           [[f.id, f.nom, f"{f.parent} {nom.get(f.parent, '?')}" if f.parent else "-",
             "Système" if f.allouee_a == "Systeme" else f.allouee_a] for f in srd.fonctions]),
          ("titre", 3, "4.2 Échanges fonctionnels")]
    if srd.echanges:
        B.append(("tableau", ["Échange", "Nom", "De", "Vers"],
                  [[x.id, x.nom, nom.get(x.source_fct, x.source_fct), nom.get(x.cible_fct, x.cible_fct)]
                   for x in srd.echanges]))
    else:
        B.append(("para", "Aucun échange fonctionnel."))
    if images:
        B += [("titre", 3, "4.3 Vues de l'architecture"),
              ("para", "Vues dessinées à partir du modèle approuvé : le Système et les acteurs, leurs fonctions "
                       "feuilles et les échanges (ports de sortie pleins, d'entrée vides), puis chaque chaîne "
                       "fonctionnelle.")]
        B += [("image", lien, png, legende) for lien, png, legende in images]

    B += [("titre", 2, "5. Exigences système"),
          ("tableau", ["Exigence", "Texte", "Fonctions sources"],
           [[f"**{e.id}**", e.texte, ", ".join(f"{l.fonction} {nom.get(l.fonction, '?')}" for l in srd.liens
                                               if l.exigence == e.id) or "aucune"] for e in srd.exigences])]

    B.append(("titre", 2, "6. Exigences non fonctionnelles (contraintes)"))
    if srd.contraintes:
        B.append(("tableau", ["Contrainte", "Texte", "Origine", "Éléments contraints"],
                  [[f"**{ct.id}**", ct.texte, ct.origine or "-",
                    ", ".join("Système" if el == "Systeme" else f"{el} {nom.get(el, '?')}" for el in ct.elements)]
                   for ct in srd.contraintes]))
    else:
        B.append(("para", "Aucune."))

    sans = [e.id for e in srd.exigences if not any(l.exigence == e.id for l in srd.liens)]
    B += [("titre", 2, "7. Matrice de traçabilité"), ("para", "Fonctions du Système et exigences qui s'y rattachent."),
          ("tableau", ["Fonction", "Exigences"],
           [[f"{f.id} {f.nom}", ", ".join(sorted({l.exigence for l in srd.liens if l.fonction == f.id})) or "-"]
            for f in srd.fonctions if f.allouee_a == "Systeme"]),
          ("para", f"Exigences sans fonction source : {', '.join(sans) or 'aucune'}.")]

    if anomalies is not None:
        B.append(("titre", 2, "Annexe : anomalies acceptées à la validation"))
        noms = nom | {e.id: e.nom for e in srd.exigences} | {c.id: c.nom for c in srd.contraintes}
        B += [("puce", f"[{a['code']}] {a['element']} {noms.get(a['element'], '')}".rstrip() + f" : {a['message']}"
               + (" (déjà dans le modèle d'entrée)" if a.get("preexistante") else "")) for a in anomalies] \
            or [("para", "Aucune : la proposition validée ne portait aucune anomalie SF3.")]
    return B


def markdown(contenu: list[tuple]) -> str:
    L: list[str] = []
    for i, b in enumerate(contenu):
        if b[0] == "titre":
            L += ["#" * b[1] + " " + b[2], ""]
        elif b[0] == "para":
            L += [b[1], ""]
        elif b[0] == "note":
            L += [f"*{b[1]}*", ""]
        elif b[0] == "citation":
            L += [f"> {b[1]}", ""]
        elif b[0] == "puce":
            L.append(f"- {b[1]}")
            if i + 1 == len(contenu) or contenu[i + 1][0] != "puce":
                L.append("")
        elif b[0] == "image":
            L += [f"![{b[3]}]({b[1]})", "", f"*{b[3]}*", ""]
        elif b[0] == "tableau":
            L += ["| " + " | ".join(b[1]) + " |", "|" + "---|" * len(b[1])]
            L += ["| " + " | ".join(_cellule(c) for c in ligne) + " |" for ligne in b[2]] + [""]
    return "\n".join(L)


def specification(srd: EtatSRD, anomalies: list[dict] | None = None, redaction: dict | None = None,
                  redacteur: str = "") -> str:
    """Spécification Système en Markdown (specification.md)."""
    return markdown(blocs(srd, anomalies, redaction, redacteur))


def _texte_riche(paragraphe, texte: str, gras: bool = False, italique: bool = False, couleur=None) -> None:
    """Ajoute texte au paragraphe Word, « **x** » en gras."""
    for i, morceau in enumerate(re.split(r"\*\*(.+?)\*\*", _xml(texte))):
        if morceau:
            run = paragraphe.add_run(morceau)
            run.bold = gras or i % 2 == 1 or None
            run.italic = italique or None
            if couleur is not None:
                run.font.color.rgb = couleur


def largeurs_colonnes(lignes: list[list], total: int, par_caractere: int, marge: int) -> list[int]:
    """Largeur de chaque colonne d'un tableau Word : une colonne courte (identifiants, « Système ») tient sur une
    ligne ; le reste de la largeur va aux colonnes de texte, selon la longueur de leur contenu."""
    longueurs = [max(len(re.sub(r"[*][*]", "", str(c))) for c in colonne) for colonne in zip(*lignes)]
    courtes = {i for i, n in enumerate(longueurs) if n <= 16}
    if len(courtes) == len(longueurs):   # que des colonnes courtes : partage selon la longueur
        return [total * n // sum(longueurs) for n in longueurs]
    fixes = {i: longueurs[i] * par_caractere + marge for i in courtes}
    reste = total - sum(fixes.values())
    texte = sum(min(n, 60) for i, n in enumerate(longueurs) if i not in courtes)
    return [fixes[i] if i in courtes else reste * min(n, 60) // texte for i, n in enumerate(longueurs)]


def word(contenu: list[tuple], chemin, titre: str = "") -> None:
    """Spécification Système en Word (specification.docx), même contenu que le Markdown : le format qu'un
    ingénieur relit, annote et diffuse. Tableaux à en-tête répété d'une page à l'autre."""
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor
    LARGEUR_TEXTE = Cm(16)   # A4, marges de 2,5 cm
    doc = Document()
    for section in doc.sections:
        section.page_width, section.page_height = Cm(21), Cm(29.7)
        section.left_margin = section.right_margin = Cm(2.5)
    doc.core_properties.title = _xml(titre)
    doc.core_properties.author = "Agentic MBSE"
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10)
    for b in contenu:
        if b[0] == "titre":
            doc.add_heading(_xml(b[2]), level=b[1] - 1)
        elif b[0] == "para":
            _texte_riche(doc.add_paragraph(), b[1])
        elif b[0] == "note":
            _texte_riche(doc.add_paragraph(), b[1], italique=True, couleur=RGBColor(0x59, 0x59, 0x59))
        elif b[0] == "citation":
            _texte_riche(doc.add_paragraph(style="Quote"), b[1])
        elif b[0] == "puce":
            _texte_riche(doc.add_paragraph(style="List Bullet"), b[1])
        elif b[0] == "image":
            if b[2] is not None and pathlib.Path(b[2]).is_file():   # Word n'affiche pas le SVG : PNG seulement
                from PIL import Image
                with Image.open(b[2]) as img:   # PNG dessiné deux fois plus fin : largeur réelle / 2
                    largeur = min(LARGEUR_TEXTE, Cm(img.width / 2 / 96 * 2.54))
                doc.add_picture(str(b[2]), width=largeur)
                doc.paragraphs[-1].paragraph_format.keep_with_next = True
                _texte_riche(doc.add_paragraph(), b[3], italique=True, couleur=RGBColor(0x59, 0x59, 0x59))
        elif b[0] == "tableau":
            table = doc.add_table(rows=1, cols=len(b[1]), style="Table Grid")
            table.autofit = False
            for cellule, entete in zip(table.rows[0].cells, b[1]):
                _texte_riche(cellule.paragraphs[0], entete, gras=True)
                cellule.paragraphs[0].paragraph_format.keep_with_next = True   # en-tête jamais seul en bas de page
            repeter = OxmlElement("w:tblHeader")
            repeter.set(qn("w:val"), "true")
            table.rows[0]._tr.get_or_add_trPr().append(repeter)
            for ligne in b[2]:
                for cellule, valeur in zip(table.add_row().cells, ligne):
                    _texte_riche(cellule.paragraphs[0], " ".join(str(valeur).split()))
            for i, largeur in enumerate(largeurs_colonnes([b[1], *b[2]], LARGEUR_TEXTE, Cm(0.21), Cm(0.5))):
                for cellule in table.columns[i].cells:
                    cellule.width = largeur
            doc.add_paragraph()
    doc.save(str(chemin))


def message_utilisateur(srd: EtatSRD) -> str:
    return ("État approuvé du modèle SA (JSON) :\n" + json.dumps(entree_llm(srd), ensure_ascii=False)
            + "\n\nRédige les paragraphes demandés.")
