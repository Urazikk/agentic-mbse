"""Entrée du conteneur Docker : serveur V2 en mode Docker, données dans le volume /data.

Le port publié sur l'hôte (ATELIER_MBSE_PUBLIC_PORT, 18742 par défaut) fixe les seuls Host et Origin acceptés :
http://127.0.0.1:<port> et http://localhost:<port>. L'écoute sur 0.0.0.0 reste interne au conteneur ; compose ne
publie le port que sur 127.0.0.1 de l'hôte. Aucune clé ni aucun workspace dans l'image.
"""
from __future__ import annotations

import os
import sys

PORT_INTERNE = 18741
PORT_PUBLIC = 18742
RACINE = "/data"


def port_public(valeur: str | None = None) -> int:
    texte = (os.getenv("ATELIER_MBSE_PUBLIC_PORT", "") if valeur is None else valeur).strip()
    if not texte:
        return PORT_PUBLIC
    if not texte.isdigit() or not 0 < int(texte) < 65536:
        raise SystemExit(f"ATELIER_MBSE_PUBLIC_PORT invalide : {texte!r} (port de 1 à 65535 attendu).")
    return int(texte)


def arguments() -> list[str]:
    return ["--docker", "--host", "0.0.0.0", "--port", str(PORT_INTERNE),
            "--public-port", str(port_public()), "--root", os.getenv("PFE_MBSE_ROOT") or RACINE]


def main() -> None:
    from studio.server import main as serveur
    serveur(arguments())


if __name__ == "__main__":
    sys.exit(main())
