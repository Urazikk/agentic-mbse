"""Disposition réelle des distributions Capella macOS, sans lancer de GUI."""
import subprocess

from sf5 import import_capella as ic


def test_bundle_macos_plugins_java_et_commande(tmp_path, monkeypatch):
    app = tmp_path / "Outils avec espaces" / "Capella.app"
    eclipse = app / "Contents" / "Eclipse"
    (eclipse / "plugins").mkdir(parents=True)
    (eclipse / "plugins" / "org.polarsys.capella.core.data.gen_7.0.1.jar").touch()
    addon = eclipse / "dropins" / "Requirements" / "plugins"
    addon.mkdir(parents=True)
    (addon / "org.polarsys.capella.vp.requirements_0.14.0.jar").touch()
    binary = app / "Contents" / "MacOS" / "capella"
    binary.parent.mkdir()
    binary.touch()
    (app / "Contents" / "jre").mkdir()
    calls = []

    def run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(ic.subprocess, "run", run)
    for home in (app, eclipse, binary.parent):
        assert ic.version_capella(home) == "7.0.1"
        assert ic.PLUGIN_EXIGENCES in ic.plugins(home)
        assert ic.java_embarque(home).is_dir()
        ic.lancer(home, tmp_path / "workspace", ic.VALIDATION, "-input", "/projet/test.aird")
        assert calls[-1][0] == str(binary)
        assert calls[-1][calls[-1].index("-data") + 1] == str(tmp_path / "workspace")


def test_installation_classique_conservee(tmp_path):
    home = tmp_path / "capella"
    home.mkdir()
    assert ic.dossier_eclipse(home) == home
    assert ic.java_embarque(home) == home / "jre"
    assert ic.executable(home).parent == home


def test_regle_desactivee_ne_disparait_pas_du_diagnostic():
    message = ('!MESSAGE The constraint "org.polarsys.capella.vp.requirements.validation.REQ_Relation_02" '
               'is disabled. It will not be evaluated.\n')
    assert ic.regles_non_evaluees(message * 2) == [
        "org.polarsys.capella.vp.requirements.validation.REQ_Relation_02"
    ]
    assert ic.regles_non_evaluees("Validation completed") == []
