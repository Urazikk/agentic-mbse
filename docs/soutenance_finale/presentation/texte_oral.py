"""Texte oral en Word, une partie par orateur : python texte_oral.py (écrit texte_oral.docx depuis texte_oral.md)."""
import pathlib
import re

from docx import Document
from docx.enum.text import WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ICI = pathlib.Path(__file__).resolve().parent
MARINE, ACTION, DOUX = RGBColor(0x24, 0x2A, 0x75), RGBColor(0x1B, 0x6F, 0xB3), RGBColor(0x5A, 0x60, 0x88)
ORDRE = ["Mathis", "Simon", "Hugo", "Nicolas", "Gautier", "Oscar"]


def lire():
    md = (ICI / "texte_oral.md").read_text(encoding="utf-8")
    entete, *blocs = re.split(r"^## ", md, flags=re.M)
    repartition = next(b for b in blocs if b.startswith("Répartition"))
    diapos = []
    for b in blocs:
        m = re.match(r"(\d+)\. (.*) · (.+)\n([\s\S]*)", b)
        if m:
            diapos.append((int(m[1]), m[2].strip(), m[3].strip(), m[4].strip()))
    intro = [p.strip() for p in entete.split("\n\n")[1:] if p.strip()]
    lignes = [l for l in repartition.splitlines() if l.startswith("|") and not l.startswith("|---")]
    tableau = [[c.strip() for c in l.strip("|").split("|")] for l in lignes]
    note = repartition.split("\n\n", 2)[-1].strip() if repartition.count("\n\n") >= 2 else ""
    return intro, tableau, note, diapos


def paragraphe(doc, texte, taille=11, couleur=None, gras=False, avant=0, apres=6, style=None):
    p = doc.add_paragraph(style=style)
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(avant), Pt(apres)
    # [clic] et [À confirmer ...] mis en évidence
    for morceau in re.split(r"(\[[^\]]+\])", texte):
        if not morceau:
            continue
        r = p.add_run(morceau)
        r.font.size, r.bold = Pt(taille), gras
        if couleur:
            r.font.color.rgb = couleur
        if morceau.startswith("["):
            r.bold, r.font.color.rgb = True, ACTION
    return p


def corps(doc, texte):
    for bloc in texte.split("\n\n"):
        lignes = bloc.splitlines()
        debut = next((i for i, l in enumerate(lignes) if re.match(r"\d+\. ", l)), len(lignes))
        if debut:
            paragraphe(doc, " ".join(l.strip() for l in lignes[:debut]), apres=4 if debut < len(lignes) else 8)
        items = []
        for l in lignes[debut:]:
            if re.match(r"\d+\. ", l):
                items.append(re.sub(r"^\d+\. ", "", l))
            else:
                items[-1] += " " + l.strip()
        for it in items:
            paragraphe(doc, it, apres=2, style="List Number")


def fond(cellule, couleur):
    tc = cellule._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"), shd.set(qn("w:fill"), couleur)
    tc.append(shd)


def construire():
    intro, tableau, note, diapos = lire()
    doc = Document()
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21)
    sec.left_margin = sec.right_margin = Cm(2)
    sec.top_margin = sec.bottom_margin = Cm(1.8)
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(11)

    paragraphe(doc, "Agentic MBSE : texte oral de la soutenance finale", 20, MARINE, True, apres=4)
    paragraphe(doc, "Une partie par orateur, à imprimer séparément. Texte d'appui, pas à lire mot pour mot.",
               11, DOUX, apres=12)
    for p in intro:
        paragraphe(doc, " ".join(p.split()), apres=6)
    paragraphe(doc, "Répartition", 14, MARINE, True, avant=10, apres=4)
    t = doc.add_table(rows=len(tableau), cols=len(tableau[0]))
    t.style = "Table Grid"
    for i, ligne in enumerate(tableau):
        for j, c in enumerate(ligne):
            cel = t.cell(i, j)
            cel.text = ""
            r = cel.paragraphs[0].add_run(c)
            r.font.size, r.bold = Pt(10), i == 0
            if i == 0:
                r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                fond(cel, "242A75")
    if note:
        paragraphe(doc, " ".join(note.split()), 10, DOUX, avant=8)

    for nom in ORDRE:
        siennes = [d for d in diapos if d[2] == nom]
        if not siennes:
            continue
        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        plage = ", ".join(str(d[0]) for d in siennes)
        paragraphe(doc, nom, 22, MARINE, True, apres=0)
        paragraphe(doc, f"Diapositives {plage}", 11, DOUX, apres=10)
        for num, titre, _, texte in siennes:
            paragraphe(doc, f"Diapositive {num} : {titre}", 13, ACTION, True, avant=10, apres=4)
            corps(doc, texte)
    sortie = ICI / "texte_oral.docx"
    doc.save(sortie)
    print(sortie.name)


construire()
