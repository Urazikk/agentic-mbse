param([Parameter(Mandatory=$true)][string]$Path)
$ErrorActionPreference = 'Stop'
$Signature = Get-AuthenticodeSignature -LiteralPath $Path
if ($Signature.Status -ne 'Valid' -or $Signature.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') {
    throw 'La signature Microsoft du composant WebView2 est invalide. Distribution interrompue.'
}
Write-Output 'Signature Microsoft valide.'
