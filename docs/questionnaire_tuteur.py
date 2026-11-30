# ruff: noqa
"""Génère docs/questionnaire_tuteur.docx (questionnaire de retour du tuteur, à remplir dans Word) :
python docs/questionnaire_tuteur.py"""
import pathlib
import docx
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Cm, RGBColor

VIOLET = RGBColor(0x2B, 0x1A, 0x5E)
FOND_ENTETE = "E6E9F7"
NOTES = ["1", "2", "3", "4", "5", "non essayé"]   # « non essayé » : fonction pas utilisée, la note reste vide
LARGEUR_QUESTION, LARGEUR_NOTE, LARGEUR_NE = 10.4, 1.0, 1.6   # cm, 17 cm utiles sur A4 (marges de 2 cm)
SECTIONS = [
    ("Mise en route", ["1. L'installation et le lancement se sont faits sans aide.",
                       "2. La saisie de la clé et le premier lancement d'une analyse sont clairs."]),
    ("Qualité des propositions", [
        "3. Les fonctions et leur décomposition sont pertinentes pour le système.",
        "4. Les échanges fonctionnels et les chaînes fonctionnelles sont justes.",
        "5. Chaque exigence est reliée à la bonne fonction source.",
        "6. Une demande de correction en français est bien prise en compte."]),
    ("Confiance", [
        "7. Je validerais les liens exigence-fonction proposés sans tout revérifier.",
        "8. Les anomalies signalées avant validation m'ont indiqué où relire."]),
    ("Résultat dans Capella", [
        "9. La copie s'ouvre et se lit correctement dans Capella.",
        "10. La spécification Word est exploitable comme base de document."]),
]
PART_GARDEE = ("11. Part du modèle proposé gardée telle quelle :",
               "☐ moins de 25 %   ☐ 25 à 50 %   ☐ 50 à 75 %   ☐ plus de 75 %   ☐ non essayé")
ANALYSES = ["Analyse", "Scénario (S1, S2, S3)", "Temps de relecture (min)", "Demandes de correction",
            "Validée (oui, non)"]
LARGEURS_ANALYSES = [2.0, 3.6, 3.8, 3.8, 3.8]
GAIN = [("12. Pour un tel système, temps de la SA et des liens d'exigences à la main : ...... h",),
        ("13. Temps passé avec l'outil, relecture et retouches comprises : ...... h",),
        ("14. Utiliseriez-vous un tel outil pour démarrer une analyse système ?",
         "☐ oui   ☐ oui, avec des changements   ☐ non")]
OUVERTES = ["15. Ce qui vous a le plus aidé :", "16. Ce qui vous a le plus gêné, ou une erreur récurrente :",
            "17. La fonction qui manque le plus pour un usage chez Thales :"]

d = docx.Document()
for s in d.sections:   # A4 (le modèle par défaut de python-docx est au format Letter)
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin = s.right_margin = Cm(2); s.top_margin = s.bottom_margin = Cm(1.6)
normal = d.styles["Normal"]
normal.font.name = "Calibri"; normal.font.size = Pt(10.5)
normal.paragraph_format.space_after = Pt(4)
langue = OxmlElement("w:lang"); langue.set(qn("w:val"), "fr-FR")   # correcteur de Word en français
normal.element.get_or_add_rPr().append(langue)
d.core_properties.title = "Agentic MBSE 1.0.0 : questionnaire de retour"
d.core_properties.language = "fr-FR"
for zoom in d.settings.element.iter(qn("w:zoom")):   # attribut obligatoire absent du modèle de python-docx
    zoom.set(qn("w:percent"), "100")


def titre(texte, taille=13, nouvelle_page=False):
    p = d.add_paragraph(); r = p.add_run(texte); r.bold = True; r.font.size = Pt(taille); r.font.color.rgb = VIOLET
    p.paragraph_format.space_before = Pt(8); p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True; p.paragraph_format.page_break_before = nouvelle_page


def fond(cellule, couleur):
    tc = cellule._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), couleur)
    # ordre imposé par le schéma de Word : w:shd avant w:vAlign
    tc.insert_element_before(shd, "w:noWrap", "w:tcMar", "w:textDirection", "w:tcFitText", "w:vAlign", "w:hideMark")


def ecrire(cellule, texte, gras=False, centre=False, taille=None):
    cellule.text = ""
    p = cellule.paragraphs[0]; p.paragraph_format.space_after = Pt(0)
    r = p.add_run(texte); r.bold = gras
    if taille:
        r.font.size = Pt(taille)
    if centre:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cellule.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def question(texte, choix=None):
    """Question, et ses cases sur une ligne à part (en retrait) pour qu'aucune case ne soit coupée en fin de ligne."""
    p = d.add_paragraph(texte)
    if choix:
        p.paragraph_format.keep_with_next = True; p.paragraph_format.space_after = Pt(1)
        c = d.add_paragraph(choix); c.paragraph_format.left_indent = Cm(0.6)


def tableau(entetes, lignes, largeurs):
    """Largeurs fixes : celles des colonnes de la grille (lues par LibreOffice) et celles des cellules (Word)."""
    t = d.add_table(rows=1, cols=len(entetes)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False   # disposition fixe (w:tblLayout)
    for col, w in zip(t.columns, largeurs):
        col.width = Cm(w)
    for i, texte in enumerate(entetes):
        ecrire(t.rows[0].cells[i], texte, gras=True, centre=i > 0, taille=9)
        fond(t.rows[0].cells[i], FOND_ENTETE)
    for ligne in lignes:
        cel = t.add_row().cells
        for i, texte in enumerate(ligne):
            ecrire(cel[i], texte, centre=i > 0, taille=None if i == 0 else 12)
    for row in t.rows:
        for c, w in zip(row.cells, largeurs):
            c.width = Cm(w)
    return t


titre("Agentic MBSE 1.0.0 : questionnaire de retour", 16)
d.add_paragraph("Merci de répondre après vos essais (10 à 15 minutes), dans ce fichier Word. Questions notées : une "
                "case par ligne, 1 = pas du tout, 5 = tout à fait, « non essayé » si vous n'avez pas utilisé la "
                "fonction. Joignez-y si possible le rapport d'usage (fichier rapport_usage_agentic_mbse_<date>.json, sans "
                "contenu par défaut) : il donne les durées et les corrections mesurées par l'outil, ce questionnaire "
                "donne votre avis.")
titre("Votre profil")
for ligne in ["Années d'expérience en ingénierie système : ......",
              "Pratique de Capella / ARCADIA :   ☐ quotidienne   ☐ régulière   ☐ occasionnelle",
              "Analyses lancées avec l'outil : ......   Scénarios :   ☐ S1 (besoin)   ☐ S2 (exigences)   ☐ S3 (modèle)",
              "LLM utilisé :   ☐ Gemini (gemini-lite)   ☐ Mistral (codestral)   ☐ Ollama local   ☐ autre : ......"]:
    d.add_paragraph(ligne)
largeurs_notes = [LARGEUR_QUESTION] + [LARGEUR_NOTE] * 5 + [LARGEUR_NE]
for nom, questions in SECTIONS:
    titre(nom)
    tableau(["Question"] + NOTES, [[q] + ["☐"] * len(NOTES) for q in questions], largeurs_notes)
    if nom == "Mise en route":
        p = d.add_paragraph("Durée de la mise en route, du téléchargement à la première proposition : ...... min")
        p.paragraph_format.space_before = Pt(6)
    if nom == "Résultat dans Capella":
        d.paragraphs[-1].paragraph_format.space_after = Pt(4)
        p = d.add_paragraph(PART_GARDEE[0]); p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.keep_with_next = True; p.paragraph_format.space_after = Pt(1)
        c = d.add_paragraph(PART_GARDEE[1]); c.paragraph_format.left_indent = Cm(0.6)
titre("Vos analyses : relecture et corrections", nouvelle_page=True)   # tableau jamais coupé entre deux pages
d.add_paragraph("Une ligne par analyse, de mémoire ou d'après le rapport d'usage.")
t = tableau(ANALYSES, [[str(n)] + [""] * (len(ANALYSES) - 1) for n in range(1, 5)], LARGEURS_ANALYSES)
for row in t.rows[1:]:
    row.height = Cm(0.75)
titre("Gain de temps")
for ligne in GAIN:
    question(*ligne)
titre("Questions ouvertes")
for ligne in OUVERTES:
    p = d.add_paragraph(ligne); p.paragraph_format.space_after = Pt(42)
titre("Envoi")
d.add_paragraph("☐ Rapport d'usage joint : barre latérale de l'interface, « Rapport d'usage pour l'équipe », "
                "« Préparer le rapport », puis « Télécharger le rapport (JSON) ». « Voir ce qui sera envoyé » en "
                "montre le contenu : durées, corrections, anomalies et validation Capella, sans le contenu de vos "
                "analyses (ni besoin, ni noms, ni textes).")
d.add_paragraph("☐ Avec mes demandes de correction (case « Inclure mes demandes de correction », seulement si elles "
                "ne citent rien de confidentiel).")
d.save(pathlib.Path(__file__).with_name("questionnaire_tuteur.docx"))
