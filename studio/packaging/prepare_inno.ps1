param([Parameter(Mandatory=$true)][string]$Destination)
# Installe Inno Setup 7.1.1 officiel pour l'utilisateur courant, sans droits administrateur ni réglage du registre.
# Inno 7 écrit les chemins de plus de 260 caractères (Capella en a) à la compilation comme à l'installation.
$ErrorActionPreference = 'Stop'
# Empreinte publiée : https://files.jrsoftware.org/is/7/innosetup-7.1.1-x64.exe.issig
$Url = 'https://github.com/jrsoftware/issrc/releases/download/is-7_1_1/innosetup-7.1.1-x64.exe'
$Taille = 14336568
$Sha256 = '8A5A6711C3766A6E5FB74F280BA0E3551E719CE94538D901FDBD1F8F9920B3F0'
$Setup = Join-Path ([IO.Path]::GetTempPath()) 'innosetup-7.1.1-x64.exe'
Invoke-WebRequest -Uri $Url -OutFile $Setup
if ((Get-Item -LiteralPath $Setup).Length -ne $Taille -or (Get-FileHash -LiteralPath $Setup -Algorithm SHA256).Hash -ne $Sha256) {
    throw "Inno Setup 7.1.1 téléchargé ne correspond pas à l'empreinte officielle. Rien n'est exécuté."
}
$Signature = Get-AuthenticodeSignature -LiteralPath $Setup
if ($Signature.Status -ne 'Valid' -or $Signature.SignerCertificate.Subject -notmatch '(^|, )(CN|O)="?Pyrsys B\.V\."?(,|$)') {
    throw "La signature Pyrsys B.V. d'Inno Setup est invalide. Rien n'est exécuté."
}
$Journal = Join-Path ([IO.Path]::GetTempPath()) 'innosetup-7.1.1-installation.log'
$Installation = Start-Process -FilePath $Setup -Wait -PassThru -ArgumentList @(
    '/CURRENTUSER', '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/SP-', '/NOICONS', "/LOG=`"$Journal`"",
    "/DIR=`"$Destination`"")
if ($Installation.ExitCode -ne 0) { throw "Installation d'Inno Setup échouée : $($Installation.ExitCode)" }
$Compiler = Join-Path $Destination 'ISCC.exe'
if (-not (Test-Path -LiteralPath $Compiler) -or (Get-Item -LiteralPath $Compiler).VersionInfo.ProductVersion -notmatch '^7\.1\.1') {
    throw "ISCC.exe d'Inno Setup 7.1.1 introuvable dans $Destination."
}
Write-Output $Compiler
