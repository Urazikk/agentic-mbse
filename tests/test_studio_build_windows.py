from pathlib import Path

from studio import build_windows


def test_verification_prefers_powershell_7_with_unchanged_environment(monkeypatch):
    monkeypatch.setattr(build_windows.shutil, "which", lambda name: r"C:\Program Files\PowerShell\7\pwsh.exe")
    monkeypatch.setenv("PSModulePath", r"C:\Program Files\PowerShell\7\Modules")
    command, environment = build_windows.verification_command(Path("setup.exe"))
    assert command[0].endswith("pwsh.exe")
    assert command[-2:] == ["-Path", "setup.exe"]
    assert command[command.index("-File") + 1].endswith("verify_microsoft.ps1")
    # os.environ normalise les noms en majuscules sous Windows, contrairement à macOS.
    assert {key.upper(): value for key, value in environment.items()}["PSMODULEPATH"] == (
        r"C:\Program Files\PowerShell\7\Modules")


def test_windows_powershell_does_not_inherit_powershell_7_modules(monkeypatch):
    # Échec réel en CI : lancé depuis pwsh, powershell.exe ne chargeait plus Get-AuthenticodeSignature.
    monkeypatch.setattr(build_windows.shutil, "which", lambda name: None)
    monkeypatch.setenv("PSModulePath", r"C:\Program Files\PowerShell\7\Modules")
    command, environment = build_windows.verification_command(Path("setup.exe"))
    assert command[0] == "powershell.exe"
    assert "-ExecutionPolicy" not in command
    assert not any(name.upper() == "PSMODULEPATH" for name in environment)


PACKAGING = build_windows.ROOT / "studio/packaging"


def test_script_refuses_inno_6_which_cannot_write_long_capella_paths():
    # Échec réel en CI : Inno Setup 6 du runner s'arrêtait sur un fichier Capella de 269 caractères.
    script = (PACKAGING / "atelier-windows.iss").read_text(encoding="utf-8-sig")
    assert script.index("#if Ver < EncodeVer(7, 1, 1)") < script.index("[Setup]")
    assert "PrivilegesRequired=lowest" in script


def test_inno_7_is_pinned_verified_before_running_and_installed_without_admin():
    preparation = (PACKAGING / "prepare_inno.ps1").read_text(encoding="utf-8")
    assert "releases/download/is-7_1_1/innosetup-7.1.1-x64.exe" in preparation
    assert "8A5A6711C3766A6E5FB74F280BA0E3551E719CE94538D901FDBD1F8F9920B3F0" in preparation
    assert "14336568" in preparation and "Pyrsys B\\.V\\." in preparation
    assert preparation.index("Get-AuthenticodeSignature") < preparation.index("Start-Process")
    assert "'/CURRENTUSER'" in preparation
    assert not any(mot in preparation for mot in ("LongPathsEnabled", "HKLM", "RunAs"))
    # Échec réel en CI : la ressource ProductVersion d'ISCC 7.1.1 officiel vaut 0.0.0.0 ; seule l'existence est
    # contrôlée, la version l'est par l'empreinte, la signature et la garde EncodeVer du script Inno.
    assert "VersionInfo" not in preparation
    assert "Test-Path -LiteralPath $Compiler -PathType Leaf" in preparation
    assert preparation.index("$Journal -Tail") < preparation.index("throw \"ISCC.exe absent")
    workflow = (build_windows.ROOT / ".github/workflows/studio-distribution.yml").read_text(encoding="utf-8")
    assert "Inno Setup 6" not in workflow and '--iscc "${{ steps.inno.outputs.iscc }}"' in workflow
    assert "-lt 269" in workflow and "ATELIER_INSTALLE }}/Backend/AtelierEngine.exe" in workflow


def test_distribution_workflow_runs_only_on_explicit_request():
    # Construction lourde seulement à la demande : aucun push ni pull request ne lance 45 min de Windows. Les tests
    # de l'équipe restent dans tests.yml, sur les pull requests et main, Linux 3.11 à 3.13 et Windows.
    workflow = (build_windows.ROOT / ".github/workflows/studio-distribution.yml").read_text(encoding="utf-8")
    declencheurs = workflow.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
    assert "workflow_dispatch:" in declencheurs
    assert not any(f"\n  {nom}" in "\n" + declencheurs for nom in ("push", "pull_request", "schedule",
                                                                       "workflow_run", "release"))
    permissions = workflow.split("\npermissions:\n", 1)[1].split("\n\n", 1)[0].strip().splitlines()
    assert permissions == ["contents: read"]
    tests = (build_windows.ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
    assert "pull_request:" in tests and "python -m pytest tests -q" in tests and 'python: "3.13"' in tests
