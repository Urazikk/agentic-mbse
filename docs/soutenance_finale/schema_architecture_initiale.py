# ruff: noqa
"""Big Picture technique de la séquence 1 (architecture de départ, septembre 2026 ; hors chaîne, matplotlib requis) :
python docs/soutenance_finale/schema_architecture_initiale.py docs/soutenance_finale/architecture_initiale.png"""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

NOTRE = "#2e5e8c"   # code de l'équipe
TIERS = "#757575"   # brique fournie par un tiers
ROUGE = "#c62828"
fig, ax = plt.subplots(figsize=(16, 9))
ax.set_xlim(0, 160); ax.set_ylim(0, 90); ax.axis("off")


def zone(x, y, w, h, titre, fond, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.5", fc=fond, ec="#555", lw=1.2, ls=ls))
    ax.text(x + 1.2, y + h - 1.3, titre, fontsize=10, weight="bold", color="#333", va="top")


def boite(x, y, w, h, titre, sous, col=NOTRE, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1", fc="white", ec=col, lw=2.3, ls=ls))
    ax.text(x + w / 2, y + h - 1.8, titre, ha="center", va="top", fontsize=9.2, weight="bold")
    ax.text(x + w / 2, y + h - 4.8, sous, ha="center", va="top", fontsize=7.5, color="#333", linespacing=1.25)


def fleche(a, b, txt="", col="#333", tx=None, ty=None, conn="arc3,rad=0", ls="-"):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=12, lw=1.4, color=col, ls=ls, connectionstyle=conn, zorder=4))
    if txt:
        ax.text(tx if tx is not None else (a[0] + b[0]) / 2, ty if ty is not None else (a[1] + b[1]) / 2, txt,
                ha="center", va="center", fontsize=7.3, color=col, zorder=5, bbox=dict(fc="white", ec="none", pad=0.4))


# --- Entrées
zone(1, 72, 118, 17, "Entrées de l'ingénieur système (poste local)", "#f7f7f7")
boite(3, 74, 27, 11, "S1 : consigne seule", "besoin en quelques phrases", col=NOTRE)
boite(33, 74, 27, 11, "S2 : exigences seules", "liste d'exigences système\n(première tranche livrée)", col=NOTRE)
boite(63, 74, 27, 11, "S3 : modèle SA seul", "projet Capella (.aird)\nà compléter", col=NOTRE)
boite(93, 74, 24, 11, "Ligne de commande", "run.py --cas ... ;\ninterface graphique\nensuite (SF4)", col=NOTRE)
for x in (16.5, 46.5, 76.5):
    fleche((x, 73.6), (x, 68.4))

# --- Moteur LangGraph
zone(1, 20, 118, 48.5, "Orchestration LangGraph (SF6) : graphe explicite, état partagé EtatSRD (JSON validé par pydantic), pause et reprise", "#eef3fb")
haut = [("Qualifier, aiguiller (SF1)", "type d'entrée ; S1, S2\nou S3 ; modèle importé\nlu par capellambse"),
        ("Agent SA (SF2)", "capacités, fonctions sur\n2 niveaux, échanges,\nchaînes, allocation"),
        ("Agent Exigences (SF2)", "exigences reliées à leur\nfonction source ; non\nfonctionnelles"),
        ("Contrôles (SF3)", "niv. 1 structure (bloquant)\nniv. 2 traçabilité ;\nniv. 3 : revue humaine")]
xs = [3, 32, 61, 90]
for x, (t, s) in zip(xs, haut):
    boite(x, 43, 26, 16, t, s)
for a, b in zip(xs, xs[1:]):
    fleche((a + 26.4, 51), (b - 0.4, 51))
fleche((103, 59.4), (45, 59.4), "anomalie : correction bornée, renvoyée à l'agent", col=ROUGE, tx=74, ty=62.4, conn="arc3,rad=0.12")
bas = [(3, "Journal (SF6)", "chaque étape, chaque\nappel, chaque décision"),
       (32, "Spécification (SF5)", "document produit depuis\nl'état approuvé, exigences\nmot pour mot"),
       (61, "Export (SF5)", "le CODE écrit le modèle\n(capellambse) sur une\nCOPIE du projet"),
       (90, "Pause humaine (SF4)", "interrupt() : accord =\nexport ; refus commenté =\nretour aux agents")]
for x, t, s in bas:
    boite(x, 23, 26, 16, t, s)
fleche((103, 42.6), (103, 39.4))
ax.text(104.5, 41, "conforme", fontsize=7, va="center")
fleche((89.6, 31), (87.4, 31)); fleche((60.6, 31), (58.4, 31))
fleche((96, 39.4), (96, 42.6), col=ROUGE)
ax.text(95, 41, "refus", fontsize=7, va="center", ha="right", color=ROUGE)

# --- LLM
zone(122, 45, 37, 44, "LLM : seul flux sortant", "#fdecea", ls="--")
boite(124, 70, 33, 13, "API Mistral (consigne du tuteur)", "modèle choisi par benchmark :\nmistral-large, small, codestral,\nministral", col=TIERS)
boite(124, 56, 33, 11, "LangChain", "appelé par les agents : prompt\n-> réponse JSON forcée (API\ncompatible OpenAI)", col=TIERS)
boite(124, 47, 33, 7, "SF7 : budget et consommation", "tokens comptés à chaque appel", col=NOTRE)
fleche((119.8, 61.5), (123.6, 61.5), col=ROUGE)

# --- Sorties et Capella
zone(122, 2, 37, 40, "Livrables", "#f1f8e9")
boite(124, 27, 33, 10.5, "Modèle SA Capella", "copie .capella/.aird + module\nd'exigences, liens typés", col=NOTRE)
boite(124, 15, 33, 9.5, "Spécification système", "Markdown, traçabilité\nexigence -> fonction", col=NOTRE)
boite(124, 3, 33, 9.5, "Capella 7.0 + Requirements", "l'ingénieur rouvre la copie\net adapte le modèle", col=TIERS)
ax.plot([74, 74, 120.5, 120.5], [22.7, 14, 14, 32], color="#333", lw=1.4)
fleche((120.5, 32), (123.6, 32))
ax.text(98, 14, "JSON approuvé -> capellambse", ha="center", fontsize=7.2, bbox=dict(fc="white", ec="none", pad=0.4))
ax.plot([45, 45, 118.8, 118.8], [22.7, 10, 10, 19.5], color="#333", lw=1.4)
fleche((118.8, 19.5), (123.6, 19.5))

# --- Légende et principes
ax.add_patch(FancyBboxPatch((3, 15), 3, 2, boxstyle="round,pad=0.1", fc="white", ec=NOTRE, lw=2.3))
ax.text(7, 16, "code de l'équipe (8 SF)", fontsize=7.8, va="center")
ax.add_patch(FancyBboxPatch((3, 11), 3, 2, boxstyle="round,pad=0.1", fc="white", ec=TIERS, lw=2.3))
ax.text(7, 12, "brique d'un tiers", fontsize=7.8, va="center")
ax.text(60, 6.8, "Le LLM ne touche jamais au XML Capella.  Aucune écriture sans accord humain.\n"
        "Exécution locale, seul appel sortant : le LLM.  Couche SA seulement (ni LA ni PA).  Budget 200 € TTC.",
        fontsize=8.4, color=ROUGE, weight="bold", va="top", ha="center", linespacing=1.5)
plt.savefig(sys.argv[1], dpi=150, bbox_inches="tight")
