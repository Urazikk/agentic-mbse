"""Prépare le Capella Intel officiel et Requirements pour le paquet macOS Intel."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import tarfile
import tempfile

from studio.packaging.prepare_windows_tools import MANIFEST, download_verified, extract_zip


def extract_tar(archive: Path, destination: Path) -> None:
    """Le filtre data refuse les chemins sortants, périphériques et liens vers l'extérieur."""
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:gz") as source:
        members = source.getmembers()
        if len(members) > 50_000 or sum(x.size for x in members) > 4 * 1024 ** 3:
            raise ValueError("Archive trop volumineuse.")
        for item in members:
            tarfile.data_filter(item, str(destination))
        source.extractall(destination, members=members, filter="data")


def prepare(destination: Path, cache: Path) -> Path:
    entries = json.loads(MANIFEST.read_text(encoding="utf-8"))
    archive = download_verified(entries["capella_macos_intel"], cache)
    requirements = download_verified(entries["requirements"], cache)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise ValueError("La destination des outils existe déjà ; choisir un nouveau dossier de build.")
    with tempfile.TemporaryDirectory(prefix="capella-build-", dir=destination.parent) as temporary:
        extracted = Path(temporary)
        extract_tar(archive, extracted / "capella")
        candidates = list((extracted / "capella").rglob("Capella.app"))
        if len(candidates) != 1:
            raise ValueError("L'archive Capella ne contient pas une application macOS unique.")
        application = candidates[0]
        if not (application / "Contents/MacOS/capella").is_file():
            raise ValueError("L'exécutable Capella est absent.")
        dropins = application / "Contents/Eclipse/dropins"
        extract_zip(requirements, dropins)
        if not list(dropins.rglob("org.polarsys.capella.vp.requirements_*.jar")):
            raise ValueError("Module Requirements absent de l'archive.")
        destination.mkdir()
        application.rename(destination / "Capella.app")
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cache", type=Path, default=Path("build/downloads"))
    args = parser.parse_args()
    print(prepare(args.output.resolve(), args.cache.resolve()))
