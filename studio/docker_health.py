"""Healthcheck du conteneur : GET /api/health en interne, avec le Host public autorisé (jamais un Host libre)."""
from __future__ import annotations

import http.client
import json
import sys

from studio.docker_entry import PORT_INTERNE, port_public


def verifier(port_interne: int = PORT_INTERNE, delai: float = 4.0) -> bool:
    connexion = http.client.HTTPConnection("127.0.0.1", port_interne, timeout=delai)
    try:
        connexion.request("GET", "/api/health", headers={"Host": f"127.0.0.1:{port_public()}"})
        reponse = connexion.getresponse()
        corps = json.loads(reponse.read() or b"{}")
        return reponse.status == 200 and corps.get("ready") is True and corps.get("app") == "pfe-mbse-studio"
    except (OSError, ValueError):
        return False
    finally:
        connexion.close()


if __name__ == "__main__":
    sys.exit(0 if verifier() else 1)
