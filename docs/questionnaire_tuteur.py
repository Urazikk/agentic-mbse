# ruff: noqa
"""Génère docs/questionnaire_tuteur.docx (questionnaire de retour du tuteur, à remplir dans Word) :
python docs/questionnaire_tuteur.py"""
import pathlib
import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Pt, Cm, RGBColor

VIOLET = RGBColor(0x2B, 0x1A, 0x5E)
NOTE = ["1", "2", "3", "4", "5"]
SECTIONS = [
    ("Mise en route", [("1. L'installation et le lancement se sont faits sans aide.", NOTE),
                       ("2. La saisie de la clé et le premier lancement d'une analyse sont clairs.", NOTE)]),
    ("Qualité des propositions", [
        ("3. Les fonctions et leur décomposition sont pertinentes pour le système.", NOTE),
        ("4. Les échanges fonctionnels et les chaînes fonctionnelles sont justes.", NOTE),
        ("5. Chaque exigence est reliée à la bonne fonction source.", NOTE),
        ("6. Les anomalies signalées avant validation sont utiles.", NOTE),
        ("7. Une demande de correction en français est bien prise en compte.", NOTE)]),
    ("Résultat dans Capella", [
        ("8. La copie s'ouvre et se lit correctement dans Capella.", NOTE),
        ("9. Part du modèle proposé gardée telle quelle.", ["< 25 %", "25-50 %", "50-75 %", "> 75 %"]),
        ("10. La spécification Word est exploitable comme base de document.", NOTE)]),
]
LIBRES = [("Gain de temps", ["11. Pour un tel système, temps de la SA et des liens d'exigences à la main : ...... h",
                             "12. Temps passé avec l'outil, relecture et retouches comprises : ...... h",
                             "13. Utiliseriez-vous un tel outil pour démarrer une analyse système ?   ☐ oui   "
                             "☐ oui, avec des changements   ☐ non"]),
          ("Questions ouvertes", ["14. Ce qui vous a le plus aidé :", "15. Ce qui vous a le plus gêné, ou une erreur "
                                  "récurrente :", "16. La fonction qui manque le plus pour un usage chez Thales :"])]

d = docx.Document()
for s in d.sections:
    s.left_margin = s.right_margin = Cm(2); s.top_margin = s.bottom_margin = Cm(1.6)
d.styles["Normal"].font.name = "Calibri"; d.styles["Normal"].font.size = Pt(10.5)

def titre(texte, taille=13):
    p = d.add_paragraph(); r = p.add_run(texte); r.bold = True; r.font.size = Pt(taille); r.font.color.rgb = VIOLET
    p.paragraph_format.space_before = Pt(8); p.paragraph_format.space_after = Pt(3)

titre("Agentic MBSE 1.0 : questionnaire de retour", 16)
d.add_paragraph("Merci de répondre après vos essais (10 minutes). Cochez une case par ligne : 1 = pas du tout, "
                "5 = tout à fait.")
titre("Votre profil")
for ligne in ["Années d'expérience en ingénierie système : ......",
              "Pratique de Capella / ARCADIA :   ☐ quotidienne   ☐ régulière   ☐ occasionnelle",
              "Analyses lancées avec l'outil : ......   Scénarios :   ☐ S1 (besoin)   ☐ S2 (exigences)   ☐ S3 (modèle)",
              "LLM utilisé :   ☐ Mistral (codestral)   ☐ Ollama local   ☐ autre : ......"]:
    d.add_paragraph(ligne)
for nom, questions in SECTIONS:
    titre(nom)
    n = max(len(c) for _, c in questions)
    t = d.add_table(rows=0, cols=1 + n); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for q, choix in questions:
        cel = t.add_row().cells
        cel[0].text = q
        for i in range(n):
            cel[1 + i].text = f"☐ {choix[i]}" if i < len(choix) else ""
    t.autofit = False
    largeurs = [Cm(10.5)] + [Cm(6.5 / n)] * n
    for i, col in enumerate(t.columns):
        col.width = largeurs[i]
    for row in t.rows:
        for c, w in zip(row.cells, largeurs):
            c.width = w
titre("Durée de la mise en route : ...... min", 10.5)
for nom, lignes in LIBRES:
    titre(nom)
    for ligne in lignes:
        d.add_paragraph(ligne)
        if nom == "Questions ouvertes":
            d.add_paragraph("\n")
d.save(pathlib.Path(__file__).with_name("questionnaire_tuteur.docx"))
