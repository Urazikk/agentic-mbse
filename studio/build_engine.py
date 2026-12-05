"""Embarque Python et le moteur, sans dépendance à l'environnement de développement."""
from pathlib import Path
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent


def construire() -> Path:
    destination = ROOT / "build" / "distribution"
    commande = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir",
                "--name", "AtelierEngine", "--paths", str(ROOT),
                "--distpath", str(destination), "--workpath", str(ROOT / "build" / "pyinstaller"),
                "--specpath", str(ROOT / "build"), "--exclude-module", "streamlit",
                "--exclude-module", "pytest"]
    for dossier in ("cas", "orchestration/reponses_faux_llm", "studio/web"):
        commande += ["--add-data", f"{ROOT / dossier}{os.pathsep}{dossier}"]
    for paquet in ("capellambse", "langgraph", "langchain_core", "langchain_openai", "langchain_ollama"):
        commande += ["--collect-all", paquet]
    for paquet in ("langgraph-checkpoint-sqlite", "langgraph-checkpoint", "langchain-core", "openai"):
        commande += ["--copy-metadata", paquet]
    commande += [str(ROOT / "studio" / "engine_entry.py")]
    subprocess.run(commande, cwd=ROOT, check=True)
    return destination / "AtelierEngine"


if __name__ == "__main__":
    print(construire())
