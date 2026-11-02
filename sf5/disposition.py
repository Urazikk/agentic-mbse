"""SF5 : disposition calculée des vues SA (Système, acteurs, fonctions, échanges), commune aux images de la
spécification (sf5.images) et aux diagrammes natifs écrits dans la copie Capella (sf5.diagrammes_capella).

Sans dépendance (ni Graphviz ni ELK : aucun outil externe à installer, aucun appel réseau). Règles :
- le Système est au centre ; ses fonctions sont rangées en colonnes par couches selon les échanges (une fonction
  après celles qui l'alimentent : lecture de gauche à droite), compressées en 5 colonnes au plus ;
- les acteurs qui fournissent surtout des entrées au Système sont à gauche, les autres à droite ; leurs
  fonctions sont empilées dans leur cadre, ordonnées comme les fonctions du Système qu'elles touchent ;
- chaque échange part d'un port de sortie sur le côté de la fonction source tourné vers la cible et arrive sur
  un port d'entrée de la cible ; les ports d'un même côté sont répartis le long du côté, sans se chevaucher.
Coordonnées en pixels, origine en haut à gauche (comme GMF dans le .aird et SVG).
"""
from __future__ import annotations
import itertools
import math
import textwrap
from dataclasses import dataclass, field
from sf3.etat import SYSTEME

LARGEUR_BOITE = 170
LIGNES_MAX = 3            # lignes du nom d'une fonction ; au-delà, nom tronqué (« … »)
CARACTERES_LIGNE = 24
ECART_X = 110             # entre deux colonnes de fonctions : place pour le nom des échanges
ECART_Y = 36
MARGE = 30                # entre le bord d'un cadre et ses fonctions
ENTETE = 30               # bandeau du nom du cadre (Système, acteur)
ECART_CADRES = 150        # entre le Système et les acteurs
ECART_ACTEURS = 40
BORD = 30                 # autour de la vue
TAILLE_PORT = 10
COLONNES_MAX = 5


@dataclass
class Lien:
    id: str
    nom: str
    source: str
    cible: str


@dataclass
class Boite:
    id: str
    nom: str
    groupe: str
    x: float = 0
    y: float = 0
    l: float = LARGEUR_BOITE
    h: float = 0

    @property
    def centre(self) -> tuple[float, float]:
        return self.x + self.l / 2, self.y + self.h / 2

    @property
    def lignes(self) -> list[str]:
        return lignes_nom(self.nom)


@dataclass
class Cadre:
    nom: str
    systeme: bool
    fonctions: list[str]
    x: float = 0
    y: float = 0
    l: float = 0
    h: float = 0


@dataclass
class Port:
    lien: str
    sens: str        # "out" (source de l'échange) ou "in" (cible)
    fonction: str
    cote: str        # gauche, droite, haut, bas
    x: float = 0     # coin haut gauche, en absolu
    y: float = 0

    @property
    def centre(self) -> tuple[float, float]:
        return self.x + TAILLE_PORT / 2, self.y + TAILLE_PORT / 2


@dataclass
class Disposition:
    cadres: list[Cadre] = field(default_factory=list)
    boites: dict[str, Boite] = field(default_factory=dict)
    liens: list[Lien] = field(default_factory=list)          # échanges dessinés (extrémités présentes)
    ports: dict[tuple[str, str], Port] = field(default_factory=dict)
    trajets: dict[str, list[tuple[float, float]]] = field(default_factory=dict)   # lien -> points (absolus)
    largeur: float = 0
    hauteur: float = 0


def lignes_nom(nom: str) -> list[str]:
    lignes = textwrap.wrap(nom, CARACTERES_LIGNE) or [""]
    if len(lignes) > LIGNES_MAX:
        lignes = lignes[:LIGNES_MAX]
        lignes[-1] = lignes[-1][:CARACTERES_LIGNE - 1].rstrip() + "…"
    return lignes


def couches(ids: list[str], liens: list[Lien]) -> dict[str, int]:
    """Rang de chaque fonction : 0 sans prédécesseur, sinon 1 + le rang le plus grand de ses prédécesseurs.
    Les cycles (retour d'information) sont rompus en ignorant l'arc qui revient vers une fonction déjà en cours
    de parcours, dans l'ordre de l'état."""
    succ: dict[str, list[str]] = {i: [] for i in ids}
    for x in liens:
        if x.source in succ and x.cible in succ and x.source != x.cible:
            succ[x.source].append(x.cible)
    retenus: dict[str, list[str]] = {i: [] for i in ids}
    etat: dict[str, int] = {}   # 1 en cours, 2 fini
    for depart in ids:
        if depart in etat:
            continue
        pile = [(depart, iter(succ[depart]))]
        etat[depart] = 1
        while pile:
            noeud, suite = pile[-1]
            for s in suite:
                if etat.get(s) == 1:
                    continue           # arc de retour : ignoré pour le rang
                retenus[noeud].append(s)
                if s not in etat:
                    etat[s] = 1
                    pile.append((s, iter(succ[s])))
                    break
            else:
                etat[noeud] = 2
                pile.pop()
    rang = dict.fromkeys(ids, 0)
    for _ in ids:   # relaxation : graphe sans cycle, au plus len(ids) passes
        change = False
        for a in ids:
            for b in retenus[a]:
                if rang[b] < rang[a] + 1:
                    rang[b] = rang[a] + 1
                    change = True
        if not change:
            break
    return rang


def _ordonner(colonnes: list[list[str]], voisins: dict[str, set[str]]) -> None:
    """Deux passes de barycentre : chaque colonne est triée selon la position moyenne de ses voisins dans la
    colonne précédente, puis dans la suivante (moins de croisements)."""
    for sens in (1, -1):
        indices = range(1, len(colonnes)) if sens == 1 else range(len(colonnes) - 2, -1, -1)
        for c in indices:
            ref = {f: i for i, f in enumerate(colonnes[c - sens])}
            avant = {f: i for i, f in enumerate(colonnes[c])}   # sans voisin : la fonction garde sa place

            def bary(f: str, ref=ref, avant=avant) -> float:
                pos = [ref[v] for v in voisins[f] if v in ref]
                return sum(pos) / len(pos) if pos else avant[f]

            colonnes[c].sort(key=bary)


def disposer(groupes: list[tuple[str, bool, list[tuple[str, str]]]], liens: list[Lien]) -> Disposition:
    """groupes : (nom, est_le_systeme, [(id, nom de la fonction)]) ; liens : échanges entre ces fonctions (ceux dont
    une extrémité manque sont ignorés)."""
    d = Disposition()
    groupe_de = {}
    for nom, _, fonctions in groupes:
        for fid, fnom in fonctions:
            d.boites[fid] = Boite(fid, fnom, nom)
            groupe_de[fid] = nom
    d.liens = [x for x in liens if x.source in d.boites and x.cible in d.boites]
    hb = max(50, 18 + 15 * max((len(b.lignes) for b in d.boites.values()), default=1))
    for b in d.boites.values():
        b.h = hb
    voisins: dict[str, set[str]] = {f: set() for f in d.boites}
    for x in d.liens:
        voisins[x.source].add(x.cible)
        voisins[x.cible].add(x.source)

    systeme = next((g for g in groupes if g[1]), None)
    # Système : colonnes par couches
    if systeme:
        ids = [f for f, _ in systeme[2]]
        rang = couches(ids, d.liens)
        n_rangs = max(rang.values(), default=0) + 1
        n_col = min(n_rangs, COLONNES_MAX, max(1, math.ceil(math.sqrt(len(ids) * 2))))
        colonnes: list[list[str]] = [[] for _ in range(n_col)]
        for f in ids:
            colonnes[rang[f] * n_col // n_rangs].append(f)
        colonnes = [c for c in colonnes if c]
        _ordonner(colonnes, voisins)
        h_col = [len(c) * hb + (len(c) - 1) * ECART_Y for c in colonnes]
        interieur_h = max(h_col, default=0)
        cadre = Cadre(systeme[0], True, ids)
        cadre.l = 2 * MARGE + len(colonnes) * LARGEUR_BOITE + (len(colonnes) - 1) * ECART_X
        cadre.h = ENTETE + 2 * MARGE + interieur_h
        cadre.l = max(cadre.l, 2 * MARGE + LARGEUR_BOITE)
        cadre.h = max(cadre.h, ENTETE + 2 * MARGE + 50)
        for c, (col, hc) in enumerate(zip(colonnes, h_col)):
            y0 = ENTETE + MARGE + (interieur_h - hc) / 2
            for i, f in enumerate(col):
                b = d.boites[f]
                b.x = MARGE + c * (LARGEUR_BOITE + ECART_X)    # relatif au cadre, rendu absolu plus bas
                b.y = y0 + i * (hb + ECART_Y)
        systeme_cadre = cadre
    else:
        systeme_cadre = None

    # Acteurs : à gauche s'ils alimentent surtout le Système, à droite sinon
    acteurs = [Cadre(nom, False, [f for f, _ in fonctions]) for nom, est_sys, fonctions in groupes if not est_sys]
    sys_ids = set(systeme_cadre.fonctions) if systeme_cadre else set()

    def score(a: Cadre) -> int:
        mien = set(a.fonctions)
        return sum((x.source in mien and x.cible in sys_ids) - (x.cible in mien and x.source in sys_ids)
                   for x in d.liens)

    gauche = [a for a in acteurs if score(a) >= 0]
    droite = [a for a in acteurs if score(a) < 0]
    while abs(len(gauche) - len(droite)) > 1:   # équilibre : on déplace l'acteur le moins orienté
        trop, peu = (gauche, droite) if len(gauche) > len(droite) else (droite, gauche)
        a = min(trop, key=lambda a: abs(score(a)))
        trop.remove(a)
        peu.append(a)

    def y_sys(f: str) -> float:
        pos = [d.boites[v].centre[1] for v in voisins[f] if v in sys_ids]
        return sum(pos) / len(pos) if pos else math.inf

    for a in acteurs:
        a.fonctions.sort(key=y_sys)   # tri stable : sans voisin, l'ordre de l'état
        n = len(a.fonctions)
        a.l = 2 * MARGE + LARGEUR_BOITE
        a.h = ENTETE + 2 * MARGE + n * hb + max(0, n - 1) * ECART_Y
        for i, f in enumerate(a.fonctions):
            d.boites[f].x, d.boites[f].y = MARGE, ENTETE + MARGE + i * (hb + ECART_Y)

    def cle_cote(a: Cadre) -> float:
        pos = [y for f in a.fonctions if (y := y_sys(f)) != math.inf]
        return sum(pos) / len(pos) if pos else math.inf

    gauche.sort(key=cle_cote)
    droite.sort(key=cle_cote)

    def hauteur_pile(pile: list[Cadre]) -> float:
        return sum(a.h for a in pile) + max(0, len(pile) - 1) * ECART_ACTEURS

    h_total = max(hauteur_pile(gauche), hauteur_pile(droite), systeme_cadre.h if systeme_cadre else 0)
    x = BORD
    colonnes_cadres: list[list[Cadre]] = []
    if gauche:
        colonnes_cadres.append(gauche)
    if systeme_cadre:
        colonnes_cadres.append([systeme_cadre])
    if droite:
        colonnes_cadres.append(droite)
    for pile in colonnes_cadres:
        y = BORD + (h_total - hauteur_pile(pile)) / 2
        largeur = max(a.l for a in pile)
        for a in pile:
            a.x, a.y = x + (largeur - a.l) / 2, y
            y += a.h + ECART_ACTEURS
            d.cadres.append(a)
            for f in a.fonctions:
                d.boites[f].x += a.x
                d.boites[f].y += a.y
        x += largeur + ECART_CADRES
    d.largeur = x - ECART_CADRES + BORD if colonnes_cadres else 2 * BORD
    d.hauteur = h_total + 2 * BORD
    _placer_ports(d)
    _tracer(d)
    return d


def _cote(a: Boite, b: Boite) -> str:
    """Côté de a tourné vers b."""
    (ax, ay), (bx, by) = a.centre, b.centre
    if b.x >= a.x + a.l or b.x + b.l <= a.x:   # pas de recouvrement horizontal : à gauche ou à droite
        return "droite" if bx > ax else "gauche"
    return "bas" if by >= ay else "haut"


def _placer_ports(d: Disposition) -> None:
    par_cote: dict[tuple[str, str], list[tuple[Port, Boite]]] = {}
    for x in d.liens:
        src, cib = d.boites[x.source], d.boites[x.cible]
        if src is cib:   # échange d'une fonction vers elle-même : sortie à droite, entrée en haut
            cotes = ("droite", "haut")
        else:
            cotes = (_cote(src, cib), _cote(cib, src))
            if cotes[0] in ("haut", "bas") and _entre(d, src, cib):
                cotes = ("droite", "droite")   # même colonne, fonction entre les deux : contourner par la droite
        for sens, boite, autre, cote in (("out", src, cib, cotes[0]), ("in", cib, src, cotes[1])):
            p = Port(x.id, sens, boite.id, cote)
            d.ports[(x.id, sens)] = p
            par_cote.setdefault((boite.id, cote), []).append((p, autre))
    for (fid, cote), ports in par_cote.items():
        b = d.boites[fid]
        horizontal = cote in ("haut", "bas")
        ports.sort(key=lambda pa: pa[1].centre[0] if horizontal else pa[1].centre[1])
        n = len(ports)
        for i, (p, _) in enumerate(ports):
            t = (i + 1) / (n + 1)
            if horizontal:
                p.x = b.x + t * b.l - TAILLE_PORT / 2
                p.y = b.y - 2 if cote == "haut" else b.y + b.h - TAILLE_PORT + 2
            else:
                p.y = b.y + t * b.h - TAILLE_PORT / 2
                p.x = b.x - 2 if cote == "gauche" else b.x + b.l - TAILLE_PORT + 2


def _entre(d: Disposition, a: Boite, b: Boite) -> bool:
    haut, bas = sorted((a, b), key=lambda x: x.y)
    return any(c is not a and c is not b and c.x < haut.x + haut.l and c.x + c.l > haut.x
               and c.y >= haut.y + haut.h and c.y + c.h <= bas.y for c in d.boites.values())


def _coupe(d: Disposition, p: tuple[float, float], q: tuple[float, float], exclues: tuple[str, ...] = (),
           marge: float = 4) -> bool:
    """Le segment pq traverse-t-il une fonction (autre que exclues) ? Test par échantillonnage, suffisant pour
    des boîtes de 50 pixels au moins."""
    n = max(2, int(math.dist(p, q) / 5))
    for b in d.boites.values():
        if b.id in exclues:
            continue
        for i in range(1, n):
            x, y = p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n
            if b.x - marge < x < b.x + b.l + marge and b.y - marge < y < b.y + b.h + marge:
                return True
    return False


def _tracer(d: Disposition) -> None:
    """Trajet de chaque échange : droit s'il ne traverse aucune fonction, sinon en équerre par les couloirs libres
    (sortie horizontale du port, couloir horizontal entre deux rangées, entrée horizontale dans le port cible).
    Les échanges qui partagent un couloir sont décalés de quelques pixels pour rester distincts."""
    couloirs = sorted({round(b.y - ECART_Y / 2) for b in d.boites.values()}
                      | {round(b.y + b.h + ECART_Y / 2) for b in d.boites.values()})
    occupation: dict[tuple[str, float], int] = {}

    def voie(cle: tuple[str, float]) -> float:
        k = occupation.get(cle, 0)
        occupation[cle] = k + 1
        return (k + 1) // 2 * 6 * (1 if k % 2 else -1)   # 0, +6, -6, +12...

    for x in d.liens:
        po, pi = d.ports[(x.id, "out")], d.ports[(x.id, "in")]
        a, b = po.centre, pi.centre
        extremites = (x.source, x.cible)
        droit = not _coupe(d, a, b, extremites)
        if po.cote in ("haut", "bas") or (droit and min(abs(a[0] - b[0]), abs(a[1] - b[1])) < 3):
            d.trajets[x.id] = [a, b]
            continue
        if po.cote != pi.cote and (a[0] < b[0]) == (po.cote == "droite"):   # en Z, par le milieu de l'espace
            xm = (a[0] + b[0]) / 2
            xm += voie(("x", round(xm)))
            points = [a, (xm, a[1]), (xm, b[1]), b]
            if not any(_coupe(d, p, q, extremites) for p, q in itertools.pairwise(points)):
                d.trajets[x.id] = points
                continue
        if droit:
            d.trajets[x.id] = [a, b]
            continue
        dir_a = 1 if po.cote == "droite" else -1
        dir_b = 1 if pi.cote == "droite" else -1
        xa = a[0] + dir_a * (16 + voie(("x", round(a[0]))) * dir_a)
        xb = b[0] + dir_b * (16 + voie(("x", round(b[0]))) * dir_b)
        milieu = (a[1] + b[1]) / 2
        trajet = None
        for cy in sorted(couloirs, key=lambda c: abs(c - milieu)):
            points = [a, (xa, a[1]), (xa, cy), (xb, cy), (xb, b[1]), b]
            if not any(_coupe(d, p, q, extremites if i in (0, 4) else ())
                       for i, (p, q) in enumerate(itertools.pairwise(points))):
                y = cy + voie(("y", cy))
                trajet = [a, (xa, a[1]), (xa, y), (xb, y), (xb, b[1]), b]
                break
        d.trajets[x.id] = trajet or [a, b]


def _groupes(srd, ids: list[str]) -> list[tuple[str, bool, list[tuple[str, str]]]]:
    """Fonctions ids rangées par Système puis acteurs (ordre d'apparition dans l'état)."""
    par_id = {f.id: f for f in srd.fonctions}
    groupes: dict[str, list[tuple[str, str]]] = {SYSTEME: []}
    for fid in ids:
        f = par_id[fid]
        groupes.setdefault(f.allouee_a or SYSTEME, []).append((f.id, f.nom))
    return [("Système" if qui == SYSTEME else qui, qui == SYSTEME, fonctions)
            for qui, fonctions in groupes.items() if fonctions or qui == SYSTEME]


def vue_architecture(srd) -> Disposition:
    """Architecture SA : fonctions feuilles (les seules allouées, comme dans un [SAB] Capella) dans le Système et
    les acteurs, avec les échanges qui les relient."""
    meres = {f.parent for f in srd.fonctions if f.parent}
    ids = [f.id for f in srd.fonctions if f.id not in meres]
    return disposer(_groupes(srd, ids), [Lien(x.id, x.nom, x.source_fct, x.cible_fct) for x in srd.echanges])


def vue_chaine(srd, chaine) -> Disposition:
    """Une chaîne fonctionnelle : ses fonctions et ses échanges (à défaut, ceux entre fonctions consécutives)."""
    connues = {f.id for f in srd.fonctions}
    ids = list(dict.fromkeys(f for f in chaine.fonctions if f in connues))
    par_id = {x.id: x for x in srd.echanges}
    if chaine.echanges:
        echanges = [par_id[x] for x in chaine.echanges if x in par_id]
    else:
        suite = set(zip(chaine.fonctions, chaine.fonctions[1:]))
        echanges = [x for x in srd.echanges if (x.source_fct, x.cible_fct) in suite]
    groupes = _groupes(srd, ids)
    if not any(fonctions for _, est_sys, fonctions in groupes if est_sys):
        groupes = [g for g in groupes if not g[1]]   # chaîne entre acteurs seulement : pas de cadre Système vide
    return disposer(groupes, [Lien(x.id, x.nom, x.source_fct, x.cible_fct) for x in echanges])
