"""Paquet Docker hors registre : image (docker save, gzip) + compose.dist.yaml + scripts + guide + SHA256SUMS.txt.

  python V2/docker/paquet_docker.py --sortie build/docker-paquet
Côté destinataire : vérifier SHA256SUMS.txt, puis Demarrer-Atelier-MBSE-Docker.cmd
(docker load -i recharge la version du paquet à chaque lancement) ;
ou à la main : docker load -i atelier-mbse-v2-image.tar.gz puis
docker compose -f compose.dist.yaml up -d --no-build. Aucun registre (GHCR) ni droit d'écriture de paquets.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
IMAGE = "atelier-mbse-v2:docker-preview"
ARCHIVE = "atelier-mbse-v2-image.tar.gz"
NOM = "atelier-mbse-v2-docker"
FICHIERS = ["compose.dist.yaml", "Demarrer-Atelier-MBSE-Docker.cmd", "Arreter-Atelier-MBSE-Docker.cmd",
            "demarrer-docker.sh", "arreter-docker.sh", "smoke_docker.py", "LISEZMOI.md"]


def copier_scripts(destination: Path) -> None:
    for nom in FICHIERS:
        cible = destination / nom
        shutil.copy2(ICI / nom, cible)
        if nom.endswith(".cmd"):   # cmd.exe lit mal un script en LF : CRLF forcé, quel que soit le checkout
            texte = cible.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            cible.write_bytes(texte)
        if nom.endswith(".sh"):
            cible.write_bytes(cible.read_bytes().replace(b"\r\n", b"\n"))
            cible.chmod(0o755)


def sauver_image(image: str, cible: Path) -> None:
    """docker save en flux vers gzip ; --platform linux/amd64 si le moteur le permet (magasin containerd)."""
    for commande in (["docker", "save", "--platform", "linux/amd64", image], ["docker", "save", image]):
        with subprocess.Popen(commande, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as processus, \
                gzip.open(cible, "wb", compresslevel=6) as sortie:
            shutil.copyfileobj(processus.stdout, sortie, 1024 * 1024)
            erreur = processus.stderr.read().decode(errors="replace")
        if processus.returncode == 0:
            return
        print(f"{' '.join(commande)} : {erreur.strip()}", file=sys.stderr)
    raise SystemExit(f"Impossible d'enregistrer l'image {image}.")


def empreintes(dossier: Path) -> Path:
    lignes = []
    for fichier in sorted(p for p in dossier.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt"):
        h = hashlib.sha256()
        with fichier.open("rb") as f:
            for bloc in iter(lambda: f.read(1024 * 1024), b""):
                h.update(bloc)
        lignes.append(f"{h.hexdigest()}  {fichier.name}")
    somme = dossier / "SHA256SUMS.txt"
    somme.write_text("\n".join(lignes) + "\n", encoding="utf-8", newline="\n")
    return somme


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sortie", type=Path, default=ICI.parent.parent / "build" / "docker-paquet")
    parser.add_argument("--image", default=IMAGE)
    parser.add_argument("--sans-image", action="store_true", help="scripts et empreintes seulement (tests)")
    args = parser.parse_args(argv)
    dossier = args.sortie.resolve() / NOM
    dossier.mkdir(parents=True, exist_ok=False)
    copier_scripts(dossier)
    if not args.sans_image:
        info = json.loads(subprocess.check_output(["docker", "image", "inspect", args.image], text=True))[0]
        if (info["Os"], info["Architecture"]) != ("linux", "amd64"):
            raise SystemExit("Le paquet Windows exige une image linux/amd64.")
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ICI, text=True).strip()
        subprocess.run(["git", "diff", "--exit-code", "HEAD", "--"], cwd=ICI.parent.parent, check=True,
                       stdout=subprocess.DEVNULL)
        revision = (info["Config"].get("Labels") or {}).get("org.opencontainers.image.revision")
        if revision != commit:
            raise SystemExit("Reconstruisez avec ATELIER_MBSE_REVISION égal au commit courant avant de distribuer.")
        (dossier / "manifest.json").write_text(json.dumps({
            "image": args.image, "image_id": info["Id"], "platform": "linux/amd64", "source_commit": commit,
            "runtime": "docker", "capella_native": False}, indent=2) + "\n", encoding="utf-8")
        sauver_image(args.image, dossier / ARCHIVE)
    print(empreintes(dossier).read_text(encoding="utf-8"), end="")
    print(dossier)
    return 0


if __name__ == "__main__":
    sys.exit(main())
