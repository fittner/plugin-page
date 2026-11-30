@echo off
rem Baut das Docker-Image des Page-Plugins und laedt es (ausser mit --no-push) auf Docker Hub hoch.
rem Image-Name: Umgebungsvariable PLUGIN_IMAGE, sonst fittner/letto-plugin-page (Docker-Hub-Konto fittner).
rem Git-Tags auf HEAD werden zusaetzlich als Image-Tags verwendet.
setlocal EnableExtensions EnableDelayedExpansion
set "NO_PUSH="
:parse_args
if "%~1"=="" goto args_done
if /i "%~1"=="--no-push" ( set "NO_PUSH=1" & shift /1 & goto parse_args )
if /i "%~1"=="-NoPush" ( set "NO_PUSH=1" & shift /1 & goto parse_args )
echo Usage: build.bat [--no-push]
exit /b 1
:args_done
set "ROOT=%~dp0"
if not defined PLUGIN_IMAGE set "PLUGIN_IMAGE=fittner/letto-plugin-page"
set "HASH=unknown"
set "TAGS="
if exist "%ROOT%.git" (
    for /f "delims=" %%i in ('git -C "%ROOT%." rev-parse --short HEAD 2^>nul') do set "HASH=%%i"
    for /f "delims=" %%i in ('git -C "%ROOT%." tag --points-at HEAD 2^>nul') do set "TAGS=!TAGS! %%i"
)
if defined TAGS if not defined NO_PUSH (
    set "DIRTY="
    for /f "delims=" %%i in ('git -C "%ROOT%." status --porcelain --untracked-files^=normal') do set "DIRTY=1"
    if defined DIRTY (
        echo Zum Veroeffentlichen mit Tag muss alles committet sein. Oder --no-push verwenden. >&2
        exit /b 1
    )
)
docker info >nul 2>&1
if errorlevel 1 (
    echo Docker laeuft nicht. Bitte Docker Desktop starten. >&2
    exit /b 1
)
echo Baue !PLUGIN_IMAGE!:latest (Build-Hash !HASH!)
docker build --build-arg "PLUGIN_BUILD_HASH=!HASH!" -t "!PLUGIN_IMAGE!:latest" -f "%ROOT%Dockerfile" "%ROOT%."
if errorlevel 1 exit /b 1
for %%t in (!TAGS!) do (
    docker tag "!PLUGIN_IMAGE!:latest" "!PLUGIN_IMAGE!:%%t"
    if errorlevel 1 exit /b 1
)
if defined NO_PUSH (
    echo Image lokal gebaut; Upload uebersprungen.
    exit /b 0
)
docker push "!PLUGIN_IMAGE!:latest"
if errorlevel 1 exit /b 1
for %%t in (!TAGS!) do (
    docker push "!PLUGIN_IMAGE!:%%t"
    if errorlevel 1 exit /b 1
)
exit /b 0
