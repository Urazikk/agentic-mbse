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

ICI = pathlib.Path(__file__).resolve().parent
LIMITES = {"101": 2, "102": 2, "103": 10, "204": 2, "205": 2, "206": 3, "207": 2, "208": 2, "209": 10, "310": 3,
           "311": 1, "312": 2, "313": 4, "314": 2, "315": 10}
# Supports réellement présentés aux soutenances 1 et 2 : déposés tels quels
PDF_EXISTANTS = {"103": ICI / "103_support_soutenance1.pdf",
                 "209": ICI.parent / "soutenance2" / "pdf" / "support_soutenance2.pdf"}
EQUIPE = "Mathis Leitao, Hugo Bassaget, Simon Gallais, Gautier Deplanque, Oscar Schwartz, Nicolas Cottez"

CSS = """
@page { size: A4; margin: 11mm 12mm 12mm 12mm; }
body { font-family: "DejaVu Sans", Arial, sans-serif; font-size: 8.6pt; line-height: 1.32; color: #1d2530; }
header.doc { border-bottom: 2px solid #153f40; margin-bottom: 6pt; padding-bottom: 3pt; }
header.doc h1 { font-size: 14pt; margin: 0; color: #153f40; }
header.doc p { margin: 1pt 0 0; font-size: 7.6pt; color: #555; }
h2 { font-size: 10.2pt; color: #153f40; margin: 8pt 0 3pt; break-after: avoid; }
p { margin: 3pt 0; }
ul, ol { margin: 2pt 0 3pt 14pt; padding: 0; }
li { margin: 1pt 0; }
table { border-collapse: collapse; width: 100%; margin: 4pt 0 6pt; font-size: 7.8pt; line-height: 1.25; }
th, td { border: 0.5pt solid #b9c2cc; padding: 2pt 3pt; vertical-align: top; text-align: left; }
th { background: #e6eef0; }
.ids td:first-child { white-space: nowrap; }
tr { break-inside: avoid; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 0.92em; background: #f1f3f5; padding: 0 1.5pt; }
img { max-width: 100%; }
figure { margin: 2pt 0 4pt; } figcaption { display: none; }
"""

CSS_SLIDES = """
@page { size: 297mm 167mm; margin: 0; }
body { margin: 0; font-family: "DejaVu Sans", Arial, sans-serif; color: #1d2530; }
section.slide { width: 297mm; height: 167mm; box-sizing: border-box; padding: 11mm 15mm 9mm; break-after: page;
  position: relative; overflow: hidden; }
section.slide h2 { font-size: 19pt; color: #153f40; margin: 0 0 5mm; border-bottom: 2px solid #153f40; padding-bottom: 2mm; }
section.slide p, section.slide li { font-size: 13pt; line-height: 1.35; margin: 1.2mm 0; }
section.slide ul { margin: 0 0 0 6mm; padding: 0; }
section.slide table { border-collapse: collapse; width: 100%; font-size: 11pt; }
section.slide th, section.slide td { border: 0.5pt solid #b9c2cc; padding: 1.4mm 2mm; text-align: left; vertical-align: top; }
section.slide th { background: #e6eef0; }
section.slide img { max-height: 118mm; max-width: 100%; display: block; margin: 0 auto; }
section.slide code { font-family: "DejaVu Sans Mono", monospace; font-size: 0.9em; }
section.slide .pied { position: absolute; bottom: 4mm; right: 15mm; font-size: 8pt; color: #777; }
section.titre { background: #153f40; color: white; }
section.titre h2 { color: white; border-color: white; font-size: 26pt; margin-top: 30mm; }
section.titre p { font-size: 13pt; }
"""


def meta(texte: str) -> tuple[dict, str]:
    m = re.match(r"---\n(.*?)\n---\n", texte, re.S)
    entete = dict(l.split(": ", 1) for l in m.group(1).splitlines()) if m else {}
    return entete, texte[m.end():] if m else texte


def html_doc(md: pathlib.Path) -> str:
    entete, corps = meta(md.read_text(encoding="utf-8"))
    html = subprocess.run(["pandoc", "-f", "gfm", "-t", "html5"], input=corps, capture_output=True, text=True,
                          check=True).stdout
    return (f"<!doctype html><html lang='fr'><meta charset='utf-8'><style>{CSS}</style>"
            f"<body class='{'ids' if md.name[:3] in ('310', '311') else ''}'><header class='doc'><h1>{entete.get('titre', md.stem)}</h1><p>Agentic MBSE · PFE ECE 2026, sujet Thales · "
            f"document {entete.get('numero', '')} · {entete.get('date', '')} · {EQUIPE}</p></header>{html}</body></html>")


def html_slides(md: pathlib.Path) -> str:
    entete, corps = meta(md.read_text(encoding="utf-8"))
    pages = [p.strip() for p in corps.split("\n---slide---\n") if p.strip()]
    sections = []
    for i, page in enumerate(pages, 1):
        html = subprocess.run(["pandoc", "-f", "gfm", "-t", "html5"], input=page, capture_output=True, text=True,
                              check=True).stdout
        classe = "slide titre" if i == 1 else "slide"
        sections.append(f"<section class='{classe}'>{html}<div class='pied'>{i}/{len(pages)}</div></section>")
    return (f"<!doctype html><html lang='fr'><meta charset='utf-8'><style>{CSS_SLIDES}</style><body>"
            + "".join(sections) + "</body></html>")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--projet", required=True, help="numéro du projet, ex. #PFE27-T-3499")
    parser.add_argument("--date", default=datetime.date.today().strftime("%Y%m%d"))
    args = parser.parse_args()
    from pypdf import PdfReader
    chrome = os.getenv("CHROME") or next(filter(None, map(shutil.which, ("chromium", "chromium-browser",
                                                                         "google-chrome", "chrome"))), None)
    if not chrome:
        sys.exit("Chrome ou Chromium introuvable : définir la variable CHROME.")
    sortie = ICI / "pdf"
    sortie.mkdir(exist_ok=True)
    erreurs = []
    for md in sorted(ICI.glob("[0-9][0-9][0-9]_*.md")):
        numero = md.name[:3]
        html = html_slides(md) if numero == "315" else html_doc(md)
        temporaire = ICI / f".{md.stem}.html"
        temporaire.write_text(html, encoding="utf-8")
        pdf = sortie / f"{args.date}-{args.projet}-#{numero}.pdf"
        subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={pdf}", temporaire.as_uri()], check=True, capture_output=True)
        temporaire.unlink()
        n = len(PdfReader(pdf).pages)
        if n > LIMITES[numero]:
            erreurs.append(pdf.name)
        print(f"{pdf.name} : {n} page(s) {'OK' if n <= LIMITES[numero] else f'TROP LONG (max {LIMITES[numero]})'}")
    for numero, source in sorted(PDF_EXISTANTS.items()):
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
