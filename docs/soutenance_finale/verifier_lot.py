"""Contrôler le lot de PDF à remettre, sans modifier les fichiers.

Usage : python docs/soutenance_finale/verifier_lot.py DOSSIER
La présence des fichiers ne prouve ni le dépôt ni la validation scientifique.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re

from pypdf import PdfReader

from construire_pdf import LIMITES


def verifier(dossier: Path, projet: str) -> dict:
    erreurs = []
    documents = []
    vus = set()
    for fichier in sorted(dossier.glob('*.pdf')):
        m = re.fullmatch(r'(\d{8})-(#PFE\d+-[A-Za-z]-\d+)-#(\d{3})\.pdf', fichier.name)
        if not m:
            erreurs.append(f'Nommage non conforme : {fichier.name}')
            continue
        date, numero_projet, numero = m.groups()
        try:
            datetime.datetime.strptime(date, '%Y%m%d')
        except ValueError:
            erreurs.append(f'Date invalide : {fichier.name}')
        if numero_projet != projet:
            erreurs.append(f'Autre projet : {fichier.name}')
        if numero not in LIMITES:
            erreurs.append(f'Numéro inattendu : {numero}')
            continue
        if numero in vus:
            erreurs.append(f'Deux versions dans le lot du document {numero} : garder la version à remettre')
        vus.add(numero)
        try:
            pdf = PdfReader(fichier, strict=True)
            n = len(pdf.pages)
            if not 1 <= n <= LIMITES[numero]:
                erreurs.append(f'{numero} : {n} pages, limite {LIMITES[numero]}')
            for i, page in enumerate(pdf.pages, 1):
                if not (page.extract_text() or '').strip() and '/XObject' not in page.get('/Resources', {}):
                    erreurs.append(f'{numero}, page {i} : aucun texte ni image détecté')
            documents.append({'numero': numero, 'fichier': fichier.name, 'pages': n,
                              'limite': LIMITES[numero], 'sha256': hashlib.sha256(fichier.read_bytes()).hexdigest()})
        except Exception as exc:
            erreurs.append(f'PDF illisible {fichier.name} : {type(exc).__name__}')
    for numero in sorted(set(LIMITES) - vus):
        erreurs.append(f'Document manquant : {numero}')
    return {'projet': projet, 'documents': documents, 'erreurs': erreurs,
            'lot_complet_et_format_valide': not erreurs,
            'portee': 'Présence, nommage et pagination seulement ; relecture humaine et preuve de dépôt distinctes.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dossier', type=Path)
    parser.add_argument('--projet', default='#PFE27-T-3499')
    parser.add_argument('--rapport', type=Path)
    args = parser.parse_args()
    if not args.dossier.is_dir():
        parser.error('Dossier introuvable')
    resultat = verifier(args.dossier, args.projet)
    if args.rapport:
        args.rapport.write_text(json.dumps(resultat, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for doc in resultat['documents']:
        print(f"{doc['numero']} : {doc['pages']}/{doc['limite']} pages")
    for erreur in resultat['erreurs']:
        print(f'À CORRIGER : {erreur}')
    print(f"{len(resultat['documents'])}/15 PDF contrôlés. Le dépôt effectif reste à vérifier sur la plateforme.")
    raise SystemExit(0 if not resultat['erreurs'] else 1)


if __name__ == '__main__':
    main()
