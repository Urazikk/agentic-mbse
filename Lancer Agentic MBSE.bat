@echo off
rem SF8 : lancement par double-clic sous Windows, sans terminal a ouvrir soi-meme.
rem Premier lancement (ou dependances changees) : installation par installer.ps1 (idempotent), puis
rem l'interface s'ouvre dans le navigateur. Garder cette fenetre ouverte : la fermer arrete l'application.
rem Messages sans accents : la console Windows les affiche mal depuis un fichier .bat.
setlocal
cd /d "%~dp0"
title Agentic MBSE
set "PYTHONUTF8=1"
set "VENV_PY=.venv\Scripts\python.exe"
set "LIEN_PYTHON=https://www.python.org/downloads/windows/"

call :installation_a_jour
if not errorlevel 1 goto lancer

echo.
echo ============================================================
echo  Agentic MBSE : premier lancement, installation en cours.
echo  Comptez 3 a 10 minutes selon la connexion. Ne pas fermer.
echo ============================================================
where py >nul 2>nul && goto installer
where python >nul 2>nul && goto installer
goto sans_python

:installer
set "AGENTIC_LANCEUR=1"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer.ps1"
if errorlevel 1 goto echec_installation
if not exist ".venv\installe" mkdir ".venv\installe"
copy /y requirements.txt ".venv\installe\requirements.txt" >nul
copy /y constraints.txt ".venv\installe\constraints.txt" >nul

:lancer
echo.
echo ============================================================
echo  Agentic MBSE demarre : le navigateur va s'ouvrir.
echo  S'il ne s'ouvre pas : http://localhost:8501
echo  Garder cette fenetre ouverte ; la fermer arrete l'application.
echo ============================================================
echo.
"%VENV_PY%" -m streamlit run interface\app.py --server.address localhost --server.headless false --server.showEmailPrompt false
if errorlevel 1 goto echec_lancement
exit /b 0

:installation_a_jour
rem Installee si .venv existe et si requirements.txt et constraints.txt n'ont pas change depuis
if not exist "%VENV_PY%" exit /b 1
fc /b requirements.txt ".venv\installe\requirements.txt" >nul 2>nul || exit /b 1
fc /b constraints.txt ".venv\installe\constraints.txt" >nul 2>nul || exit /b 1
exit /b 0

:sans_python
echo.
echo ERREUR : Python est introuvable sur ce poste.
echo  1. Installer Python 3.12 depuis %LIEN_PYTHON%
echo     en cochant "Add python.exe to PATH" au debut de l'installation.
echo  2. Double-cliquer de nouveau sur "Lancer Agentic MBSE".
echo La page de telechargement va s'ouvrir.
start "" "%LIEN_PYTHON%"
pause
exit /b 1

:echec_installation
echo.
echo ERREUR : l'installation n'a pas abouti, voir le message ci-dessus.
echo  - Python absent ou trop ancien : installer Python 3.12 depuis %LIEN_PYTHON%
echo    en cochant "Add python.exe to PATH", puis double-cliquer de nouveau sur le lanceur.
echo  - Pas de connexion Internet ou proxy d'entreprise : l'installation telecharge les
echo    dependances ; verifier la connexion puis relancer.
echo  - Sinon : voir docs\guide_demarrage.md, section "En cas de probleme".
pause
exit /b 1

:echec_lancement
echo.
echo ERREUR : l'interface s'est arretee, voir le message ci-dessus.
echo Si l'erreur parle d'un module absent, supprimer le dossier .venv puis relancer :
echo l'installation sera refaite. Voir docs\guide_demarrage.md.
pause
exit /b 1
