"""SF5 : images des vues SA (SVG, et PNG pour la spécification Word), produites à l'export depuis l'état approuvé.

Une image de l'architecture SA (Système, acteurs, fonctions feuilles et échanges) et une par chaîne
fonctionnelle, rangées dans <dossier du run>/diagrammes/, à côté de la copie Capella. Même disposition que les
diagrammes natifs de la copie (sf5.disposition), dessinée sans outil externe : SVG écrit à la main, PNG avec
Pillow (déjà installé avec Streamlit) et la police Open Sans fournie par capellambse. Couleurs proches de
Capella : fonctions du Système en vert, fonctions d'acteurs en bleu, ports de sortie pleins, d'entrée vides.
"""
from __future__ import annotations
import itertools
import math
import pathlib
import re
from collections.abc import Callable
from xml.sax.saxutils import escape, quoteattr
from sf3.etat import EtatSRD
from sf5.disposition import TAILLE_PORT, Disposition, vue_architecture, vue_chaine

COULEURS = {
    "systeme": ("#E3F2FC", "#4A4A97"), "acteur": ("#F2F4F7", "#4A4A97"),
    "fonction": ("#C5FFA6", "#095C2E"), "fonction_acteur": ("#D6ECFA", "#2F5D8A"),
    "echange": "#095C2E", "texte": "#1F2933",
}
POLICE = "Segoe UI, Open Sans, Arial, sans-serif"
NOM_ECHANGE_MAX = 30


def _nom_echange(nom: str) -> str:
    return nom if len(nom) <= NOM_ECHANGE_MAX else nom[:NOM_ECHANGE_MAX - 1].rstrip() + "…"


def _trajet(d: Disposition, lien) -> list[tuple[float, float]]:
    return d.trajets.get(lien.id) or [d.ports[(lien.id, "out")].centre, d.ports[(lien.id, "in")].centre]


def _largeur_nom(nom: str) -> float:
    return 6.8 * len(nom) + 10


def _etiquettes(d: Disposition) -> dict[str, tuple[float, float]]:
    """Centre du nom de chaque échange : sur son trajet (segments horizontaux d'abord, du plus long au plus
    court, au milieu puis aux quarts), à la première place où le nom ne recouvre ni une fonction ni un nom déjà
    placé ; à défaut, au milieu du plus long segment."""
    places: dict[str, tuple[float, float]] = {}
    occupees: list[tuple[float, float, float, float]] = [(b.x - 2, b.y - 2, b.x + b.l + 2, b.y + b.h + 2)
                                                          for b in d.boites.values()]
    for x in d.liens:
        demi_l, demi_h = _largeur_nom(_nom_echange(x.nom)) / 2, 9
        segments = sorted(itertools.pairwise(_trajet(d, x)),
                          key=lambda s: (abs(s[0][1] - s[1][1]) >= 1, -math.dist(*s)))
        candidats = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in segments
                     for t in (0.5, 0.3, 0.7)]
        place = next((c for c in candidats if not any(
            c[0] - demi_l < r[2] and c[0] + demi_l > r[0] and c[1] - demi_h < r[3] and c[1] + demi_h > r[1]
            for r in occupees)), candidats[0])
        places[x.id] = place
        occupees.append((place[0] - demi_l, place[1] - demi_h, place[0] + demi_l, place[1] + demi_h))
    return places


def _fleche(a: tuple[float, float], b: tuple[float, float], taille: float = 9) -> list[tuple[float, float]]:
    """Triangle de pointe de flèche en b, orienté de a vers b."""
    angle = math.atan2(b[1] - a[1], b[0] - a[0])
    return [b, *((b[0] - taille * math.cos(angle + s * 0.42), b[1] - taille * math.sin(angle + s * 0.42))
                 for s in (1, -1))]


def svg(d: Disposition) -> str:
    """Vue en SVG autonome (aucune ressource externe)."""
    L = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{d.largeur:.0f}" height="{d.hauteur:.0f}" '
         f'viewBox="0 0 {d.largeur:.0f} {d.hauteur:.0f}" font-family={quoteattr(POLICE)}>',
         f'<rect width="{d.largeur:.0f}" height="{d.hauteur:.0f}" fill="#FFFFFF"/>']
    for c in d.cadres:
        fond, bord = COULEURS["systeme" if c.systeme else "acteur"]
        L.append(f'<rect x="{c.x:.0f}" y="{c.y:.0f}" width="{c.l:.0f}" height="{c.h:.0f}" rx="6" fill="{fond}" '
                 f'stroke="{bord}" stroke-width="{2 if c.systeme else 1.2}"/>')
        L.append(f'<text x="{c.x + c.l / 2:.0f}" y="{c.y + 20:.0f}" text-anchor="middle" font-size="13" '
                 f'font-weight="bold" fill="{bord}">{escape(c.nom if c.systeme else "Acteur : " + c.nom)}</text>')
    systeme = {f for c in d.cadres if c.systeme for f in c.fonctions}
    for b in d.boites.values():
        fond, bord = COULEURS["fonction" if b.id in systeme else "fonction_acteur"]
        L.append(f'<rect x="{b.x:.0f}" y="{b.y:.0f}" width="{b.l:.0f}" height="{b.h:.0f}" rx="4" fill="{fond}" '
                 f'stroke="{bord}" stroke-width="1.2"/>')
        lignes = b.lignes
        y0 = b.y + b.h / 2 - (len(lignes) - 1) * 7.5 + 7
        L.append(f'<text x="{b.x + b.l / 2:.0f}" text-anchor="middle" font-size="12" fill="{COULEURS["texte"]}">'
                 + "".join(f'<tspan x="{b.x + b.l / 2:.0f}" y="{y0 + i * 15:.0f}">{escape(t)}</tspan>'
                           for i, t in enumerate(lignes)) + "</text>")
        L.append(f'<text x="{b.x + b.l / 2:.0f}" y="{b.y + 11:.0f}" text-anchor="middle" font-size="8" '
                 f'fill="{bord}">{escape(b.id)}</text>')
    couleur = COULEURS["echange"]
    for x in d.liens:
        points = _trajet(d, x)
        pointe = " ".join(f"{px:.1f},{py:.1f}" for px, py in _fleche(*points[-2:]))
        trace = " ".join(f"{px:.1f},{py:.1f}" for px, py in points)
        L.append(f'<polyline points="{trace}" fill="none" stroke="{couleur}" stroke-width="1.4"/>'
                 f'<polygon points="{pointe}" fill="{couleur}"/>')
    for p in d.ports.values():   # au-dessus des traits
        plein = couleur if p.sens == "out" else "#FFFFFF"
        L.append(f'<rect x="{p.x:.1f}" y="{p.y:.1f}" width="{TAILLE_PORT}" height="{TAILLE_PORT}" fill="{plein}" '
                 f'stroke="{couleur}" stroke-width="1"/>')
    places = _etiquettes(d)
    for x in d.liens:   # noms en dernier, sur fond blanc, pour rester lisibles
        mx, my = places[x.id]
        nom = _nom_echange(x.nom)
        largeur = _largeur_nom(nom)
        L.append(f'<rect x="{mx - largeur / 2:.0f}" y="{my - 9:.0f}" width="{largeur:.0f}" height="16" rx="3" '
                 f'fill="#FFFFFF" fill-opacity="0.9"/><text x="{mx:.0f}" y="{my + 3:.0f}" text-anchor="middle" '
                 f'font-size="11" fill="{couleur}">{escape(nom)}</text>')
    L.append("</svg>")
    return "\n".join(L) + "\n"


def _police(taille: float):
    from PIL import ImageFont
    try:
        import capellambse
        return ImageFont.truetype(str(pathlib.Path(capellambse.__file__).parent / "OpenSans-Regular.ttf"), taille)
    except Exception:   # police absente : celle de Pillow
        return ImageFont.load_default(taille)


def png(d: Disposition, chemin: pathlib.Path, largeur_max: int = 3200) -> None:
    """Même vue en PNG (Word n'affiche pas le SVG), dessinée avec Pillow, deux fois plus fine que le SVG."""
    from PIL import Image, ImageDraw
    k = min(2.0, largeur_max / max(d.largeur, 1))
    img = Image.new("RGB", (max(1, round(d.largeur * k)), max(1, round(d.hauteur * k))), "#FFFFFF")
    dessin = ImageDraw.Draw(img)

    def r(*v: float) -> list[float]:
        return [c * k for c in v]

    titre, texte, petit, nom_x = _police(13 * k), _police(12 * k), _police(8 * k), _police(11 * k)
    for c in d.cadres:
        fond, bord = COULEURS["systeme" if c.systeme else "acteur"]
        dessin.rounded_rectangle(r(c.x, c.y, c.x + c.l, c.y + c.h), radius=6 * k, fill=fond, outline=bord,
                                 width=max(1, round((2 if c.systeme else 1.2) * k)))
        dessin.text((k * (c.x + c.l / 2), k * (c.y + 15)), c.nom if c.systeme else "Acteur : " + c.nom,
                    fill=bord, font=titre, anchor="mm")
    systeme = {f for c in d.cadres if c.systeme for f in c.fonctions}
    for b in d.boites.values():
        fond, bord = COULEURS["fonction" if b.id in systeme else "fonction_acteur"]
        dessin.rounded_rectangle(r(b.x, b.y, b.x + b.l, b.y + b.h), radius=4 * k, fill=fond, outline=bord,
                                 width=max(1, round(1.2 * k)))
        lignes = b.lignes
        y0 = b.y + b.h / 2 - (len(lignes) - 1) * 7.5 + 3
        for i, t in enumerate(lignes):
            dessin.text((k * (b.x + b.l / 2), k * (y0 + i * 15)), t, fill=COULEURS["texte"], font=texte, anchor="mm")
        dessin.text((k * (b.x + b.l / 2), k * (b.y + 8)), b.id, fill=bord, font=petit, anchor="mm")
    couleur = COULEURS["echange"]
    for x in d.liens:
        points = _trajet(d, x)
        dessin.line([(px * k, py * k) for px, py in points], fill=couleur, width=max(1, round(1.4 * k)),
                    joint="curve")
        dessin.polygon([(px * k, py * k) for px, py in _fleche(*points[-2:])], fill=couleur)
    for p in d.ports.values():
        dessin.rectangle(r(p.x, p.y, p.x + TAILLE_PORT, p.y + TAILLE_PORT),
                         fill=couleur if p.sens == "out" else "#FFFFFF", outline=couleur, width=max(1, round(k)))
    places = _etiquettes(d)
    for x in d.liens:
        mx, my = places[x.id]
        nom = _nom_echange(x.nom)
        g, h, dr, bas = dessin.textbbox((mx * k, my * k), nom, font=nom_x, anchor="mm")
        dessin.rounded_rectangle((g - 4 * k, h - 2 * k, dr + 4 * k, bas + 2 * k), radius=3 * k, fill="#FFFFFF")
        dessin.text((mx * k, my * k), nom, fill=couleur, font=nom_x, anchor="mm")
    img.save(chemin, optimize=True)


def nom_fichier(texte: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", texte).strip("_") or "vue"


def vues(srd: EtatSRD) -> list[tuple[str, str, Callable[[], Disposition]]]:
    """(nom de fichier, légende, calcul de la disposition) : l'architecture SA puis chaque chaîne."""
    titre = srd.titre or "Système"
    liste: list[tuple[str, str, Callable[[], Disposition]]] = [
        ("architecture_sa", f"Architecture SA : {titre} (Système, acteurs, fonctions feuilles et échanges)",
         lambda: vue_architecture(srd))]
    liste += [(f"chaine_{nom_fichier(ch.id)}", f"Chaîne fonctionnelle {ch.id} {ch.nom}",
               lambda ch=ch: vue_chaine(srd, ch)) for ch in srd.chaines if ch.fonctions]
    return liste


def produire(srd: EtatSRD, dossier: pathlib.Path) -> list[tuple[pathlib.Path, pathlib.Path | None, str]]:
    """Écrit dossier/diagrammes/architecture_sa.svg|png et chaine_<CHN>.svg|png. Renvoie (svg, png ou None si
    Pillow manque, légende) pour chaque vue."""
    sortie = dossier / "diagrammes"
    sortie.mkdir(parents=True, exist_ok=True)
    produites = []
    for nom, legende, calcul in vues(srd):
        d = calcul()
        chemin_svg = sortie / f"{nom}.svg"
        chemin_svg.write_text(svg(d), encoding="utf-8")
        chemin_png: pathlib.Path | None = sortie / f"{nom}.png"
        try:
            png(d, chemin_png)
        except ImportError:   # Pillow absent : le SVG suffit au Markdown, le Word n'aura pas l'image
            chemin_png = None
        produites.append((chemin_svg, chemin_png, legende))
    return produites


def existantes(srd: EtatSRD, dossier: pathlib.Path) -> list[tuple[pathlib.Path, pathlib.Path | None, str]]:
    """Vues déjà produites par l'export dans dossier/diagrammes (pour la spécification), dans l'ordre de vues()."""
    trouvees = []
    for nom, legende, _ in vues(srd):
        chemin_svg, chemin_png = dossier / "diagrammes" / f"{nom}.svg", dossier / "diagrammes" / f"{nom}.png"
        if chemin_svg.is_file():
            trouvees.append((chemin_svg, chemin_png if chemin_png.is_file() else None, legende))
    return trouvees
