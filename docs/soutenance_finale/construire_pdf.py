# ruff: noqa
"""PDF des documents de la soutenance finale (hors chaîne : pandoc, pypdf et Chrome ou Chromium requis ; variable
CHROME pour en donner le chemin).

    python docs/soutenance_finale/construire_pdf.py --projet "#PFE27-T-XXXX" [--date 20261203]

Écrit docs/soutenance_finale/pdf/AAAAMMJJ-<projet>-#<numéro>.pdf (convention de la plateforme) et vérifie que chaque
PDF respecte sa limite de pages. Les documents sont les fichiers NNN_*.md de ce dossier ; 315 est le support. Les
supports déjà présentés (103, 209) sont des PDF existants, recopiés sous le nom réglementaire (PDF_EXISTANTS).
"""
import argparse
import datetime
import pathlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

ICI = pathlib.Path(__file__).resolve().parent
LIMITES = {"101": 2, "102": 2, "103": 10, "204": 2, "205": 2, "206": 3, "207": 2, "208": 2, "209": 10, "310": 3,
           "311": 1, "312": 2, "313": 4, "314": 2, "315": 10}
# Supports réellement présentés aux soutenances 1 et 2 : déposés tels quels
PDF_EXISTANTS = {"103": ICI / "103_support_soutenance1.pdf",
                 "209": ICI.parent / "soutenance2" / "pdf" / "support_soutenance2.pdf"}
EQUIPE = "Mathis Leitao, Hugo Bassaget, Simon Gallais, Gautier Deplanque, Oscar Schwartz, Nicolas Cottez"

CSS = """
@page { size: A4; margin: 11mm 12mm 12mm 12mm; }
body { font-family: Arial, "DejaVu Sans", sans-serif; font-size: 9.5pt; line-height: 1.35; color: #1d2530; }
header.doc { border-bottom: 2px solid #153f40; margin-bottom: 6pt; padding-bottom: 3pt; }
header.doc h1 { font-size: 14pt; margin: 0; color: #153f40; }
header.doc p { margin: 1pt 0 0; font-size: 7.6pt; color: #555; }
h2 { font-size: 10.2pt; color: #153f40; margin: 8pt 0 3pt; break-after: avoid; }
p { margin: 3pt 0; }
ul, ol { margin: 2pt 0 3pt 14pt; padding: 0; }
li { margin: 1pt 0; }
table { border-collapse: collapse; width: 100%; margin: 4pt 0 6pt; font-size: 8.3pt; line-height: 1.28; table-layout: fixed; }
th, td { border: 0.5pt solid #b9c2cc; padding: 2pt 3pt; vertical-align: top; text-align: left; }
th { background: #e6eef0; }
.doc-101 h2:nth-of-type(2), .doc-312 h2:nth-of-type(3) { break-before: page; }
thead { display: table-header-group; }
p, li { orphans: 3; widows: 3; }
@page { @bottom-right { content: counter(page); font: 8pt Arial; color: #64748b; } }
tr { break-inside: avoid; }
code { font-family: "DejaVu Sans Mono", monospace; overflow-wrap: anywhere; font-size: 0.92em; background: #f1f3f5; padding: 0 1.5pt; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; word-break: break-word; }
pre code { white-space: inherit; }
img { max-width: 100%; height: auto; }
figure { margin: 2pt 0 4pt; } figcaption { display: none; }
"""

CSS_SLIDES = """
@page { size: 297mm 167mm; margin: 0; }
body { margin: 0; font-family: "DejaVu Sans", Arial, sans-serif; color: #1d2530; }
section.slide { width: 297mm; height: 167mm; box-sizing: border-box; padding: 11mm 15mm 9mm; break-after: page;
  position: relative; }
section.slide h2 { font-size: 24pt; color: #153f40; margin: 0 0 5mm; border-bottom: 2px solid #153f40; padding-bottom: 2mm; }
section.slide p, section.slide li { font-size: 17pt; line-height: 1.3; margin: 1.2mm 0; }
section.slide ul { margin: 0 0 0 6mm; padding: 0; }
section.slide table { border-collapse: collapse; width: 100%; font-size: 14.5pt; line-height: 1.25; table-layout: fixed; overflow-wrap: anywhere; }
section.slide th, section.slide td { border: 0.5pt solid #b9c2cc; padding: 1.4mm 2mm; text-align: left; vertical-align: top; }
section.slide th { background: #e6eef0; }
section.slide img { max-height: 118mm; max-width: 100%; display: block; margin: 0 auto; }
section.slide code { font-family: "DejaVu Sans Mono", monospace; font-size: 0.9em; }
section.slide .pied { position: absolute; bottom: 4mm; right: 15mm; font-size: 8pt; color: #777; }
section.titre { background: #153f40; color: white; }
section.titre h2 { color: white; border-color: white; font-size: 32pt; margin-top: 30mm; }
section.titre p { font-size: 17pt; }
section.titre .pied { color: #cde2df; }
"""


def meta(texte: str) -> tuple[dict, str]:
    m = re.match(r"---\n(.*?)\n---\n", texte, re.S)
    entete = dict(l.split(": ", 1) for l in m.group(1).splitlines()) if m else {}
    return entete, texte[m.end():] if m else texte


def pandoc() -> str:
    executable = shutil.which("pandoc")
    if executable:
        return executable
    try:
        import pypandoc
        return pypandoc.get_pandoc_path()
    except (ImportError, OSError):
        sys.exit("Pandoc introuvable : installer pandoc ou pypandoc_binary dans l’environnement documentaire.")


def html_doc(md: pathlib.Path) -> str:
    entete, corps = meta(md.read_text(encoding="utf-8"))
    html = subprocess.run([pandoc(), "-f", "gfm", "-t", "html5"], input=corps, capture_output=True, text=True,
                          check=True).stdout
    largeurs = {
        "101": [[7, 29, 12, 52], [21, 33, 46]],
        "102": [[42, 58], [18, 27, 21, 34]],
        "204": [[9, 35, 32, 18, 6], [18, 29, 30, 17, 6]],
        "205": [[16, 35, 16, 23, 10]],
        "206": [[13, 17, 16, 29, 25], [16, 29, 55], [16, 23, 20, 41]],
        "207": [[20, 13, 25, 22, 20]],
        "208": [[25, 35, 40], [52, 7, 41], [40, 60]],
        "310": [[8, 14, 4, 15, 11, 24, 11, 13], [8, 14, 4, 15, 11, 24, 11, 13], [32, 22, 28, 18]],
        "311": [[5, 18, 17, 38, 22]],
        "312": [[5, 17, 20, 30, 28]],
        "313": [[25, 62, 13], [25, 75], [20, 80]],
        "314": [[6, 28, 14, 34, 18]],
    }.get(md.name[:3], [])
    for i, widths in reversed(list(enumerate(largeurs))):
        tables = list(re.finditer(r"<table>", html))
        if i < len(tables):
            at = tables[i].end()
            cols = "<colgroup>" + "".join(f"<col style='width:{w}%'>" for w in widths) + "</colgroup>"
            html = html[:at] + cols + html[at:]
    return (f"<!doctype html><html lang='fr'><meta charset='utf-8'><style>{CSS}</style>"
            f"<body class='doc-{md.name[:3]}'><header class='doc'><h1>{entete.get('titre', md.stem)}</h1><p>Agentic MBSE · PFE ECE 2026, sujet Thales · "
            f"document {entete.get('numero', '')} · {entete.get('date', '')} · {EQUIPE}</p></header>{html}</body></html>")


def html_slides(md: pathlib.Path) -> str:
    entete, corps = meta(md.read_text(encoding="utf-8"))
    pages = [p.strip() for p in corps.split("\n---slide---\n") if p.strip()]
    sections = []
    for i, page in enumerate(pages, 1):
        html = subprocess.run([pandoc(), "-f", "gfm", "-t", "html5"], input=page, capture_output=True, text=True,
                              check=True).stdout
        classe = "slide titre" if i == 1 else "slide"
        sections.append(f"<section class='{classe}'>{html}<div class='pied'>{i}/{len(pages)}</div></section>")
    return (f"<!doctype html><html lang='fr'><meta charset='utf-8'><style>{CSS_SLIDES}</style><body>"
            + "".join(sections) + "</body></html>")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--projet", required=True, help="numéro du projet, ex. #PFE27-T-3499")
    parser.add_argument("--date", default=datetime.date.today().strftime("%Y%m%d"))
    parser.add_argument("--sortie", type=pathlib.Path, default=ICI / "pdf", help="Dossier de sortie, indépendant des PDF déjà remis")
    parser.add_argument("--numeros", nargs="+", choices=sorted(LIMITES), help="Documents à reconstruire (tous par défaut)")
    args = parser.parse_args()
    try:
        datetime.datetime.strptime(args.date, "%Y%m%d")
    except ValueError:
        parser.error("--date doit être une date valide au format AAAAMMJJ")
    if not re.fullmatch(r"#PFE[0-9]+-[A-Za-z]-[0-9]+", args.projet):
        parser.error("--projet doit être un numéro de projet, par exemple #PFE27-T-3499")
    selection = set(args.numeros or LIMITES)
    from pypdf import PdfReader
    chrome = os.getenv("CHROME") or next(filter(None, map(shutil.which, ("chromium", "chromium-browser",
                                                                         "google-chrome", "chrome"))), None)
    if not chrome and sys.platform == "darwin":
        candidat = pathlib.Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        chrome = str(candidat) if candidat.exists() else None
    if not chrome:
        sys.exit("Chrome ou Chromium introuvable : définir la variable CHROME.")
    sortie = args.sortie.resolve()
    sortie.mkdir(parents=True, exist_ok=True)
    erreurs = []
    for md in sorted(ICI.glob("[0-9][0-9][0-9]_*.md")):
        numero = md.name[:3]
        if numero not in selection:
            continue
        html = html_slides(md) if numero == "315" else html_doc(md)
        temporaire = ICI / f".{md.stem}.html"
        temporaire.write_text(html, encoding="utf-8")
        pdf = sortie / f"{args.date}-{args.projet}-#{numero}.pdf"
        try:
            with tempfile.TemporaryDirectory(prefix="mbse-pdf-") as profile:
                subprocess.run([chrome, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                                f"--user-data-dir={profile}", f"--print-to-pdf={pdf}", temporaire.as_uri()],
                               check=True, capture_output=True, timeout=90)
        finally:
            temporaire.unlink(missing_ok=True)
        n = len(PdfReader(pdf).pages)
        if n > LIMITES[numero]:
            erreurs.append(pdf.name)
        print(f"{pdf.name} : {n} page(s) {'OK' if n <= LIMITES[numero] else f'TROP LONG (max {LIMITES[numero]})'}")
    for numero, source in sorted(PDF_EXISTANTS.items()):
        if numero not in selection:
            continue
        pdf = sortie / f"{args.date}-{args.projet}-#{numero}.pdf"
        if not source.exists():
            erreurs.append(pdf.name)
            print(f"{pdf.name} : MANQUANT (déposer le support d'origine en {source.relative_to(ICI.parent)})")
            continue
        shutil.copyfile(source, pdf)
        n = len(PdfReader(pdf).pages)
        if n > LIMITES[numero]:
            erreurs.append(pdf.name)
        print(f"{pdf.name} : {n} page(s) {'OK' if n <= LIMITES[numero] else f'TROP LONG (max {LIMITES[numero]})'}")
    sys.exit(1 if erreurs else 0)


if __name__ == "__main__":
    main()
