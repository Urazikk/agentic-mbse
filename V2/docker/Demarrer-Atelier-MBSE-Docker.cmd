@echo off
rem Atelier MBSE V2 - demarrage Docker (Docker Desktop Windows, conteneurs Linux).
rem Depot : construit l'image depuis les sources (compose.yaml). Paquet extrait : image prechargee
rem (docker load) puis compose.dist.yaml, sans construction. Aucun fichier .env n'est lu.
setlocal EnableExtensions DisableDelayedExpansion
title Atelier MBSE V2 (Docker)
set "ICI=%~dp0"
setlocal EnableDelayedExpansion
set "COMPOSE_DISABLE_ENV_FILE=1"
set "IMAGE=atelier-mbse-v2:docker-preview"
set "ARCHIVE=atelier-mbse-v2-image.tar.gz"
if not defined ATELIER_MBSE_PORT set "ATELIER_MBSE_PORT=18742"
powershell -NoProfile -NonInteractive -Command "$p=0; if (-not [int]::TryParse($env:ATELIER_MBSE_PORT,[ref]$p) -or $p -lt 1 -or $p -gt 65535) { exit 1 }"
if errorlevel 1 (
  echo [ERREUR] ATELIER_MBSE_PORT doit etre un entier de 1 a 65535.
  goto echec
)
set "ADRESSE=http://127.0.0.1:!ATELIER_MBSE_PORT!/"


where docker >nul 2>&1
if errorlevel 1 (
  echo [ERREUR] Docker est introuvable. Installez Docker Desktop pour Windows, demarrez-le, puis relancez ce fichier.
  goto echec
)
docker info >nul 2>&1
if errorlevel 1 (
  echo [ERREUR] Docker Desktop ne repond pas. Ouvrez Docker Desktop, attendez "Engine running", puis relancez.
  goto echec
)
set "OSTYPE="
for /f "usebackq delims=" %%o in (`docker info --format "{{.OSType}}" 2^>nul`) do set "OSTYPE=%%o"
if /i not "!OSTYPE!"=="linux" (
  echo [ERREUR] Docker Desktop est en mode conteneurs Windows. Clic droit sur l'icone Docker :
  echo          "Switch to Linux containers...", puis relancez ce fichier.
  goto echec
)
docker compose version >nul 2>&1
if errorlevel 1 (
  echo [ERREUR] "docker compose" est indisponible. Mettez Docker Desktop a jour.
  goto echec
)

set "SOURCE="
if exist "!ICI!..\..\Dockerfile" if exist "!ICI!..\..\compose.yaml" set "SOURCE=1"
if defined SOURCE (
  set "DOSSIER=!ICI!..\.."
  set "FICHIER=compose.yaml"
  set "OPTIONS=--build"
  echo Depot detecte : construction de l'image depuis les sources ^(plusieurs minutes la premiere fois^).
) else (
  set "DOSSIER=!ICI!"
  set "FICHIER=compose.dist.yaml"
  set "OPTIONS=--no-build"
  if not exist "!ICI!compose.dist.yaml" (
    echo [ERREUR] compose.dist.yaml est absent a cote de ce fichier. Extrayez tout le paquet.
    goto echec
  )
  if not exist "!ICI!%ARCHIVE%" (
    echo [ERREUR] %ARCHIVE% introuvable. Extrayez tout le paquet.
    goto echec
  )
  powershell -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; $p=Join-Path $env:ICI $env:ARCHIVE; $s=Join-Path $env:ICI 'SHA256SUMS.txt'; $line=Get-Content -LiteralPath $s | Where-Object { $_ -match ('^[a-fA-F0-9]{64}  '+[regex]::Escape($env:ARCHIVE)+'$') }; if (@($line).Count -ne 1) { throw 'Empreinte absente ou ambigue' }; $expected=$line.Substring(0,64); if ((Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash -ne $expected) { throw 'Archive corrompue' }"
  if errorlevel 1 (
    echo [ERREUR] Verification SHA256 echouee. Telechargez de nouveau le paquet complet.
    goto echec
  )
  echo Chargement de l'image de ce paquet ^(remplace aussi une ancienne image V2^)...
  docker load -i "!ICI!%ARCHIVE%"
  if errorlevel 1 (
    echo [ERREUR] docker load a echoue.
    goto echec
  )
)

pushd "!DOSSIER!"
echo Demarrage d'Atelier MBSE V2 sur %ADRESSE% ...
docker compose -f "%FICHIER%" up -d %OPTIONS%
if errorlevel 1 (
  popd
  echo [ERREUR] docker compose up a echoue. Si le port %ATELIER_MBSE_PORT% est occupe, definissez
  echo          ATELIER_MBSE_PORT ^(ex. set ATELIER_MBSE_PORT=18743^) puis relancez.
  goto echec
)
set "CONTENEUR="
for /f "usebackq delims=" %%c in (`docker compose -f "%FICHIER%" ps -q atelier`) do set "CONTENEUR=%%c"
popd
if not defined CONTENEUR (
  echo [ERREUR] Le conteneur ne tourne pas. Journal : docker compose logs atelier
  goto echec
)

echo Attente du moteur ^(au plus 3 minutes^)...
set /a ESSAIS=0
:attente
set "SANTE="
for /f "usebackq delims=" %%h in (`docker inspect -f "{{.State.Health.Status}}" !CONTENEUR! 2^>nul`) do set "SANTE=%%h"
if "!SANTE!"=="healthy" goto pret
if "!SANTE!"=="unhealthy" (
  echo [ERREUR] Le moteur ne repond pas ^(unhealthy^). Journal : docker logs !CONTENEUR!
  goto echec
)
set /a ESSAIS+=1
if !ESSAIS! geq 90 (
  echo [ERREUR] Le moteur n'est pas pret apres 3 minutes. Journal : docker logs !CONTENEUR!
  goto echec
)
ping -n 3 127.0.0.1 >nul
goto attente

:pret
echo Atelier MBSE V2 est pret : %ADRESSE%
echo Les analyses sont gardees dans le volume Docker atelier-mbse-v2-data.
echo Pour arreter : Arreter-Atelier-MBSE-Docker.cmd ^(les donnees sont conservees^).
start "" "%ADRESSE%"
endlocal
exit /b 0

:echec
echo.
pause
endlocal
exit /b 1
