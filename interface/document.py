"""Dépôt d'un document dans l'interface : troisième façon de donner le besoin ou les exigences, après le clavier et
la dictée. Le trombone de la barre de saisie (st.chat_input(accept_file=...)) accepte un PDF, un Word (.docx) ou un
texte (.txt, .md) ; le texte est extrait ici, en local (pypdf, python-docx : aucun appel sortant), puis la conversation
lance aussitôt l'analyse (session.cas_depuis_document : paragraphes « ... doit ... » ou numérotés REQ -> S2, sinon S1).
Le contenu part ensuite au LLM comme un message tapé : un document confidentiel n'a rien à faire ici (cas publics).
Limites : PDF scanné (image, sans texte) refusé avec un message clair ; ancien format .doc à réenregistrer en .docx.
"""
from __future__ import annotations
import io
import pathlib
import re

FORMATS = ["pdf", "docx", "txt", "md"]
TAILLE_MAX_MO = 20
# Au-delà, le texte (répété dans chaque appel aux agents, corrections comprises) coûte trop de tokens et dépasse le
# contexte d'un modèle local (Ollama, 16 384 tokens) : environ 15 000 tokens
LIMITE_CARACTERES = 60_000


class DocumentIllisible(Exception):
    """Message lisible pour l'ingénieur (format, PDF scanné, fichier abîmé, document trop long)."""


# Puces : « - », « * », « – » suivis d'un espace (« -40 °C » en début de ligne n'en est pas une), « • », « ● »,
# « ■ », « ► »... et les puces des polices Symbol et Wingdings (U+F0B7, U+F0A7) telles que pypdf les extrait
SYMBOLES_PUCE = "\u2022\u25cf\u25cb\u25aa\u25a0\u25e6\u25ba\u27a2\u2713\uf0b7\uf0a7"
PUCE = re.compile(f"^(?:[-*\u2013]\\s+|[{SYMBOLES_PUCE}]\\s*)(?=\\S)")
# Autre début de paragraphe dans le texte d'un PDF (en plus d'une puce) : numéro de liste, identifiant d'exigence
DEBUT_PARAGRAPHE = re.compile(r"^(?:\d+[.)]\s|[a-z][.)]\s|[A-Z][A-Z0-9]*[-_]\d+)")
NUMERO_PAGE = re.compile(r"^(?:page\s*)?\d+(?:\s*(?:/|sur)\s*\d+)?$", re.I)
LIGATURES = str.maketrans({"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl"})
# Dans le texte « layout », 5 espaces ou plus séparent deux cellules ; un texte justifié en laisse parfois 2 ou 3
ECART_COLONNES = re.compile(r"\S(?: {5,})(?=\S)")


def tableaux_en_lignes(texte: str) -> str:
    """Texte « layout » d'un PDF (positions conservées par des espaces) : une rangée de tableau, dont les cellules
    tiennent souvent sur deux lignes (« Temps de réaction   < 3,5 secondes (de la   Critique » puis « détection au
    tir) »), devient une ligne « cellule : cellule : cellule », comme une rangée de tableau Word. Rangée = bloc de
    lignes entre deux lignes vides dont la première a au moins trois cellules ; chaque morceau des lignes suivantes
    rejoint la colonne où il commence. Les autres blocs sont gardés tels quels."""
    def cellules(ligne: str) -> list[tuple[int, str]]:
        debut = len(ligne) - len(ligne.lstrip())
        puce = re.match(rf"[{SYMBOLES_PUCE}]\s+", ligne[debut:])   # l'écart après une puce n'est pas une colonne
        if puce:
            debut += puce.end()
        morceaux, position = [], debut
        for m in ECART_COLONNES.finditer(ligne, debut):
            morceaux.append((position, ligne[position:m.start() + 1]))
            position = m.end()
        morceaux.append((position, ligne[position:].rstrip()))
        return [(pos, txt.strip()) for pos, txt in morceaux if txt.strip()]

    sortie: list[str] = []
    for bloc in re.split(r"\n\s*\n", texte):
        lignes = [ligne for ligne in bloc.split("\n") if ligne.strip()]
        entete = cellules(lignes[0]) if lignes else []
        if len(entete) < 3:
            sortie.append(bloc)
            continue
        colonnes = [[txt] for _, txt in entete]
        for ligne in lignes[1:]:
            for pos, txt in cellules(ligne):
                i = max((k for k, (debut, _) in enumerate(entete) if debut <= pos + 2), default=0)
                colonnes[i].append(txt)
        sortie.append(" : ".join(" ".join(c) for c in colonnes))
    return "\n\n".join(sortie)


def en_paragraphes(texte: str) -> str:
    """Texte d'un PDF (une ligne par ligne imprimée) -> un paragraphe par ligne. Une exigence coupée sur deux lignes
    redevient une seule ligne, que la conversation lit comme une seule exigence. Nouveau paragraphe après une ligne
    vide, une ligne finie par une ponctuation forte ou nettement plus courte que les autres (titre, fin de
    paragraphe), ou devant une puce, un numéro de liste ou un identifiant (« EX-12 »). Numéros de page retirés ;
    mot coupé en fin de ligne (« fonc-/tion ») recollé. Puces ramenées à « - »."""
    lignes = [re.sub(r"\s+", " ", ligne).strip() for ligne in texte.splitlines()]
    longueurs = sorted(len(ligne) for ligne in lignes if ligne)
    largeur = longueurs[int(0.9 * (len(longueurs) - 1))] if longueurs else 0   # largeur usuelle d'une ligne pleine
    paragraphes: list[str] = []
    courant, precedente = "", ""
    for brute in lignes:
        if not brute or NUMERO_PAGE.match(brute):
            if courant:
                paragraphes.append(courant)
            courant, precedente = "", ""
            continue
        puce = PUCE.match(brute)
        ligne = "- " + brute[puce.end():] if puce else brute
        suite = (courant and not puce and not DEBUT_PARAGRAPHE.match(ligne)
                 and not re.search(r"[.;:!?]$", precedente) and len(precedente) >= 0.6 * largeur)
        if suite and re.search(r"[^\W\d]-$", courant) and ligne[0].islower():
            courant = courant[:-1] + ligne
        elif suite:
            courant += " " + ligne
        else:
            if courant:
                paragraphes.append(courant)
            courant = ligne
        precedente = ligne
    if courant:
        paragraphes.append(courant)
    return "\n".join(paragraphes)


def _pdf(donnees: bytes) -> str:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError
    try:
        lecteur = PdfReader(io.BytesIO(donnees))
        if lecteur.is_encrypted and not lecteur.decrypt(""):
            raise DocumentIllisible("PDF protégé par un mot de passe : enregistrez-en une copie sans protection")
        texte = "\n\n".join(_texte_page(page) for page in lecteur.pages)
    except (PdfReadError, ValueError, KeyError, TypeError) as e:
        raise DocumentIllisible(f"PDF illisible ({e}) : réenregistrez-le ou déposez le Word d'origine") from None
    if not texte.strip():
        raise DocumentIllisible("ce PDF ne contient pas de texte (document scanné ?) : déposez un PDF texte ou le "
                                "Word d'origine")
    return en_paragraphes(texte.translate(LIGATURES))


def _texte_page(page) -> str:
    """Mode « layout » (lignes reconstruites d'après la position des caractères) : le mode par défaut de pypdf rend
    un mot par ligne sur les PDF de Google Docs, chaque mot y étant placé à part. Retour au mode par défaut si le
    mode « layout » échoue sur une page."""
    try:
        return tableaux_en_lignes(page.extract_text(extraction_mode="layout") or "")
    except Exception:   # police ou matrice exotique : pypdf lève des exceptions variées dans ce mode
        return page.extract_text() or ""


def _paragraphe_docx(p) -> str:
    """Texte d'un paragraphe Word sur une ligne ; élément de liste (puce ou numéro automatique, absents du texte)
    préfixé de « - »."""
    texte = re.sub(r"\s+", " ", p.text).strip()
    if not texte:
        return ""
    ppr = p._p.pPr
    style = (p.style.name if p.style is not None else "") or ""
    liste = (ppr is not None and ppr.numPr is not None) or style.lower().startswith(("list", "liste"))
    return f"- {texte}" if liste else texte


def _docx(donnees: bytes) -> str:
    """Paragraphes et tableaux dans l'ordre du document. Une ligne de tableau (souvent « ID | exigence | ... »)
    donne une ligne, cellules séparées par « : » (cellule fusionnée comptée une fois)."""
    import docx
    from docx.table import Table
    try:
        document = docx.Document(io.BytesIO(donnees))
    except Exception as e:   # zip abîmé, fichier renommé : python-docx lève des exceptions variées
        raise DocumentIllisible(f"fichier Word illisible ({type(e).__name__}) : réenregistrez-le en .docx") from None
    lignes = []
    for bloc in document.iter_inner_content():
        if isinstance(bloc, Table):
            for rangee in bloc.rows:
                cellules: list[str] = []
                for cellule in rangee.cells:
                    texte = re.sub(r"\s+", " ", cellule.text).strip()
                    if texte and (not cellules or cellules[-1] != texte):
                        cellules.append(texte)
                lignes.append(" : ".join(cellules))
        else:
            lignes.append(_paragraphe_docx(bloc))
    return "\n".join(ligne for ligne in lignes if ligne)


def _texte(donnees: bytes) -> str:
    for codage in ("utf-8-sig", "cp1252"):
        try:
            return donnees.decode(codage)
        except UnicodeDecodeError:
            continue
    raise DocumentIllisible("fichier texte illisible : enregistrez-le en UTF-8")


def extraire(nom: str, donnees: bytes) -> str:
    """Texte d'un document, un paragraphe par ligne. Lève DocumentIllisible avec un message clair."""
    extension = pathlib.Path(nom).suffix.lower().lstrip(".")
    if extension == "doc":
        raise DocumentIllisible(f"{nom} : ancien format Word (.doc), enregistrez-le en .docx")
    lecteurs = {"pdf": _pdf, "docx": _docx, "txt": _texte, "md": _texte}
    if extension not in lecteurs:
        raise DocumentIllisible(f"{nom} : format non pris en charge (formats acceptés : {', '.join(FORMATS)})")
    texte = lecteurs[extension](donnees).strip()
    if not texte:
        raise DocumentIllisible(f"{nom} : document vide")
    return texte


def lire(saisie, extraire=extraire) -> tuple[dict | None, str | None]:
    """Valeur de st.chat_input -> (document, erreur). Sans fichier joint : (None, None).
    document : {"noms": fichiers déposés, "tape": texte tapé avec eux, "texte": texte tapé puis texte extrait de
    chaque fichier, à analyser}. Rien n'est lancé si un fichier est illisible ou si l'ensemble est trop long."""
    fichiers = list(getattr(saisie, "files", None) or []) if saisie is not None and not isinstance(saisie, str) else []
    if not fichiers:
        return None, None
    tape = (getattr(saisie, "text", "") or "").strip()
    morceaux = [tape] if tape else []
    try:
        for f in fichiers:
            morceaux.append(extraire(f.name, f.getvalue()))
    except DocumentIllisible as e:
        return None, str(e)
    texte = "\n".join(morceaux)
    if len(texte) > LIMITE_CARACTERES:
        return None, (f"document trop long ({len(texte)} caractères, {LIMITE_CARACTERES} au plus) : déposez "
                      "seulement les parties utiles (besoin, exigences système)")
    return {"noms": [f.name for f in fichiers], "tape": tape, "texte": texte}, None
