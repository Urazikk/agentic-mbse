"""Lanceur Windows graphique autonome ; Python, le moteur et Capella sont livrés avec l'app."""
from __future__ import annotations

import contextlib
import html
import json
import ntpath
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

ORIGIN = "http://127.0.0.1:18741"
APP_ID = "pfe-mbse-studio"
ENGINE_VERSION = "2.3.0-preview"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def data_root() -> Path:
    """Données hors du dossier des exécutables, conservées après une mise à jour/désinstallation."""
    return Path(os.environ["LOCALAPPDATA"]) / "Atelier MBSE V2"


def windows_absolute(path) -> bool:
    """Chemin Windows absolu réel : lettre de lecteur suivie d'un séparateur (C:\\...) ou partage UNC complet
    (\\\\serveur\\partage). Règle explicite, identique sous toutes les versions de Python et tous les systèmes :
    ntpath.isabs a changé en 3.13 (« \\dossier » n'est plus absolu) et un chemin POSIX n'est jamais accepté."""
    if not isinstance(path, str) or "\x00" in path:
        return False
    drive, rest = ntpath.splitdrive(path)
    if len(drive) == 2 and drive[1] == ":" and drive[0].isascii() and drive[0].isalpha():
        return rest[:1] in ("\\", "/")
    if drive[:2] not in ("\\\\", "//"):
        return False
    parts = re.split(r"[\\/]", drive[2:])
    return len(parts) == 2 and all(parts) and parts[0] not in ("?", ".")


def extended_path(path: str) -> str:
    """Forme Win32 étendue (\\\\?\\) d'un chemin absolu : lettre de lecteur ou UNC, déjà étendu inchangé."""
    if path.startswith("\\\\?\\"):
        return path
    if not windows_absolute(path):
        raise ValueError(f"Chemin absolu attendu : {path}")
    normalized = ntpath.normpath(path)
    if normalized.startswith("\\\\"):
        return "\\\\?\\UNC\\" + normalized[2:]
    return "\\\\?\\" + normalized


def file_operations_path(path: Path) -> Path:
    """Chemin pour les seules opérations fichiers : Capella dépasse MAX_PATH (260) sans LongPathsEnabled.
    Jamais transmis au moteur ni enregistré ; inchangé hors Windows."""
    if sys.platform != "win32":
        return path
    return Path(extended_path(os.path.abspath(path)))


def prepare_tools(included: Path, root: Path) -> None:
    """Installation atomique des seuls outils livrés ; ne remplace jamais un workspace ou une clé."""
    root.mkdir(parents=True, exist_ok=True)
    tools = file_operations_path(root / "Outils")
    tools.mkdir(exist_ok=True)
    included = file_operations_path(included)
    if not included.is_dir():
        return
    for source in included.iterdir():
        if not source.is_dir() or source.name.startswith("."):
            continue
        destination = tools / source.name
        if destination.exists():
            continue
        temporary = tools / (".installation-" + source.name)
        if temporary.exists():
            shutil.rmtree(temporary)
        try:
            shutil.copytree(source, temporary)
            temporary.rename(destination)
        except Exception:
            shutil.rmtree(temporary, ignore_errors=True)
            raise


def matching_root(actual, expected: Path | str) -> bool:
    """Même dossier de données Windows (casse et séparateurs ignorés) ; un chemin relatif ou POSIX est refusé."""
    expected_text = expected if isinstance(expected, str) else str(expected.resolve())
    if not windows_absolute(actual) or not windows_absolute(expected_text):
        return False
    return ntpath.normcase(ntpath.normpath(actual)) == ntpath.normcase(ntpath.normpath(expected_text))


def valid_artifact(url: str) -> bool:
    try:
        parsed = urlsplit(url)
        return (parsed.scheme == "http" and parsed.hostname == "127.0.0.1" and parsed.port == 18741
                and not parsed.username and not parsed.password and not parsed.query
                and re.fullmatch(r"/api/sessions/[A-Za-z0-9_-]+/artifacts/[A-Za-z0-9_.-]+", parsed.path) is not None)
    except ValueError:
        return False


def reserve_download(filename: str, exports: Path) -> Path:
    """Réserve un nom sans écrasement, y compris contre un lien symbolique déjà présent."""
    name = re.split(r"[\\/]", filename)[-1]
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .") or "Livrable"
    stem, suffix = Path(name).stem[:80], Path(name).suffix[:12]
    if stem.upper() in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)),
                         *(f"LPT{i}" for i in range(10))}:
        stem = "Livrable_" + stem
    exports.mkdir(parents=True, exist_ok=True)
    index = 1
    while True:
        addition = "" if index == 1 else f" ({index})"
        path = exports / f"{stem}{addition}{suffix}"
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(descriptor)
            return path
        except FileExistsError:
            index += 1


def probe(root: Path) -> bool:
    """Une autre application sur le port n'est jamais affichée comme Atelier MBSE."""
    opener = build_opener(NoRedirect, ProxyHandler({}))
    try:
        with opener.open(ORIGIN + "/api/health", timeout=1.5) as response:
            data = json.load(response)
        if data.get("app") != APP_ID:
            raise RuntimeError("Le port 18741 est utilisé par une autre application. "
                               "Fermez-la puis relancez l'atelier.")
        if data.get("version") != ENGINE_VERSION or not matching_root(data.get("data_root"), root):
            raise RuntimeError("Une autre version de l'atelier est ouverte. Fermez l'ancienne application "
                               "Atelier MBSE, puis relancez celle-ci. Ses données resteront intactes.")
        return data.get("ready") is True
    except URLError as error:
        if getattr(error, "code", None):
            raise RuntimeError("Une autre application répond sur le port 18741.") from error
        return False
    except (ValueError, AttributeError) as error:
        raise RuntimeError("Le service du port 18741 n'est pas le moteur de l'atelier.") from error


def inherited_environment(root: Path) -> dict[str, str]:
    keep = {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "APPDATA",
            "PROGRAMFILES", "PROGRAMFILES(X86)", "COMMONPROGRAMFILES", "COMSPEC"}
    env = {key: value for key, value in os.environ.items() if key.upper() in keep}
    env.update(PFE_MBSE_ROOT=str(root), PYTHONNOUSERSITE="1", PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    return env


def page(title: str, message: str) -> str:
    return ("<!doctype html><html lang='fr'><meta charset='utf-8'><title>Atelier MBSE</title>"
            "<style>body{font:17px system-ui;background:#f8f7f3;color:#203443;margin:12vh auto;"
            "max-width:560px;padding:24px}h1{font-size:28px}p{line-height:1.6}</style>"
            f"<h1>{html.escape(title)}</h1><p>{html.escape(message)}</p></html>")


def main() -> None:
    if sys.platform != "win32":
        raise RuntimeError("Le lanceur Windows se construit et s'exécute sous Windows.")
    import webview
    from webview.menu import Menu, MenuAction, MenuSeparator

    installed = Path(sys.executable).resolve().parent
    root = data_root()
    root.mkdir(parents=True, exist_ok=True)
    process = None
    closing = False
    window = webview.create_window("Atelier MBSE · Agentic MBSE V2",
                                   html=page("Ouverture de l’atelier", "Préparation des outils inclus…"),
                                   width=1200, height=800, min_size=(700, 460), text_select=True)

    def show_folder(name=""):
        folder = root / name
        folder.mkdir(parents=True, exist_ok=True)
        os.startfile(str(folder))

    def stop():
        nonlocal closing
        closing = True
        if process is not None and process.poll() is None:
            process.terminate()
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.wait(timeout=5)

    def launch():
        nonlocal process
        try:
            prepare_tools(installed / "Outils", root)
            if closing:
                return
            if not probe(root):
                engine = installed / "Backend/AtelierEngine.exe"
                if not engine.is_file():
                    raise RuntimeError("Le moteur embarqué est absent. Réinstallez Atelier MBSE.")
                logs = root / "Donnees/Journaux"
                logs.mkdir(parents=True, exist_ok=True)
                with (logs / "atelier.log").open("ab") as log:
                    process = subprocess.Popen([str(engine), "--port", "18741"], cwd=root,
                                               env=inherited_environment(root), stdin=subprocess.DEVNULL,
                                               stdout=log, stderr=log,
                                               creationflags=subprocess.CREATE_NO_WINDOW)
                deadline = time.monotonic() + 90
                while not closing:
                    if probe(root):
                        break
                    if process.poll() is not None:
                        raise RuntimeError("Le moteur s'est arrêté. Le journal est accessible dans le menu Aide.")
                    if time.monotonic() >= deadline:
                        raise RuntimeError("Le démarrage prend trop de temps. Fermez puis relancez l'atelier.")
                    time.sleep(0.3)
            if not closing:
                window.load_url(ORIGIN)
        except Exception as error:
            if not closing:
                window.load_html(page("L’atelier n’a pas démarré", str(error)))

    # pywebview 6.2.1 ouvre sinon une boîte Enregistrer dans Téléchargements. On remplace son
    # gestionnaire WebView2, après initialisation, pour conserver les exports dans le dossier de l'atelier.
    downloads_installed = False
    download_handlers = []

    def on_download(_sender, args):
        operation = args.DownloadOperation
        if not valid_artifact(str(operation.Uri)):
            args.Cancel = True
            return
        try:
            destination = reserve_download(str(args.ResultFilePath), root / "Exports")
        except OSError:
            args.Cancel = True
            window.set_title("Enregistrement impossible · Atelier MBSE")
            return
        args.ResultFilePath = str(destination)
        args.Handled = True
        window.set_title("Enregistrement du livrable… · Atelier MBSE")

        def changed(_download, _event):
            state = str(operation.State)
            if state == "Completed":
                window.set_title("Fichier enregistré · " + destination.name + " · Atelier MBSE")
            elif state == "Interrupted":
                with contextlib.suppress(OSError):
                    destination.unlink()
                window.set_title("Téléchargement interrompu · Atelier MBSE")

        operation.StateChanged += changed
        download_handlers.append(changed)

    def install_downloads():
        from System import Action

        def configure_native():
            nonlocal downloads_installed
            if downloads_installed:
                return
            form = window.native
            core = form.webview.CoreWebView2
            core.DownloadStarting -= form.browser.on_download_starting
            core.DownloadStarting += on_download
            downloads_installed = True

        window.native.Invoke(Action(configure_native))

    window.events.loaded += install_downloads
    window.events.closed += stop
    webview.settings["ALLOW_DOWNLOADS"] = True
    webview.settings["ALLOW_FILE_URLS"] = False
    menu = [Menu("Atelier", [MenuAction("Mes analyses", lambda: window.load_url(ORIGIN + "/#/")),
                             MenuAction("Nouvelle analyse", lambda: window.load_url(ORIGIN + "/#/nouvelle")),
                             MenuAction("Réglages de l’IA", lambda: window.load_url(ORIGIN + "/#/reglages")),
                             MenuSeparator(), MenuAction("Mes exports", lambda: show_folder("Exports")),
                             MenuAction("Quitter", window.destroy)]),
            Menu("Aide", [MenuAction("Dossier de l’atelier", show_folder),
                          MenuAction("Journaux", lambda: show_folder("Donnees/Journaux"))])]
    try:
        webview.start(launch, gui="edgechromium", menu=menu, debug=False,
                      storage_path=str(root / "Donnees/Navigateur"), private_mode=True)
    finally:
        stop()


if __name__ == "__main__":
    main()
