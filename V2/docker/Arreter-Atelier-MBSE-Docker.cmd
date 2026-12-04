@echo off
rem Atelier MBSE V2 - arret Docker. "docker compose down" SANS -v : le volume de donnees est conserve.
setlocal EnableExtensions DisableDelayedExpansion
title Atelier MBSE V2 (Docker) - arret
set "ICI=%~dp0"
setlocal EnableDelayedExpansion
set "COMPOSE_DISABLE_ENV_FILE=1"
where docker >nul 2>&1
if errorlevel 1 (
  echo [ERREUR] Docker est introuvable.
  goto echec
)
docker info >nul 2>&1
if errorlevel 1 (
  echo [ERREUR] Docker Desktop ne repond pas : rien a arreter, ou demarrez Docker Desktop puis relancez.
  goto echec
)
set "SOURCE="
if exist "!ICI!..\..\Dockerfile" if exist "!ICI!..\..\compose.yaml" set "SOURCE=1"
if defined SOURCE (
  pushd "!ICI!..\.."
  set "FICHIER=compose.yaml"
) else (
  pushd "!ICI!"
  set "FICHIER=compose.dist.yaml"
)
docker compose -f "%FICHIER%" down
if errorlevel 1 (
  popd
  echo [ERREUR] docker compose down a echoue.
  goto echec
)
popd
echo Atelier MBSE V2 est arrete. Donnees conservees dans le volume atelier-mbse-v2-data.
endlocal
exit /b 0

:echec
echo.
pause
endlocal
exit /b 1
