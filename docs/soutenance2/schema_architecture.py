# ruff: noqa
"""Schéma d'architecture de la soutenance 2 (hors chaîne, matplotlib requis) :
python docs/soutenance2/schema_architecture.py docs/soutenance2/architecture.png"""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

COUL = {"integre": "#2e7d32", "teste": "#1565c0", "prototype": "#ef6c00"}
ROUGE = "#c62828"
fig, ax = plt.subplots(figsize=(16, 9.6))
ax.set_xlim(0, 160); ax.set_ylim(0, 96); ax.axis("off")

def zone(x, y, w, h, titre, fond, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.5", fc=fond, ec="#555",
                                lw=1.2, ls=ls))
    ax.text(x + 1.2, y + h - 1.4, titre, fontsize=10.5, weight="bold", color="#333", va="top")

def boite(x, y, w, h, titre, sous, mat):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1", fc="white",
                                ec=COUL[mat], lw=2.2))
    ax.text(x + w / 2, y + h - 2.0, titre, ha="center", va="top", fontsize=9.5, weight="bold")
    ax.text(x + w / 2, y + h - 5.2, sous, ha="center", va="top", fontsize=7.6, color="#333", linespacing=1.25)

def fleche(a, b, txt="", conn="arc3,rad=0", col="#333", ls="-", tx=None, ty=None):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=13, lw=1.4, color=col, ls=ls,
                                 connectionstyle=conn))
    if txt:
        ax.text(tx if tx is not None else (a[0] + b[0]) / 2, ty if ty is not None else (a[1] + b[1]) / 2 + 1.2,
                txt, ha="center", va="center", fontsize=7.6, color=col, bbox=dict(fc="white", ec="none", pad=0.5))

# frontières
zone(1, 1, 158, 79, "Poste de l'ingénieur : exécution locale (Windows, Linux, macOS)", "#f7f7f7")
zone(96, 82, 63, 13.5, "Internet : seul flux sortant", "#fdecea", ls="--")
boite(121, 83, 36, 9, "API Mistral (HTTPS)", "codestral-latest, réponse JSON forcée\nVoxtral pour la dictée (optionnel)", "integre")

# entrée
ax.text(14, 72, "Ingénieur système", ha="center", fontsize=10, weight="bold")
fleche((14, 70.6), (14, 66.6))
boite(3, 48, 22, 18, "Interface Streamlit", "chat, Valider / Corriger,\ndépôt PDF, Word, projet,\nclé API, historique,\ncommandes /, schéma", "integre")

# orchestration
zone(28, 21, 92, 54.5, "Orchestration LangGraph (SF6) : graphe déterministe, état partagé EtatSRD (pydantic)", "#eef3fb")
haut = [("Qualifier", "SF1 : S1 / S2 / S3,\nexigences numérotées", "integre"),
        ("Agent SA", "SF2 : capacités, fonctions\nsur 2 niveaux, échanges,\nchaînes, allocation", "integre"),
        ("Agent Exigences", "SF2 : exigences, liens\nvers la fonction source,\ncontraintes (CTR)", "integre"),
        ("Contrôle SF3", "réparation de forme,\nniv. 1 structure (bloquant)\nniv. 2 traçabilité", "integre")]
xs = [30, 52, 74, 96]
for x, (t, s, m) in zip(xs, haut):
    boite(x, 50, 20, 16, t, s, m)
for a, b in zip(xs, xs[1:]):
    fleche((a + 20.3, 58), (b - 0.3, 58))
fleche((25.3, 59), (29.7, 59))
fleche((29.7, 53), (25.3, 53))
ax.text(14, 44, "propositions, anomalies\n<-> décisions", ha="center", fontsize=7.4, color="#333")
# boucle de correction (au-dessus)
fleche((106, 66.4), (62, 66.4), "correction bornée (3 tours), agent ciblé", conn="arc3,rad=0.2", col=ROUGE,
       tx=84, ty=70.8)
# bas : validation -> export -> doc
bas = [(30, "Reprise (SF4)", "checkpoint SQLite,\n--differer / --reprendre,\nsans rappeler les agents", "teste"),
       (52, "Agent documentaire", "SF5 : prose par le LLM,\nsections exactes par\nle code (.md, .docx)", "teste"),
       (74, "Export (SF5)", "état approuvé seulement,\ncapellambse 0.8.1,\nsur une COPIE", "integre"),
       (96, "Validation humaine", "SF4 : interrupt() ;\naccord : export,\nrefus commenté : agents", "integre")]
for x, t, s, m in bas:
    boite(x, 27, 20, 16, t, s, m)
fleche((106, 49.7), (106, 43.3), "", )
ax.text(112, 46.5, "aucune\nanomalie\nbloquante", fontsize=7, color="#333", va="center")
fleche((95.7, 35), (94.3, 35))
fleche((73.7, 35), (72.3, 35))
fleche((96.5, 43.3), (66, 49.7), "refus", col=ROUGE, tx=80, ty=46.6)
ax.text(103, 23.2, "SF7 : appels, tokens et quota suivis", ha="center", fontsize=8,
        style="italic")
# appels LLM
fleche((117, 75.2), (125, 82.7), "appels LLM\n(prompts -> JSON)", col=ROUGE, tx=106.5, ty=79)

# sorties
zone(123, 4, 35, 69, "Sorties locales (sorties/<run>/)", "#f1f8e9")
boite(125, 56, 31, 11, "Spécification système", "specification .md et .docx,\nschémas SVG et PNG", "teste")
boite(125, 39, 31, 13, "Copie Capella", ".capella / .aird / .afm,\nexigences ; diagrammes\nnatifs en essai (désactivés)", "integre")
boite(125, 22, 31, 13, "capellac (Capella 7.0 CLI)", "import dans le workspace,\nvalidation règles Capella\n(Windows seulement)", "teste")
boite(125, 6, 31, 12, "Capella 7.0 + Requirements", "l'ingénieur rouvre et adapte ;\nimport direct après sauvegarde", "teste")
def chemin(pts, txt="", tx=0, ty=0):
    ax.plot([p[0] for p in pts[:-1]], [p[1] for p in pts[:-1]], color="#333", lw=1.4)
    fleche(pts[-2], pts[-1])
    if txt:
        ax.text(tx, ty, txt, ha="center", fontsize=7.6, bbox=dict(fc="white", ec="none", pad=0.5))
chemin([(62, 26.7), (62, 16.5), (119.5, 16.5), (119.5, 61), (124.7, 61)], "état approuvé", 92, 15.6)
chemin([(84, 26.7), (84, 19.5), (121.5, 19.5), (121.5, 45), (124.7, 45)], "JSON approuvé -> capellambse", 102, 20.3)
fleche((140.5, 38.7), (140.5, 35.3))
fleche((140.5, 21.7), (140.5, 18.3))

# légende
ax.text(3, 38, "Maturité au 04/11", fontsize=9, weight="bold")
for i, (k, lib) in enumerate([("integre", "intégré (testé en CI)"), ("teste", "testé (hors CI, Windows)"),
                              ("prototype", "prototypé")]):
    ax.add_patch(FancyBboxPatch((3, 32.6 - i * 4.2), 3, 2.2, boxstyle="round,pad=0.1", fc="white", ec=COUL[k],
                                lw=2.2))
    ax.text(7, 33.7 - i * 4.2, lib, fontsize=7.6, va="center")
ax.text(3, 17, "Le LLM ne touche jamais\nau XML Capella.\nAucune écriture sans\naccord humain.", fontsize=8.2,
        color=ROUGE, weight="bold", va="top")
plt.savefig(sys.argv[1], dpi=150, bbox_inches="tight")
