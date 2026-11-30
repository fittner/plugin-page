@echo off
rem Startet das lokal gebaute Image (build.bat --no-push) mit Dev-Vorschau, ohne LeTTo-Registrierung.
setlocal EnableExtensions
pushd "%~dp0"
if not exist ".env.docker-local" (
    echo .env.docker-local fehlt. Kopiere .env.docker-local.example und passe es an. >&2
    goto failed
)
rem Shell-Variablen ueberschreiben die env-Datei, ohne die Produktions-Standardwerte zu aendern.
set "PLUGIN_DEV_UI=true"
set "PLUGIN_REGISTER_ON_READY=false"
docker info >nul 2>&1
if errorlevel 1 (
    echo Docker laeuft nicht. Bitte Docker Desktop starten. >&2
    goto failed
)
docker network inspect nw-letto >nul 2>&1
if errorlevel 1 (
    docker network create nw-letto
    if errorlevel 1 goto failed
)
docker compose --project-directory "%CD%" --env-file .env.docker-local -f yml/docker-service-pluginpage.yml up -d --no-build --pull never pageplugin
if errorlevel 1 goto failed
echo.
echo Konfigurationsdialog: http://localhost:8210/pluginpage/dev/config
echo Schueleransicht:      http://localhost:8210/pluginpage/dev/student
popd
exit /b 0
:failed
popd
exit /b 1
