"""Dépôt d'un document dans l'interface : troisième façon de donner le besoin ou les exigences, après le clavier et
la dictée. Le trombone de la barre de saisie (st.chat_input(accept_file=...)) accepte un PDF, un Word (.docx) ou un
texte (.txt, .md) ; le texte est extrait ici, en local (pypdf, python-docx : aucun appel sortant), puis la conversation
lance aussitôt l'analyse (session.cas_depuis_document : paragraphes « ... doit ... » ou numérotés REQ -> S2, sinon S1).
Le contenu part ensuite au LLM comme un message tapé : un document confidentiel n'a rien à faire ici (cas publics).
Limites : PDF scanné (image, sans texte) refusé avec un message clair ; ancien format .doc à réenregistrer en .docx.

Le trombone accepte aussi un projet Capella (scénario S3, lire_projet) : le zip du dossier du projet, ou ses
fichiers .aird, .capella et .afm déposés ensemble. Ils sont recopiés dans un dossier de travail sous sorties/ :
l'export en écrit ensuite une copie, le projet de l'ingénieur n'est jamais modifié.
"""
from __future__ import annotations
import io
import pathlib
import re
import shutil
import zipfile

FORMATS = ["pdf", "docx", "txt", "md"]
FORMATS_PROJET = ["zip", "aird", "capella", "afm"]   # projet Capella déposé : scénario S3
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


# Projet Capella déposé (S3). Un zip est décompressé avec des bornes : aucun chemin hors du dossier de travail
# (« ../ », chemin absolu, lecteur Windows), taille décompressée et nombre de fichiers limités (bombe zip), taille
# réelle comptée pendant la copie (en-tête de zip mensonger), aucun lien symbolique créé (contenu recopié)
TAILLE_MAX_PROJET_MO = 200
FICHIERS_MAX_PROJET = 5000
IGNORES = ("__MACOSX/", ".metadata/")   # métadonnées du Finder et du workspace Eclipse, pas le projet


def _fichiers(saisie) -> list:
    return list(getattr(saisie, "files", None) or []) if saisie is not None and not isinstance(saisie, str) else []


def est_projet(saisie) -> bool:
    """Saisie du chat avec au moins un fichier de projet Capella (.zip, .aird, .capella, .afm)."""
    return any(pathlib.Path(f.name).suffix.lower().lstrip(".") in FORMATS_PROJET for f in _fichiers(saisie))


def _chemin_sur(nom: str, destination: pathlib.Path) -> pathlib.Path:
    """Chemin d'un fichier du zip dans le dossier de travail ; refuse tout chemin qui en sortirait."""
    nom = nom.replace("\\", "/")
    parties = [p for p in nom.split("/") if p not in ("", ".")]
    cible = destination.joinpath(*parties).resolve() if parties else destination
    if (nom.startswith("/") or re.match(r"^[A-Za-z]:", nom) or ".." in parties or not parties
            or not cible.is_relative_to(destination.resolve())):
        raise DocumentIllisible(f"zip refusé : le chemin {nom!r} sort du dossier du projet")
    return cible


def _decompresser(donnees: bytes, destination: pathlib.Path) -> None:
    try:
        archive = zipfile.ZipFile(io.BytesIO(donnees))
    except zipfile.BadZipFile:
        raise DocumentIllisible("zip illisible : recompressez le dossier du projet") from None
    limite = TAILLE_MAX_PROJET_MO * 1024 * 1024
    trop_gros = DocumentIllisible(f"zip refusé : plus de {TAILLE_MAX_PROJET_MO} Mo une fois décompressé ; zippez "
                                  "seulement le dossier du projet Capella")
    with archive:
        membres = [i for i in archive.infolist() if not i.is_dir() and not i.filename.startswith(IGNORES)
                   and not pathlib.PurePosixPath(i.filename).name.startswith("._")]
        if len(membres) > FICHIERS_MAX_PROJET:
            raise DocumentIllisible(f"zip refusé : {len(membres)} fichiers ({FICHIERS_MAX_PROJET} au plus) ; zippez "
                                    "seulement le dossier du projet Capella")
        if sum(i.file_size for i in membres) > limite:
            raise trop_gros
        total = 0
        for info in membres:
            cible = _chemin_sur(info.filename, destination)
            cible.parent.mkdir(parents=True, exist_ok=True)
            try:
                with archive.open(info) as source, open(cible, "wb") as sortie:
                    while bloc := source.read(1024 * 1024):
                        total += len(bloc)
                        if total > limite:
                            raise trop_gros
                        sortie.write(bloc)
            except (RuntimeError, NotImplementedError, zipfile.BadZipFile, EOFError) as e:   # chiffré, abîmé
                raise DocumentIllisible(f"zip illisible ({e}) : recompressez le dossier sans mot de passe") from None


def trouver_aird(dossier: pathlib.Path) -> pathlib.Path:
    """Le .aird du projet, avec son .capella (le modèle) et son .afm (les viewpoints) à côté, de même nom.
    Message lisible pour l'ingénieur s'il en manque un."""
    airds = sorted(p for p in dossier.rglob("*.aird") if p.is_file())
    if not airds:
        raise DocumentIllisible("aucun fichier .aird dans le projet déposé : déposez le zip du dossier du projet "
                                "Capella, ou ses fichiers .aird, .capella et .afm ensemble")
    if len(airds) > 1:
        raise DocumentIllisible(f"plusieurs fichiers .aird ({', '.join(p.name for p in airds)}) : déposez un seul "
                                "projet Capella à la fois")
    aird = airds[0]
    manquants = [aird.with_suffix(ext).name for ext in (".capella", ".afm") if not aird.with_suffix(ext).is_file()]
    if manquants:
        raise DocumentIllisible(f"projet Capella incomplet : il manque {' et '.join(manquants)} à côté de "
                                f"{aird.name} (le .aird ne contient que les diagrammes ; le modèle est dans le "
                                ".capella, ses viewpoints dans le .afm). Déposez le zip du dossier du projet, ou "
                                "les trois fichiers ensemble")
    return aird


def nom_du_projet(aird: pathlib.Path) -> str:
    """Nom du projet Capella : celui du .project (nom vu dans Capella), sinon celui du .aird."""
    projet = aird.parent / ".project"
    if projet.is_file():
        m = re.search(r"<name>([^<]+)</name>", projet.read_text(encoding="utf-8", errors="replace"))
        if m and m.group(1).strip():
            return m.group(1).strip()
    return aird.stem


def lire_projet(saisie, destination: pathlib.Path) -> tuple[dict | None, str | None]:
    """Projet Capella déposé -> (projet, erreur). Le zip (un seul) ou les fichiers .aird, .capella, .afm déposés
    ensemble sont recopiés dans destination (dossier de travail neuf sous sorties/, supprimé en cas d'erreur).
    projet : {"noms": fichiers déposés, "tape": texte tapé avec eux, "texte": "", "aird": chemin du .aird recopié,
    "projet": nom du projet}."""
    fichiers = _fichiers(saisie)
    tape = (getattr(saisie, "text", "") or "").strip()
    noms = [pathlib.PurePosixPath(f.name.replace("\\", "/")).name for f in fichiers]
    extensions = [pathlib.Path(n).suffix.lower().lstrip(".") for n in noms]
    try:
        if any(e not in FORMATS_PROJET for e in extensions):
            raise DocumentIllisible("un projet Capella se dépose seul (son zip, ou ses fichiers .aird, .capella et "
                                    ".afm) ; le besoin s'écrit dans le message")
        if "zip" in extensions and len(fichiers) > 1:
            raise DocumentIllisible("déposez soit le zip du projet seul, soit ses fichiers .aird, .capella et .afm")
        if len(set(noms)) < len(noms) or any(n in ("", ".", "..") for n in noms):
            raise DocumentIllisible("noms de fichiers en double : déposez un seul projet Capella à la fois")
        destination.mkdir(parents=True, exist_ok=False)
        if extensions == ["zip"]:
            _decompresser(fichiers[0].getvalue(), destination)
        else:
            for nom, f in zip(noms, fichiers):
                (destination / nom).write_bytes(f.getvalue())
        aird = trouver_aird(destination)
    except DocumentIllisible as e:
        shutil.rmtree(destination, ignore_errors=True)
        return None, str(e)
    return {"noms": noms, "tape": tape, "texte": "", "aird": str(aird), "projet": nom_du_projet(aird)}, None
