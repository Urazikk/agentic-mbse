# ruff: noqa
"""Schéma d'architecture technique finale (hors chaîne, matplotlib requis) :
python docs/soutenance_finale/schema_architecture_finale.py docs/soutenance_finale/architecture_finale.png"""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

# Statuts imposés par le guide de la soutenance finale
STATUT = {"integre": ("#2e7d32", "implémenté et intégré"), "non_integre": ("#1565c0", "implémenté, non intégré (désactivé)"),
          "preenregistre": ("#6a1b9a", "préenregistré (démo sans clé)"), "tiers": ("#757575", "fourni par un tiers")}
ROUGE = "#c62828"
fig, ax = plt.subplots(figsize=(16, 10))
ax.set_xlim(0, 160); ax.set_ylim(0, 100); ax.axis("off")

def zone(x, y, w, h, titre, fond, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.5", fc=fond, ec="#555", lw=1.2, ls=ls))
    ax.text(x + 1.2, y + h - 1.3, titre, fontsize=10, weight="bold", color="#333", va="top")

def boite(x, y, w, h, titre, sous, st, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1", fc="white",
                                ec=STATUT[st][0], lw=2.3, ls=ls))
    ax.text(x + w / 2, y + h - 1.8, titre, ha="center", va="top", fontsize=9.2, weight="bold")
    ax.text(x + w / 2, y + h - 4.8, sous, ha="center", va="top", fontsize=7.4, color="#333", linespacing=1.25)

def fleche(a, b, txt="", col="#333", ls="-", tx=None, ty=None, conn="arc3,rad=0"):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=12, lw=1.4, color=col, ls=ls, connectionstyle=conn))
    if txt:
        ax.text(tx if tx is not None else (a[0] + b[0]) / 2, ty if ty is not None else (a[1] + b[1]) / 2,
                txt, ha="center", va="center", fontsize=7.2, color=col, bbox=dict(fc="white", ec="none", pad=0.4))

# --- Accès : trois façons d'utiliser le même moteur
zone(1, 80, 118, 19, "Accès de l'ingénieur (même moteur derrière les trois)", "#f7f7f7")
boite(3, 82, 36, 13, "Interface Streamlit (V1)", "poste avec Python, lanceur double-clic ;\nchat, dictée, dépôt PDF/Word/projet,\nhistorique, commandes /", "integre")
boite(42, 82, 36, 13, "Application de bureau (V2)", "Mac ARM (Swift) et Windows (pywebview),\nmoteur PyInstaller, Capella inclus ;\nserveur HTTP 127.0.0.1:18741", "integre")
boite(81, 82, 36, 13, "Web app Docker (V2, serveur)", "navigateur seul ; MBSE_MODE_SERVEUR,\nhôtes autorisés, HTTP Basic ;\nLLM interne imposé, réglages verrouillés", "integre")
ax.text(60, 78.2, "interface/session.py (lancer, décider, lire, reprendre)  +  studio/service.py (API REST JSON, jeton CSRF, une file de travail)",
        ha="center", fontsize=7.8, style="italic", zorder=5, bbox=dict(fc="white", ec="none", pad=0.6))
for x in (21, 60, 99):
    fleche((x, 81.6), (x if x != 99 else 99, 75.6))

# --- Moteur
zone(1, 22, 118, 54, "Moteur : orchestration LangGraph (SF6), graphe déterministe, état partagé EtatSRD (pydantic)", "#eef3fb")
haut = [("Qualifier (SF1)", "S1 consigne, S2 exigences,\nS3 modèle SA (.aird ou JSON)"),
        ("Agent SA (SF2)", "capacités, fonctions sur\n2 niveaux, échanges,\nchaînes, allocation"),
        ("Agent Exigences (SF2)", "exigences, liens vers la\nfonction source,\ncontraintes (CTR)"),
        ("Contrôle (SF3)", "réparation de forme ;\nniv. 1 structure (bloquant),\nniv. 2 traçabilité")]
xs = [3, 32, 61, 90]
for x, (t, s) in zip(xs, haut):
    boite(x, 52, 26, 16, t, s, "integre")
for a, b in zip(xs, xs[1:]):
    fleche((a + 26.4, 60), (b - 0.4, 60))
fleche((103, 68.4), (45, 68.4), "correction bornée (3 tours), agent ciblé", col=ROUGE, tx=74, ty=71.6, conn="arc3,rad=0.12")
bas = [(3, "Reprise (SF4)", "checkpoint SQLite ;\nreprise sans rappeler\nle LLM", "integre"),
       (32, "Agent documentaire (SF5)", "prose par le LLM, sections\nexactes par le code\n(.md, .docx, schémas)", "integre"),
       (61, "Export (SF5)", "état approuvé seulement ;\ncapellambse 0.8 sur une\nCOPIE ; vérification", "integre"),
       (90, "Validation humaine (SF4)", "interrupt() : accord = export ;\nrefus commenté = agents ;\nanomalies affichées", "integre")]
for x, t, s, st in bas:
    boite(x, 27, 26, 16, t, s, st)
fleche((103, 51.6), (103, 43.4))
ax.text(104.5, 47.5, "0 anomalie\nbloquante", fontsize=7, va="center")
fleche((89.6, 35), (87.4, 35)); fleche((60.6, 35), (58.4, 35))
ax.text(45, 47.5, "SF7 : appels, tokens, quota suivis à chaque appel  ·  rapport d'usage anonyme (mesures seulement)", ha="center", fontsize=7.6, style="italic")

# --- LLM (tiers)
zone(122, 52, 37, 47, "LLM : seul flux sortant", "#fdecea", ls="--")
boite(124, 84, 33, 10.5, "Gemini 3.5 Flash-Lite", "par défaut depuis le 29/11 (gratuit)", "tiers")
boite(124, 72, 33, 10, "Mistral codestral", "clé facturée (gratuit fermé le 29/11)", "tiers")
boite(124, 60, 33, 10, "LLM interne / Ollama", "API compatible OpenAI (Docker),\nou local sur le poste", "tiers")
boite(124, 53.5, 33, 5.2, "Faux LLM : réponses enregistrées", "", "preenregistre")
fleche((116.5, 62), (121.6, 76), "prompts\n-> JSON", col=ROUGE, tx=119.8, ty=58.5)

# --- Sorties et Capella
zone(122, 2, 37, 47, "Livrables et Capella", "#f1f8e9")
boite(124, 33, 33, 10, "Spécification système", ".md et .docx, schémas SVG/PNG,\nmatrice de traçabilité", "integre")
boite(124, 21.5, 33, 9.5, "Copie du modèle Capella", ".capella/.aird/.afm + exigences ;\nzip téléchargeable", "integre")
boite(130, 15.5, 27, 4.2, "Diagrammes natifs [SAB] [SDFB]", "", "non_integre", ls="--")
boite(124, 3, 33, 10.5, "Capella 7.0.1 + Requirements", "capellac : import, validation des\nrègles (Windows, Mac ARM V2) ;\nl'ingénieur rouvre et adapte", "tiers")
ax.plot([86, 86, 120.5, 120.5], [26.7, 15, 15, 26], color="#333", lw=1.4)
fleche((120.5, 26), (123.6, 26))
ax.text(103, 13.9, "JSON approuvé -> capellambse", ha="center", fontsize=7.2, bbox=dict(fc="white", ec="none", pad=0.4))
ax.plot([45, 45, 118.8, 118.8], [26.7, 11, 11, 38], color="#333", lw=1.4)
fleche((118.8, 38), (123.6, 38))
ax.text(70, 9.9, "état approuvé", ha="center", fontsize=7.2, bbox=dict(fc="white", ec="none", pad=0.4))
fleche((127, 21.1), (127, 13.9))

# --- Légende
ax.text(3, 18.5, "Statut réel au 03/12/2026", fontsize=9, weight="bold")
for i, k in enumerate(STATUT):
    ax.add_patch(FancyBboxPatch((3, 14 - i * 3.6), 3, 2, boxstyle="round,pad=0.1", fc="white", ec=STATUT[k][0], lw=2.3))
    ax.text(7, 15 - i * 3.6, STATUT[k][1], fontsize=7.6, va="center")
ax.text(52, 6.5, "Le LLM ne touche jamais au XML Capella.\nAucune écriture sans accord humain.", fontsize=8.4, color=ROUGE, weight="bold", va="top", ha="center")
plt.savefig(sys.argv[1], dpi=150, bbox_inches="tight")
