# SF8 : installation en une commande (Windows PowerShell).
# Usage : powershell -ExecutionPolicy Bypass -File installer.ps1
# Relançable sans risque : réutilise .venv, ne remplace jamais un .env existant.
# Pour imposer un interpréteur : $env:PYTHON = "C:\chemin\python.exe" avant de lancer.
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
$env:PYTHONUTF8 = "1"   # accents lisibles dans la console
$LienPython = "https://www.python.org/downloads/windows/"

function Etape([string]$Titre) {
    $script:EtapeCourante = $Titre
    Write-Host ""
    Write-Host "==> $Titre"
}

function Arret([string]$Message) {
    Write-Host ""
    Write-Host "ERREUR : $Message" -ForegroundColor Red
    exit 1
}

# Lance une commande externe et s'arrête si son code de sortie n'est pas 0
# (Continue : sous Windows PowerShell 5.1, une sortie d'erreur de pip ne doit pas tout arrêter)
function Lancer([string]$Exe, [string[]]$Arguments) {
    $ErrorActionPreference = "Continue"
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        Arret ("échec pendant l'étape : $script:EtapeCourante (code $LASTEXITCODE).`n" +
               "Corriger le problème ci-dessus puis relancer : powershell -ExecutionPolicy Bypass -File installer.ps1")
    }
}

# Vrai si la commande donne Python 3.11, 3.12 ou 3.13
function VersionOk([string]$Exe, [string[]]$Prefixe) {
    $ErrorActionPreference = "Continue"
    try {
        & $Exe @Prefixe -c "import sys; sys.exit(0 if sys.version_info[:2] in ((3, 11), (3, 12), (3, 13)) else 1)" 2>$null | Out-Null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    }
}

Etape "Recherche de Python 3.11, 3.12 ou 3.13"
$Candidats = @()
if ($env:PYTHON) { $Candidats += ,@($env:PYTHON) }
$Candidats += ,@("py", "-3.12")
$Candidats += ,@("py", "-3.13")
$Candidats += ,@("py", "-3.11")
$Candidats += ,@("python")
$Candidats += ,@("python3")
$PyExe = $null
$PyPrefixe = @()
foreach ($c in $Candidats) {
    $exe = $c[0]
    $prefixe = @($c | Select-Object -Skip 1)
    if (Get-Command $exe -ErrorAction SilentlyContinue) {
        if (VersionOk $exe $prefixe) {
            $PyExe = $exe
            $PyPrefixe = $prefixe
            break
        }
    }
}
if (-not $PyExe) {
    Arret ("Python 3.11, 3.12 ou 3.13 introuvable (3.12 recommandé).`n" +
           "Installer Python 3.12 depuis $LienPython (cocher « Add python.exe to PATH »),`n" +
           "puis relancer : powershell -ExecutionPolicy Bypass -File installer.ps1")
}
$Version = & $PyExe @PyPrefixe -c "import sys; print(sys.version.split()[0])"
Write-Host "Python trouvé : $PyExe $($PyPrefixe -join ' ') (Python $Version)"

Etape "Environnement virtuel .venv"
$VenvPy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if ((Test-Path $VenvPy) -and (VersionOk $VenvPy @())) {
    Write-Host ".venv existe déjà (Python $(& $VenvPy -c "import sys; print(sys.version.split()[0])")) : réutilisé"
} else {
    if (Test-Path ".venv") {
        Arret (".venv existe mais ne contient pas Python 3.11, 3.12 ou 3.13 utilisable.`n" +
               "Le supprimer (Remove-Item -Recurse -Force .venv) puis relancer.")
    }
    Lancer $PyExe ($PyPrefixe + @("-m", "venv", ".venv"))
    Write-Host ".venv créé"
}

Etape "Installation des dépendances (requirements.txt, versions figées de constraints.txt)"
Lancer $VenvPy @("-m", "pip", "install", "--upgrade", "pip")
Lancer $VenvPy @("-m", "pip", "install", "-r", "requirements.txt", "-c", "constraints.txt")

Etape "Fichier de configuration .env"
if (Test-Path ".env") {
    Write-Host ".env existe déjà : conservé tel quel"
} else {
    Copy-Item ".env.exemple" ".env"
    Write-Host ".env créé depuis .env.exemple (aucune clé renseignée)"
}

Etape "Diagnostic de l'installation"
Lancer $VenvPy @("-m", "sf8.diagnostic")

Etape "Démo S2 hors ligne (faux LLM, accord automatique)"
Lancer $VenvPy @("-m", "orchestration.run", "--cas", "cas/definitions/drone_s2_provisoire.json",
                 "--llm", "faux", "--auto", "accord")

Write-Host ""
if ($env:AGENTIC_LANCEUR) {   # appelé par « Lancer Agentic MBSE.bat » : l'interface s'ouvre ensuite
    Write-Host "==> Installation terminée. La clé Mistral se colle dans l'interface (encart « Configurer l'accès au LLM »)."
    exit 0
}
Write-Host "==> Installation terminée."
Write-Host ""
Write-Host "Prochaines étapes :"
Write-Host "  1. Coller une clé API dans l'interface, ou la renseigner dans .env :"
Write-Host "       GEMINI_API_KEY=... ou GROQ_API_KEY=...  (offres gratuites)"
Write-Host "       MISTRAL_API_KEY=...  (payant à l'usage : l'offre gratuite Experiment n'existe plus)"
Write-Host "     puis la tester : .venv\Scripts\python.exe -m sf8.diagnostic --appel gemini-flash  (ou groq-gptoss, codestral)"
Write-Host "  2. Activer l'environnement dans chaque nouveau terminal :"
Write-Host "       .venv\Scripts\Activate.ps1"
Write-Host "     (si refusé : Set-ExecutionPolicy -Scope CurrentUser RemoteSigned)"
Write-Host "  3. Lancer l'interface de validation :"
Write-Host "       streamlit run interface/app.py"
Write-Host "     ou la démo S2 avec le vrai LLM :"
Write-Host "       python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json"
exit 0
