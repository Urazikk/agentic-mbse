"""Smoke réel de la web app serveur (paquet extrait ou dépôt), sans clé API ni réseau sortant.

Le conteneur tourne déjà (demarrer-serveur.sh) avec des identifiants dans mbse.env. Vérifie : santé sans
identifiant ni chemin des données, 401 sans identifiants ou avec de mauvais, hôte inconnu refusé, LLM imposé
s'il est configuré, puis les trois exemples enregistrés jusqu'à l'export, accord humain compris.

  python smoke_serveur.py --url http://127.0.0.1:8080 --utilisateur ingenieur --mot-de-passe ...
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
import time
import urllib.error
import urllib.request


class Client:
    def __init__(self, url: str, utilisateur: str, mot_de_passe: str):
        self.url = url.rstrip("/")
        self.auth = "Basic " + base64.b64encode(f"{utilisateur}:{mot_de_passe}".encode()).decode()
        self.jeton = None

    def appel(self, chemin, donnees=None, auth=True, entetes=None):
        entetes = dict(entetes or {})
        if auth:
            entetes["Authorization"] = self.auth
        if self.jeton:
            entetes["X-MBSE-Token"] = self.jeton
        corps = None
        if donnees is not None:
            corps, entetes["Content-Type"] = json.dumps(donnees).encode(), "application/json"
        requete = urllib.request.Request(self.url + chemin, corps, entetes)
        try:
            with urllib.request.urlopen(requete, timeout=60) as reponse:
                return reponse.status, json.loads(reponse.read() or b"{}")
        except urllib.error.HTTPError as erreur:
            return erreur.code, {}

    def tache(self, reponse, delai=180):
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            _, job = self.appel(f"/api/jobs/{reponse['job_id']}")
            if job.get("state") in {"done", "failed"}:
                if job["state"] != "done":
                    raise SystemExit(f"[ECHEC] tâche du moteur en échec : {job}")
                return job["session_id"]
            time.sleep(0.5)
        raise SystemExit("[ECHEC] tâche du moteur trop longue")


def verifier(condition, message):
    if not condition:
        raise SystemExit(f"[ECHEC] {message}")
    print(f"[OK] {message}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--utilisateur", required=True)
    parser.add_argument("--mot-de-passe", required=True)
    args = parser.parse_args(argv)
    client = Client(args.url, args.utilisateur, args.mot_de_passe)
    statut, sante = client.appel("/api/health", auth=False)
    verifier(statut == 200 and sante.get("ready") is True and "data_root" not in sante,
             "santé sans identifiant, sans chemin des données")
    verifier(client.appel("/api/config", auth=False)[0] == 401, "401 sans identifiants")
    mauvais = Client(args.url, args.utilisateur, args.mot_de_passe + "x")
    verifier(mauvais.appel("/api/config")[0] == 401, "401 avec un mauvais mot de passe")
    verifier(client.appel("/api/config", entetes={"Host": "hote-inconnu.exemple"})[0] == 403, "hôte inconnu refusé")
    statut, config = client.appel("/api/config")
    verifier(statut == 200 and config["capabilities"] == {"runtime": "docker", "capella_native": False},
             "configuration Docker, Capella hors du conteneur")
    if config.get("settings_locked"):
        verifier({p["id"] for p in config["providers"]} == {"faux", "custom"}, "LLM imposé : réglages verrouillés")
    client.jeton = config["csrf_token"]
    for cas in config["demo_cases"]:
        debut = time.monotonic()
        identifiant = client.tache(client.appel("/api/sessions", {"case_id": cas["id"], "provider": "faux"})[1])
        detail = client.appel(f"/api/sessions/{identifiant}")[1]
        verifier(detail["status"] == "awaiting_review", f"{cas['id']} : proposition en attente d'accord")
        client.tache(client.appel(f"/api/sessions/{identifiant}/decision",
                                  {"verdict": "accord", "revision": detail["revision"]})[1])
        detail = client.appel(f"/api/sessions/{identifiant}")[1]
        noms = {a["name"] for a in detail["artifacts"]}
        verifier(detail["status"] == "exported" and {"specification.docx", "etat_approuve.json"} <= noms,
                 f"{cas['id']} ({detail['scenario']}) exporté en {time.monotonic() - debut:.0f} s : "
                 + ", ".join(sorted(noms)))
    print("Smoke serveur réussi.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
