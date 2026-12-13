"""Construit Atelier MBSE.app dans le dossier PFE, avec un moteur autonome facultatif."""

import argparse
import ctypes
import os
import platform
import plistlib
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

STUDIO = Path(__file__).resolve().parent
ROOT = STUDIO.parent.parent
IDENTIFIER = "fr.ece.pfe.atelier-mbse.v2"
APP_NAME = "Atelier MBSE.app"


def nettoyer_copie_capella(application: Path) -> None:
    """Retire les caches et préférences d'une copie de diffusion, pas les plugins de Capella."""
    configuration = application / "Contents/Eclipse/configuration"
    if configuration.is_dir():
        for child in configuration.iterdir():
            if child.name in {"config.ini", "org.eclipse.equinox.simpleconfigurator"}:
                continue
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child)
            else:
                child.unlink()
        simple = configuration / "org.eclipse.equinox.simpleconfigurator"
        if simple.is_dir():
            for child in simple.iterdir():
                if child.name != "bundles.info":
                    if child.is_dir() and not child.is_symlink():
                        shutil.rmtree(child)
                    else:
                        child.unlink()


def icone(dossier: Path, ressources: Path) -> None:
    """Dessine un carnet de plans isométriques aux tailles normalisées du Finder."""
    source = Image.new("RGBA", (1024, 1024))
    dessin = ImageDraw.Draw(source)
    dessin.rounded_rectangle((86, 86, 938, 938), radius=190, fill="#153F40")
    dessin.rounded_rectangle((101, 101, 923, 923), radius=176, outline="#326161", width=5)
    for y, couleur in [(596, "#7BB6A8"), (514, "#A4D1BE"), (432, "#E7EED8")]:
        dessin.polygon([(222, y), (512, y - 172), (802, y), (512, y + 172)], fill=couleur)
    dessin.line([(319, 434), (509, 321), (687, 425)], fill="#39746A", width=14, joint="curve")
    dessin.line([(325, 464), (468, 379), (576, 444), (647, 401)], fill="#39746A", width=10)
    for x, y in [(325, 464), (468, 379), (576, 444), (647, 401)]:
        dessin.ellipse((x - 13, y - 13, x + 13, y + 13), fill="#215851")
    iconset = dossier / "Atelier.iconset"
    iconset.mkdir()
    for taille in (16, 32, 128, 256, 512):
        for echelle in (1, 2):
            suffixe = "@2x" if echelle == 2 else ""
            dim = taille * echelle
            source.resize((dim, dim), Image.Resampling.LANCZOS).save(
                iconset / f"icon_{taille}x{taille}{suffixe}.png"
            )
    subprocess.run(["/usr/bin/iconutil", "-c", "icns", str(iconset), "-o", str(ressources / "Atelier.icns")],
                   check=True)


def publier(source: Path, destination: Path) -> None:
    """Échange les bundles d'un seul geste pour préserver l'installation en cas d'échec."""
    if not destination.exists():
        source.rename(destination)
        return
    with (destination / "Contents/Info.plist").open("rb") as fichier:
        if plistlib.load(fichier).get("CFBundleIdentifier") != IDENTIFIER:
            raise ValueError(f"Une autre application occupe {destination}")
    lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
    echanger = lib.renamex_np
    echanger.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
    echanger.restype = ctypes.c_int
    if echanger(os.fsencode(source), os.fsencode(destination), 2) != 0:  # RENAME_SWAP, sys/stdio.h
        errno = ctypes.get_errno()
        raise OSError(errno, os.strerror(errno), str(destination))


def construire(racine: Path, moteur: Path | None, outils: Path | None = None) -> Path:
    if platform.system() != "Darwin":
        raise RuntimeError("Cette construction nécessite macOS et les Command Line Tools Apple.")
    cible = f"{platform.machine()}-apple-macos13.0"
    racine.mkdir(parents=True, exist_ok=True)
    destination = racine / APP_NAME
    if moteur is None:
        precedent = destination / "Contents/Resources/Backend"
        if (precedent / "AtelierEngine").is_file():
            moteur = precedent
    if moteur is not None and not os.access(moteur / "AtelierEngine", os.X_OK):
        raise ValueError("Le dossier --engine doit contenir l’exécutable AtelierEngine.")
    if outils is not None and not (outils / "Capella.app/Contents/MacOS/capella").is_file():
        raise ValueError("--tools doit désigner le dossier contenant Capella.app.")
    # Le fournisseur iCloud du Bureau modifie FinderInfo pendant la construction.
    # Signer hors du dossier synchronisé, puis publier le bundle déjà vérifié.
    with tempfile.TemporaryDirectory(prefix="atelier-build-") as temporaire:
        dossier = Path(temporaire)
        bundle = dossier / APP_NAME
        macos = bundle / "Contents/MacOS"
        ressources = bundle / "Contents/Resources"
        macos.mkdir(parents=True)
        ressources.mkdir()
        subprocess.run(["xcrun", "swiftc", "-parse-as-library", "-O", "-target", cible,
                        str(STUDIO / "native/AtelierMBSE.swift"), "-o", str(macos / "AtelierMBSE")], check=True)
        plist = {
            "CFBundleIdentifier": IDENTIFIER, "CFBundleName": "Atelier MBSE",
            "CFBundleDisplayName": "Atelier MBSE", "CFBundleExecutable": "AtelierMBSE",
            "CFBundleDevelopmentRegion": "fr", "CFBundlePackageType": "APPL",
            "CFBundleShortVersionString": "2.4.0", "CFBundleVersion": "4",
            "CFBundleIconFile": "Atelier.icns", "LSMinimumSystemVersion": "13.0",
            "LSApplicationCategoryType": "public.app-category.productivity",
            "NSHighResolutionCapable": True,
        }
        with (bundle / "Contents/Info.plist").open("wb") as fichier:
            plistlib.dump(plist, fichier)
        icone(dossier, ressources)
        if moteur:
            subprocess.run(["/usr/bin/ditto", str(moteur), str(ressources / "Backend")], check=True)
        if outils:
            # Seule l'application Capella est distribuée : aucun workspace, téléchargement ou journal du poste.
            cible_outils = ressources / "Outils" / outils.name / "Capella.app"
            cible_outils.parent.mkdir(parents=True)
            subprocess.run(["/usr/bin/ditto", str(outils / "Capella.app"), str(cible_outils)], check=True)
            nettoyer_copie_capella(cible_outils)
        # Ces deux métadonnées Finder sont interdites dans les ressources signées.
        for attribute in ("com.apple.FinderInfo", "com.apple.ResourceFork"):
            subprocess.run(["/usr/bin/xattr", "-drs", attribute, str(bundle)], check=False, stderr=subprocess.DEVNULL)
        subprocess.run(["/usr/bin/codesign", "--force", "--sign", "-", str(bundle)], check=True)
        subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(bundle)], check=True)
        if bundle.stat().st_dev == racine.stat().st_dev:
            publier(bundle, destination)
        else:
            with tempfile.TemporaryDirectory(prefix=".atelier-copie-", dir=racine) as copie:
                local = Path(copie) / APP_NAME
                subprocess.run(["/usr/bin/ditto", str(bundle), str(local)], check=True)
                subprocess.run(["/usr/bin/codesign", "--verify", "--deep", str(local)], check=True)
                publier(local, destination)
        subprocess.run(["/usr/bin/codesign", "--verify", "--deep", str(destination)], check=True)
    return destination


def image_disque(application: Path, destination: Path) -> Path:
    """Paquet de diffusion autonome : app, raccourci Applications, mode d'emploi court."""
    if not (application / "Contents/Resources/Backend/AtelierEngine").is_file():
        raise ValueError("La diffusion exige un moteur embarqué ; une app de développement ne suffit pas.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="atelier-dmg-") as temporaire:
        contenu = Path(temporaire)
        subprocess.run(["/usr/bin/ditto", str(application), str(contenu / APP_NAME)], check=True)
        (contenu / "Applications").symlink_to("/Applications", target_is_directory=True)
        (contenu / "Commencer ici.txt").write_text(
            "ATELIER MBSE\n\n"
            "1. Glissez Atelier MBSE dans Applications.\n"
            "2. Ouvrez Atelier MBSE depuis Applications. Un raccourci est créé sur le Bureau.\n"
            "3. Dans Réglages, choisissez votre IA et collez votre clé, ou explorez l'exemple sans clé.\n\n"
            "Python et le moteur sont inclus. Si Capella est inclus dans ce paquet, il est préparé au premier "
            "lancement. Vos données restent dans votre compte utilisateur et survivent aux mises à jour.\n"
            "Ce paquet est une version de test signée localement, pas une diffusion Apple notariée.\n",
            encoding="utf-8")
        subprocess.run(["/usr/bin/hdiutil", "create", "-volname", "Atelier MBSE", "-srcfolder", str(contenu),
                        "-format", "UDZO", "-imagekey", "zlib-level=6", "-ov", str(destination)], check=True)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Dossier de livraison.")
    parser.add_argument("--engine", type=Path, help="Dossier onedir PyInstaller contenant AtelierEngine.")
    parser.add_argument("--tools", type=Path, help="Dossier contenant Capella.app et son module Requirements.")
    parser.add_argument("--dmg", type=Path, help="Créer aussi une image disque de distribution à cet emplacement.")
    args = parser.parse_args()
    application = construire(args.root.resolve(), args.engine.resolve() if args.engine else None,
                             args.tools.resolve() if args.tools else None)
    print(application)
    if args.dmg:
        print(image_disque(application, args.dmg.resolve()))
