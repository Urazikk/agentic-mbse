"""Construit le lanceur Windows et l'installeur complet sans Python à installer chez l'utilisateur."""
from __future__ import annotations

import argparse
from pathlib import Path
import platform
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent


def make_icon(path: Path) -> None:
    image = Image.new("RGBA", (256, 256))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((8, 8, 248, 248), radius=48, fill="#153F40")
    for y, color in [(164, "#7BB6A8"), (138, "#A4D1BE"), (112, "#E7EED8")]:
        draw.polygon([(45, y), (128, y - 49), (211, y), (128, y + 49)], fill=color)
    image.save(path, sizes=[(16, 16), (32, 32), (48, 48), (128, 128), (256, 256)])


def build(engine: Path, capella: Path, bootstrapper: Path, compiler: Path) -> Path:
    if platform.system() != "Windows":
        raise RuntimeError("Le paquet Windows doit être construit sur Windows (voir le workflow dédié).")
    if not (engine / "AtelierEngine.exe").is_file():
        raise ValueError("Le moteur Windows embarqué est absent.")
    if not (capella / "capella.exe").is_file() or not list(capella.rglob("org.polarsys.capella.vp.requirements_*.jar")):
        raise ValueError("Capella Windows et Requirements doivent être présents avant le packaging.")
    if not bootstrapper.is_file() or not compiler.is_file():
        raise ValueError("Le programme WebView2 vérifié et le compilateur Inno Setup sont requis.")
    # Contrôle Authenticode du bootstrapper avant de le redistribuer. Aucun script distant n'est exécuté.
    verification = ROOT / "studio/packaging/verify_microsoft.ps1"
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(verification),
                    "-Path", str(bootstrapper)], check=True)
    distribution = ROOT / "build/windows"
    distribution.mkdir(parents=True, exist_ok=True)
    icon = distribution / "Atelier.ico"
    make_icon(icon)
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--windowed",
                    "--name", "Atelier MBSE", "--icon", str(icon), "--collect-all", "webview",
                    "--distpath", str(distribution), "--workpath", str(ROOT / "build/windows-work"),
                    "--specpath", str(ROOT / "build"), str(ROOT / "studio/native/windows_launcher.py")],
                   cwd=ROOT, check=True)
    payload = distribution / "Atelier MBSE"
    shutil.copytree(engine, payload / "Backend", dirs_exist_ok=True)
    shutil.copytree(capella, payload / "Outils/Capella-7.0.1-Windows", dirs_exist_ok=True)
    output = ROOT / "build/installers"
    output.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(compiler), f"/DPayload={payload}", f"/DOutput={output}",
                    f"/DBootstrapper={bootstrapper}", str(ROOT / "studio/packaging/atelier-windows.iss")], check=True)
    installer = output / "Atelier-MBSE-Windows-x64-Setup.exe"
    if not installer.is_file():
        raise RuntimeError("Inno Setup n'a pas produit l'installeur attendu.")
    return installer


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--capella", type=Path, required=True)
    parser.add_argument("--webview2", type=Path, required=True)
    parser.add_argument("--iscc", type=Path, required=True)
    args = parser.parse_args()
    print(build(args.engine.resolve(), args.capella.resolve(), args.webview2.resolve(), args.iscc.resolve()))
