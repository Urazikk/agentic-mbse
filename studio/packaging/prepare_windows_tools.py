"""Prépare Capella et Requirements depuis les archives officielles épinglées, au moment du build."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import stat
import tempfile
from urllib.request import urlopen
import zipfile

MANIFEST = Path(__file__).with_name("tools-manifest.json")


def download_verified(item: dict, cache: Path) -> Path:
    cache.mkdir(parents=True, exist_ok=True)
    destination = cache / item["url"].rsplit("/", 1)[1]

    def digest(path):
        with path.open("rb") as source:
            return hashlib.file_digest(source, "sha512").hexdigest()

    if destination.is_file() and digest(destination) == item["sha512"]:
        return destination
    temporary = destination.with_suffix(destination.suffix + ".part")
    try:
        with urlopen(item["url"], timeout=90) as response, temporary.open("wb") as output:
            shutil.copyfileobj(response, output, length=1024 * 1024)
        if digest(temporary) != item["sha512"]:
            raise ValueError(f"Empreinte inattendue pour {destination.name} ; archive refusée.")
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


def extract_zip(archive: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as source:
        items = source.infolist()
        if len(items) > 50_000 or sum(x.file_size for x in items) > 4 * 1024 ** 3:
            raise ValueError("Archive trop volumineuse.")
        for item in items:
            path = PurePosixPath(item.filename)
            # ZipInfo normalise les antislashs en slashs sur Windows : contrôler aussi le nom brut.
            if (path.is_absolute() or ".." in path.parts or "\\" in item.orig_filename
                    or any(":" in part for part in path.parts)
                    or stat.S_ISLNK(item.external_attr >> 16)):
                raise ValueError("Chemin non autorisé dans l'archive.")
        source.extractall(destination)


def prepare(destination: Path, cache: Path) -> Path:
    entries = json.loads(MANIFEST.read_text(encoding="utf-8"))
    archive = download_verified(entries["capella_windows"], cache)
    requirements = download_verified(entries["requirements"], cache)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise ValueError("La destination des outils existe déjà ; choisir un nouveau dossier de build.")
    with tempfile.TemporaryDirectory(prefix="capella-build-", dir=destination.parent) as temporary:
        extracted = Path(temporary)
        extract_zip(archive, extracted / "capella")
        candidates = list((extracted / "capella").rglob("capella.exe"))
        if len(candidates) != 1:
            raise ValueError("L'archive Capella ne contient pas une installation Windows unique.")
        home = candidates[0].parent
        extract_zip(requirements, home / "dropins")
        if not list((home / "dropins").rglob("org.polarsys.capella.vp.requirements_*.jar")):
            raise ValueError("Module Requirements absent de l'archive.")
        home.rename(destination)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cache", type=Path, default=Path("build/downloads"))
    args = parser.parse_args()
    print(prepare(args.output.resolve(), args.cache.resolve()))
