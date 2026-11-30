"""Garanties de distribution : données séparées, copies non destructives, archives contrôlées."""
import hashlib
import io
import json
import os
import tarfile
import zipfile

import pytest

from studio.build_macos import image_disque, nettoyer_copie_capella
from studio.native import windows_launcher
from studio.native.windows_launcher import (data_root, inherited_environment, matching_root, prepare_tools,
                                           reserve_download, valid_artifact)
from studio.packaging import prepare_windows_tools as packages
from studio.packaging.prepare_macos_tools import extract_tar


def test_data_root_and_environment_exclude_repository_and_api_keys(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("MISTRAL_API_KEY", "secret-not-distributed")
    monkeypatch.setenv("GEMINI_API_KEY", "secret-not-distributed")
    monkeypatch.setenv("PYTHONPATH", "/private/development/repo")
    monkeypatch.setenv("SYSTEMROOT", "C:\\Windows")
    root = data_root()
    assert root == tmp_path / "Atelier MBSE V2"
    env = inherited_environment(root)
    assert env["SYSTEMROOT"] == "C:\\Windows"
    assert env["PFE_MBSE_ROOT"] == str(root)
    assert not {"GEMINI_API_KEY", "MISTRAL_API_KEY", "PYTHONPATH"} & env.keys()


def test_tools_copy_preserves_existing_data_and_tools(tmp_path):
    included, root = tmp_path / "included", tmp_path / "user"
    (included / "Capella").mkdir(parents=True)
    (included / "Capella/capella.exe").write_text("program")
    (root / "Donnees").mkdir(parents=True)
    secret = root / "Donnees/config.env"
    secret.write_text("private")
    prepare_tools(included, root)
    assert (root / "Outils/Capella/capella.exe").read_text() == "program"
    (root / "Outils/Capella/capella.exe").write_text("user version")
    prepare_tools(included, root)
    assert (root / "Outils/Capella/capella.exe").read_text() == "user version"
    assert secret.read_text() == "private"


def test_partial_tools_copy_never_becomes_a_valid_installation(tmp_path, monkeypatch):
    included, root = tmp_path / "included", tmp_path / "user"
    (included / "Capella").mkdir(parents=True)

    def broken_copy(source, destination):
        destination.mkdir()
        (destination / "partial").write_text("incomplete")
        raise OSError("disk full")

    monkeypatch.setattr("studio.native.windows_launcher.shutil.copytree", broken_copy)
    with pytest.raises(OSError, match="disk full"):
        prepare_tools(included, root)
    assert not (root / "Outils/Capella").exists()
    assert not list((root / "Outils").iterdir())


@pytest.mark.parametrize("path, expected", [
    ("C:\\Users\\a\\..\\Atelier MBSE V2\\Outils", "\\\\?\\C:\\Users\\Atelier MBSE V2\\Outils"),
    ("d:/Outils/./Capella", "\\\\?\\d:\\Outils\\Capella"),
    ("\\\\serveur\\partage\\x\\..\\Outils", "\\\\?\\UNC\\serveur\\partage\\Outils"),
    ("\\\\?\\C:\\deja\\..\\etendu", "\\\\?\\C:\\deja\\..\\etendu"),
    ("\\\\?\\UNC\\serveur\\partage\\Outils", "\\\\?\\UNC\\serveur\\partage\\Outils")])
def test_windows_extended_paths_for_drive_letters_and_unc(path, expected):
    assert windows_launcher.extended_path(path) == expected


@pytest.mark.parametrize("path", ["Outils\\Capella", "\\sans\\lecteur", "C:relatif"])
def test_windows_extended_paths_refuse_relative_paths(path):
    with pytest.raises(ValueError, match="Chemin absolu"):
        windows_launcher.extended_path(path)


@pytest.mark.skipif(os.name != "nt", reason="MAX_PATH réel seulement sous Windows")
def test_windows_tools_copy_beyond_max_path_with_resume_and_cleanup(tmp_path, monkeypatch):
    included, root = tmp_path / "included", tmp_path / "user"
    deep = "/".join(["plugins_org.polarsys.capella.core.sirius.analysis_7.0.1"] * 6)
    extended = windows_launcher.file_operations_path
    source = extended(included / "Capella" / deep)
    source.mkdir(parents=True)
    (source / "plugin.jar").write_text("jar")
    assert len(str(root / "Outils/Capella" / deep / "plugin.jar")) > 260
    leftover = extended(root / "Outils/.installation-Capella" / deep)
    leftover.mkdir(parents=True)
    (leftover / "partial").write_text("interrupted")
    original_copy = windows_launcher.shutil.copytree

    def broken_copy(source, destination):
        # copytree se rappelle récursivement : le patch simule seulement l’échec de la copie extérieure.
        monkeypatch.setattr(windows_launcher.shutil, "copytree", original_copy)
        original_copy(source, destination)
        raise OSError("disk full")

    monkeypatch.setattr(windows_launcher.shutil, "copytree", broken_copy)
    with pytest.raises(OSError, match="disk full"):
        prepare_tools(included, root)
    assert not list((root / "Outils").iterdir())
    monkeypatch.setattr(windows_launcher.shutil, "copytree", original_copy)
    prepare_tools(included, root)
    copied = extended(root / "Outils/Capella" / deep / "plugin.jar")
    assert copied.read_text() == "jar"
    copied.write_text("user version")
    prepare_tools(included, root)
    assert copied.read_text() == "user version"
    assert [path.name for path in (root / "Outils").iterdir()] == ["Capella"]
    assert inherited_environment(root)["PFE_MBSE_ROOT"] == str(root)


@pytest.mark.parametrize("name", ["../escape", "/absolute", "C:/Windows/escape", "dir\\escape"])
def test_archive_paths_are_validated_before_any_extraction(tmp_path, name):
    archive = tmp_path / "tools.zip"
    with zipfile.ZipFile(archive, "w") as output:
        output.writestr("safe/file", "first")
        item = zipfile.ZipInfo()
        # Produire réellement le nom malformé ; ZipInfo(name) le normaliserait sur Windows.
        item.filename = item.orig_filename = name
        output.writestr(item, "bad")
    with pytest.raises(ValueError, match="Chemin"):
        packages.extract_zip(archive, tmp_path / "out")
    assert not list((tmp_path / "out").iterdir())


def test_download_checksum_rejects_replaced_archive(tmp_path, monkeypatch):
    monkeypatch.setattr(packages, "urlopen", lambda *a, **k: io.BytesIO(b"unexpected"))
    item = {"url": "https://download.eclipse.org/example.zip", "sha512": hashlib.sha512(b"expected").hexdigest()}
    with pytest.raises(ValueError, match="Empreinte"):
        packages.download_verified(item, tmp_path)
    assert not list(tmp_path.iterdir())


def test_raw_zip_name_is_checked_even_after_windows_normalization(tmp_path, monkeypatch):
    archive = tmp_path / "windows-name.zip"
    with zipfile.ZipFile(archive, "w") as output:
        item = zipfile.ZipInfo()
        item.filename = item.orig_filename = "dir\\escape"
        output.writestr(item, "malformed")
    monkeypatch.setattr(zipfile.os, "sep", "\\")
    with zipfile.ZipFile(archive) as source:
        assert source.infolist()[0].filename == "dir/escape"
        assert source.infolist()[0].orig_filename == "dir\\escape"
    with pytest.raises(ValueError, match="Chemin"):
        packages.extract_zip(archive, tmp_path / "out")


def test_verified_cached_archive_is_reused_without_network(tmp_path, monkeypatch):
    archive = tmp_path / "example.zip"
    archive.write_bytes(b"verified")
    item = {"url": "https://download.eclipse.org/example.zip", "sha512": hashlib.sha512(b"verified").hexdigest()}
    monkeypatch.setattr(packages, "urlopen", lambda *a, **k: pytest.fail("No network for verified cache"))
    assert packages.download_verified(item, tmp_path) == archive


def test_distribution_removes_capella_history_but_keeps_plugins(tmp_path):
    app = tmp_path / "Capella.app"
    configuration = app / "Contents/Eclipse/configuration"
    for name in ["config.ini", ".settings/org.eclipse.ui.ide.prefs", "org.eclipse.osgi/cache",
                 "org.eclipse.equinox.simpleconfigurator/bundles.info",
                 "org.eclipse.equinox.simpleconfigurator/.baseBundlesInfoTimestamp"]:
        path = configuration / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name)
    plugin = app / "Contents/Eclipse/plugins/requirement.jar"
    plugin.parent.mkdir()
    plugin.write_text("plugin")
    nettoyer_copie_capella(app)
    assert plugin.is_file()
    assert sorted(x.relative_to(configuration).as_posix() for x in configuration.rglob("*") if x.is_file()) == [
        "config.ini", "org.eclipse.equinox.simpleconfigurator/bundles.info"]


def test_distribution_refuses_app_that_still_requires_development_python(tmp_path):
    with pytest.raises(ValueError, match="moteur embarqué"):
        image_disque(tmp_path / "development.app", tmp_path / "installer.dmg")
    assert not (tmp_path / "installer.dmg").exists()


def test_windows_health_root_ignores_case_but_not_another_installation():
    # Vrais chemins Windows, comparés par une règle explicite : même résultat sous Linux, macOS et Windows, avec
    # Python 3.11 à 3.13 (ntpath.isabs a changé en 3.13), sans dépendre d'un tmp_path POSIX.
    expected = "C:\\Users\\Ingenieur\\AppData\\Local\\Atelier MBSE V2"
    assert matching_root(expected.upper(), expected)
    assert matching_root("c:/users/ingenieur/appdata/local/Atelier MBSE V2/", expected)
    assert matching_root("C:\\Users\\Ingenieur\\AppData\\Local\\Temp\\..\\Atelier MBSE V2", expected)
    unc = "\\\\serveur\\partage\\Atelier MBSE V2"
    assert matching_root(unc.lower(), unc)
    # Une autre installation, un autre lecteur ou un chemin relatif ne sont jamais acceptés.
    assert not matching_root("C:\\Users\\Autre\\AppData\\Local\\Atelier MBSE V2", expected)
    assert not matching_root("D:\\Users\\Ingenieur\\AppData\\Local\\Atelier MBSE V2", expected)
    assert not matching_root(expected + " (2)", expected)
    assert not matching_root(None, expected)
    for relative in ["Users\\Ingenieur\\AppData\\Local\\Atelier MBSE V2",
                     "\\Users\\Ingenieur\\AppData\\Local\\Atelier MBSE V2",
                     "C:Users\\Ingenieur\\AppData\\Local\\Atelier MBSE V2",
                     "/Users/Ingenieur/AppData/Local/Atelier MBSE V2", "relative/data", ""]:
        assert not matching_root(relative, expected), relative
        assert not matching_root(expected, relative), relative
    assert not matching_root(expected, "\\Users\\Ingenieur\\AppData\\Local\\Atelier MBSE V2")


@pytest.mark.parametrize("path, absolute", [
    ("C:\\", True), ("c:/Outils", True), ("\\\\serveur\\partage", True), ("//serveur/partage/x", True),
    ("C:", False), ("C:relatif", False), ("\\sans\\lecteur", False), ("/tmp/atelier", False),
    ("relatif\\x", False), ("\\\\serveur", False), ("1:\\x", False), (None, False), ("C:\\a\x00b", False)])
def test_windows_absolute_is_explicit_and_version_independent(path, absolute):
    assert windows_launcher.windows_absolute(path) is absolute


@pytest.mark.parametrize("changes", [{"version": "2.0.0-preview"}, {"data_root": None},
                                      {"data_root": "C:\\Other\\Atelier MBSE"}])
def test_windows_health_refuses_old_engine_or_other_data_root(tmp_path, monkeypatch, changes):
    health = {"app": "pfe-mbse-studio", "ready": True, "version": "2.1.0-preview", "data_root": str(tmp_path)}
    health.update(changes)

    class Opener:
        def open(self, *args, **kwargs):
            return io.BytesIO(json.dumps(health).encode())

    monkeypatch.setattr(windows_launcher, "build_opener", lambda *args: Opener())
    with pytest.raises(RuntimeError, match="ancienne application"):
        windows_launcher.probe(tmp_path)


def test_native_downloads_only_accept_local_artifacts():
    assert valid_artifact("http://127.0.0.1:18741/api/sessions/demo/artifacts/report")
    assert not valid_artifact("https://example.com/api/sessions/demo/artifacts/report")
    assert not valid_artifact("http://127.0.0.1:18741/api/config")
    assert not valid_artifact("http://user:pass@127.0.0.1:18741/api/sessions/demo/artifacts/report")
    assert not valid_artifact("http://127.0.0.1:18741/api/sessions/demo/artifacts/report?secret=1")


def test_native_downloads_are_reserved_in_exports_without_overwriting(tmp_path):
    exports = tmp_path / "Exports"
    first = reserve_download(r"C:\\Downloads\\specification.docx", exports)
    first.write_text("existing export")
    second = reserve_download("specification.docx", exports)
    assert first.read_text() == "existing export"
    assert second.name == "specification (2).docx"
    assert second.parent == exports
    assert reserve_download("../../other.txt", exports).parent == exports
    assert reserve_download("NUL.txt", exports).name == "Livrable_NUL.txt"


def test_macos_tools_tar_rejects_links_escaping_the_installation(tmp_path):
    archive = tmp_path / "bad.tar.gz"
    with tarfile.open(archive, "w:gz") as output:
        link = tarfile.TarInfo("outside")
        link.type = tarfile.SYMTYPE
        link.linkname = "../../escape"
        output.addfile(link)
    with pytest.raises(tarfile.FilterError):
        extract_tar(archive, tmp_path / "output")


def test_macos_tools_tar_preserves_the_launchers_executable_bit(tmp_path):
    archive = tmp_path / "tools.tar.gz"
    with tarfile.open(archive, "w:gz") as output:
        item = tarfile.TarInfo("Capella.app/Contents/MacOS/capella")
        item.size = 4
        item.mode = 0o755
        output.addfile(item, io.BytesIO(b"exec"))
    extract_tar(archive, tmp_path / "output")
    executable = tmp_path / "output/Capella.app/Contents/MacOS/capella"
    assert executable.read_bytes() == b"exec"
    if os.name != "nt":
        assert executable.stat().st_mode & 0o100
