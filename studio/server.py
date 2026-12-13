"""Serveur HTTP limité au poste, sans dépendance web supplémentaire."""
from __future__ import annotations

import argparse
import base64
import binascii
import hmac
import json
import os
import shutil
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

from studio import VERSION
from studio.service import RAPPORT_USAGE, APIError, StudioService

WEB = Path(__file__).resolve().parent / "web"
MAX_JSON = 400_000
MAX_UPLOAD = 20 * 1024 * 1024 + 64_000
# Types fixes, jamais lus dans le registre du poste : sous Windows, une association .js -> text/plain (fréquente sur
# les postes gérés) ferait refuser le script par le navigateur avec nosniff. Type inconnu : simple téléchargement.
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png",
         ".json": "application/json; charset=utf-8", ".md": "text/markdown; charset=utf-8",
         ".txt": "text/plain; charset=utf-8", ".zip": "application/zip",
         ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def _liste(valeur: str | None) -> set[str]:
    return {v.strip().lower() for v in (valeur or "").split(",") if v.strip()}


class ModeServeur:
    """Mode serveur (conteneur Docker, web app partagée) : désactivé par défaut, l'application de bureau reste
    limitée à 127.0.0.1. Réglé par l'environnement du conteneur, jamais par l'interface.

    MBSE_MODE_SERVEUR=1      écoute possible hors de 127.0.0.1 (0.0.0.0 dans le conteneur)
    MBSE_HOTES               noms d'hôte acceptés dans l'en-tête Host, séparés par des virgules (ex.
                             « mbse.intranet:8080 ») ; vide : tout nom accepté (réseau isolé ou proxy qui filtre)
    MBSE_UTILISATEUR,        authentification HTTP Basic de toute l'application, sauf /api/health ; obligatoire,
    MBSE_MOT_DE_PASSE        sauf avec MBSE_AUTH_AMONT=1
    MBSE_AUTH_AMONT=1        l'accès est contrôlé en amont (proxy, SSO de l'entreprise) : démarrage permis sans
                             identifiants. Sans l'un ni l'autre, le serveur refuse de démarrer (retour d'Oscar, 04/12 :
                             il répondait à tout le réseau, historique commun compris).
    """

    def __init__(self, environ=None):
        environ = os.environ if environ is None else environ
        self.actif = environ.get("MBSE_MODE_SERVEUR", "").strip() == "1"
        self.hotes = _liste(environ.get("MBSE_HOTES"))
        utilisateur = environ.get("MBSE_UTILISATEUR", "")
        mot_de_passe = environ.get("MBSE_MOT_DE_PASSE", "")
        if bool(utilisateur) != bool(mot_de_passe):
            raise ValueError("MBSE_UTILISATEUR et MBSE_MOT_DE_PASSE vont ensemble.")
        self.identifiants = f"{utilisateur}:{mot_de_passe}".encode() if utilisateur else None
        self.amont = environ.get("MBSE_AUTH_AMONT", "").strip() == "1"
        if self.actif and self.identifiants is None and not self.amont:
            raise ValueError("Mode serveur sans identifiants : renseignez MBSE_UTILISATEUR et MBSE_MOT_DE_PASSE dans "
                             "mbse.env, ou MBSE_AUTH_AMONT=1 si un proxy ou le SSO de l'entreprise contrôle l'accès.")

    def avertissement(self) -> str | None:
        """Accès confié à l'amont sans liste d'hôtes : une page web malveillante ouverte par un ingénieur pourrait
        joindre le serveur par rebond DNS si le proxy ne filtre pas le nom d'hôte."""
        if self.actif and self.identifiants is None:
            return ("ATTENTION : aucun identifiant (MBSE_AUTH_AMONT=1) : l'accès repose entièrement sur le proxy ou le "
                    "SSO de l'entreprise" + (" ; MBSE_HOTES est vide, tout nom d'hôte est accepté." if not self.hotes
                                             else "."))
        return None


class StudioHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, service, web=WEB, public_port=None, mode: ModeServeur | None = None):
        """Natif : 127.0.0.1 seulement. Docker (`service.runtime == "docker"`) : 0.0.0.0 permis dans le conteneur,
        Host et Origin limités au port publié sur l'hôte (`public_port`), jamais à un hôte arbitraire.
        Mode serveur (`mode.actif`, Docker seulement) : accès depuis le réseau, hôtes de MBSE_HOTES, HTTP Basic."""
        docker = getattr(service, "runtime", "desktop") == "docker"
        self.mode = mode or ModeServeur({})
        if self.mode.actif and not docker:
            raise ValueError("Le mode serveur (MBSE_MODE_SERVEUR=1) n'existe qu'en mode Docker.")
        if address[0] != "127.0.0.1" and not (docker and address[0] == "0.0.0.0"):
            raise ValueError("Le serveur du Studio doit rester sur 127.0.0.1.")
        if public_port is not None and (not docker or type(public_port) is not int or not 0 < public_port < 65536):
            raise ValueError("Le port public est réservé au mode Docker (1 à 65535).")
        if docker and public_port is None:
            raise ValueError("Le mode Docker exige le port publié sur l'hôte.")
        self.service = service
        self.web = Path(web).resolve()
        self.public_port = public_port
        super().__init__(address, StudioHandler)

    def allowed_hosts(self) -> set[str]:
        port = self.public_port or self.server_port
        return {f"127.0.0.1:{port}", f"localhost:{port}"}


class StudioHandler(BaseHTTPRequestHandler):
    server_version = "MBSE-Studio/2"

    def setup(self):
        super().setup()
        self.connection.settimeout(30)

    def log_message(self, format, *args):
        # Les journaux métier sont disponibles dans le détail de l'analyse.
        pass

    def _headers(self, status, content_type, length, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; "
                         "style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; "
                         "base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        if filename:
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + quote(filename, safe=""))
        self.end_headers()

    def _json(self, value, status=200):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self._headers(status, "application/json; charset=utf-8", len(body))
        self.wfile.write(body)

    def _check_origin(self, mutation=False):
        host = self.headers.get("Host", "")
        hosts = self.server.allowed_hosts()
        mode = self.server.mode
        if mode.actif:
            # Derrière un proxy, le nom d'hôte et le port vus par le navigateur ne sont pas ceux du conteneur :
            # MBSE_HOTES les liste (vide : tout nom accepté) ; le poste lui-même reste accepté (contrôle de santé).
            if mode.hotes and host.lower() not in mode.hotes | hosts:
                raise APIError(403, "invalid_host", "Nom d'hôte non autorisé pour ce serveur (MBSE_HOTES).")
            origins = {"http://" + host, "https://" + host}
        else:
            if host not in hosts:
                raise APIError(403, "invalid_host", "L'application est accessible uniquement sur ce poste.")
            origins = {"http://" + host}
        origin = self.headers.get("Origin")
        if origin and origin not in origins:
            raise APIError(403, "invalid_origin", "Cette requête ne provient pas de l'application locale.")
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            raise APIError(403, "invalid_origin", "Requête externe refusée.")
        if mutation and not hmac.compare_digest(self.headers.get("X-MBSE-Token", ""), self.server.service.token):
            raise APIError(403, "invalid_token", "Rechargez l'application pour renouveler la session locale.")

    def _route(self):
        path = unquote(urlsplit(self.path).path)
        if "\x00" in path or "\\" in path or any(p in {".", ".."} for p in path.split("/")):
            raise APIError(400, "invalid_path", "Chemin invalide.")
        return [p for p in path.split("/") if p]

    def _body(self, maximum):
        if self.headers.get("Transfer-Encoding"):
            raise APIError(400, "invalid_body", "Encodage de transfert non pris en charge.")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise APIError(400, "invalid_body", "Longueur de requête invalide.") from None
        if not 0 <= length <= maximum:
            raise APIError(413, "too_large", "Le contenu dépasse la taille autorisée.")
        body = self.rfile.read(length)
        if len(body) != length:
            raise APIError(400, "invalid_body", "Envoi incomplet.")
        return body

    def _json_body(self):
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            raise APIError(415, "content_type", "Un contenu JSON est attendu.")
        try:
            value = json.loads(self._body(MAX_JSON))
        except (UnicodeDecodeError, ValueError):
            raise APIError(400, "invalid_json", "Le contenu JSON est invalide.") from None
        if not isinstance(value, dict):
            raise APIError(400, "invalid_json", "Un objet JSON est attendu.")
        return value

    def _upload(self):
        content_type = self.headers.get("Content-Type", "")
        if not content_type.startswith("multipart/form-data;"):
            raise APIError(415, "content_type", "Un dépôt multipart/form-data est attendu.")
        body = self._body(MAX_UPLOAD)
        message = BytesParser(policy=default).parsebytes(
            ("Content-Type: " + content_type + "\r\nMIME-Version: 1.0\r\n\r\n").encode() + body)
        if not message.is_multipart():
            raise APIError(400, "invalid_upload", "Dépôt de fichiers incomplet.")
        files, text = [], ""
        for part in message.iter_parts():
            name = part.get_param("name", header="content-disposition")
            data = part.get_payload(decode=True) or b""
            filename = part.get_filename()
            if filename is not None and name in {"files", "file", "files[]"}:
                files.append((filename, data))
            elif name == "text" and filename is None:
                try:
                    text = data.decode("utf-8")
                except UnicodeDecodeError:
                    raise APIError(400, "invalid_text", "Le texte doit être encodé en UTF-8.") from None
            else:
                raise APIError(400, "invalid_upload", "Champ de dépôt inconnu.")
        return self.server.service.upload(files, text)

    def _file(self, path, download=False, filename=None):
        if not path.is_file():
            raise APIError(404, "not_found", "Fichier introuvable.")
        content_type = TYPES.get(path.suffix.lower(), "application/octet-stream")
        with path.open("rb") as source:
            self._headers(200, content_type, path.stat().st_size, (filename or path.name) if download else None)
            shutil.copyfileobj(source, self.wfile)

    def do_GET(self):
        self._handle(False)

    def do_POST(self):
        self._handle(True)

    def _authentifie(self) -> bool:
        """HTTP Basic du mode serveur : comparaison à temps constant, aucun identifiant journalisé."""
        attendus = self.server.mode.identifiants
        if attendus is None:
            return True
        schema, _, valeur = self.headers.get("Authorization", "").partition(" ")
        try:
            recus = base64.b64decode(valeur.strip(), validate=True) if schema.lower() == "basic" else b""
        except (binascii.Error, ValueError):
            recus = b""
        return hmac.compare_digest(recus, attendus)

    def _refuser_authentification(self):
        body = json.dumps({"error": {"code": "unauthorized", "message": "Identifiants requis."}}).encode()
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Agentic MBSE", charset="UTF-8"')
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _handle(self, mutation):
        try:
            if urlsplit(self.path).path != "/api/health" and not self._authentifie():
                return self._refuser_authentification()
            self._check_origin(mutation)
            parts = self._route()
            service = self.server.service
            if mutation:
                if parts == ["api", "uploads"]:
                    return self._json(self._upload(), 201)
                data = self._json_body()
                if parts in (["api", "config"], ["api", "config", "llm"]):
                    return self._json(service.configure(data))
                if parts == ["api", "config", "test"]:
                    return self._json(service.test_connection(data))
                if parts == ["api", "sessions"]:
                    return self._json(service.create_session(data), 202)
                if parts == ["api", "commands"]:
                    return self._json(service.command(data))
                if parts == ["api", "usage-report"]:
                    return self._json(service.usage_report(data))
                if len(parts) == 4 and parts[:2] == ["api", "sessions"] and parts[3] == "revise":
                    return self._json(service.revise(parts[2], data), 202)
                if len(parts) == 4 and parts[:2] == ["api", "sessions"] and parts[3] == "capella":
                    return self._json(service.validate_capella(parts[2], data), 202)
                if len(parts) == 4 and parts[:2] == ["api", "sessions"] and parts[3] in {"decision", "resume"}:
                    return self._json(service.decide(parts[2], data, resume=parts[3] == "resume"), 202)
            else:
                if parts == ["api", "health"]:
                    sante = {"app": "pfe-mbse-studio", "version": VERSION, "ready": True}
                    if not self.server.mode.actif:  # lu par le lanceur du poste ; jamais exposé par un serveur
                        sante["data_root"] = str(service.base.resolve())
                    return self._json(sante)
                if parts == ["api", "config"]:
                    return self._json(service.config())
                if parts == ["api", "agents"]:
                    query = parse_qs(urlsplit(self.path).query)
                    if set(query) - {"session_id"} or len(query.get("session_id", [])) > 1:
                        raise APIError(400, "invalid_fields", "Seul le paramètre session_id est accepté.")
                    return self._json(service.agents(query.get("session_id", [None])[0]))
                if parts == ["api", "sessions"]:
                    return self._json(service.list_sessions())
                if len(parts) == 3 and parts[:2] == ["api", "sessions"]:
                    return self._json(service.detail(parts[2]))
                if len(parts) == 3 and parts[:2] == ["api", "jobs"]:
                    return self._json(service.job(parts[2]))
                if parts[:4] == ["api", "sessions", RAPPORT_USAGE, "artifacts"] and len(parts) == 5:
                    path, filename = service.usage_report_file(parts[4])
                    return self._file(path, download=True, filename=filename)
                if len(parts) == 5 and parts[:2] == ["api", "sessions"] and parts[3] == "artifacts":
                    return self._file(service.artifact(parts[2], parts[4]), download=True)
                if not parts or parts[0] != "api":
                    path = (self.server.web / ("/".join(parts) or "index.html")).resolve()
                    if not path.is_relative_to(self.server.web):
                        raise APIError(400, "invalid_path", "Chemin invalide.")
                    return self._file(path)
            raise APIError(404, "not_found", "Route introuvable.")
        except APIError as error:
            self._json({"error": {"code": error.code, "message": error.message}}, error.status)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        except Exception:
            self._json({"error": {"code": "internal_error",
                                  "message": "Une erreur locale a empêché cette opération."}}, 500)


def arguments(argv=None):
    parser = argparse.ArgumentParser(description="Agentic MBSE V2 — serveur local")
    parser.add_argument("--port", type=int, default=18741)
    parser.add_argument("--root", type=Path, default=None)
    parser.add_argument("--docker", action="store_true",
                        help="mode conteneur : écoute sur --host, Host/Origin limités au port publié --public-port")
    parser.add_argument("--host", default="127.0.0.1", help="0.0.0.0 permis seulement avec --docker")
    parser.add_argument("--public-port", type=int, default=None,
                        help="port publié sur l'hôte (127.0.0.1:<port>), mode Docker uniquement")
    args = parser.parse_args(argv)
    if not args.docker and (args.host != "127.0.0.1" or args.public_port is not None):
        parser.error("--host et --public-port exigent --docker ; le mode natif reste sur 127.0.0.1.")
    if args.docker:
        if args.host not in {"0.0.0.0", "127.0.0.1"}:
            parser.error("--host accepte 0.0.0.0 (conteneur) ou 127.0.0.1.")
        if args.public_port is None:
            args.public_port = 18742
        if not 0 < args.public_port < 65536:
            parser.error("--public-port attend un port de 1 à 65535.")
    return args


def main(argv=None):
    args = arguments(argv)
    try:
        mode = ModeServeur() if args.docker else ModeServeur({})
    except ValueError as erreur:   # réglage de mbse.env : message lisible dans « docker logs », sans trace Python
        raise SystemExit(f"[ERREUR] {erreur}") from None
    service = StudioService(args.root, runtime="docker" if args.docker else "desktop")
    try:
        server = StudioHTTPServer((args.host, args.port), service, public_port=args.public_port, mode=mode)
    except (OSError, ValueError):
        service.close()
        raise
    if mode.actif:
        acces = "identifiants HTTP Basic" if mode.identifiants else "sans authentification de l'application"
        print(f"Agentic MBSE V2 (Docker, mode serveur) : port {args.public_port} de l'hôte ({acces})", flush=True)
        if avertissement := mode.avertissement():
            print(avertissement, flush=True)
    elif args.docker:
        print(f"Agentic MBSE V2 (Docker) : http://127.0.0.1:{args.public_port}", flush=True)
    else:
        print(f"Agentic MBSE V2 : http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        service.close()


if __name__ == "__main__":
    main()
