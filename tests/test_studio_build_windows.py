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
