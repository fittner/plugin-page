@echo off
rem Startet das Plugin lokal ohne Docker und ohne LeTTo (Entwicklungsvorschau).
setlocal
pushd "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || goto failed
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
)
set PLUGIN_DEV_UI=true
set PLUGIN_REGISTER_ON_READY=false
set PLUGIN_SECRET=dev-only-secret
set PLUGIN_DATA_DIR=%CD%\data
echo.
echo Konfigurationsdialog: http://localhost:8210/pluginpage/dev/config
echo Schueleransicht:      http://localhost:8210/pluginpage/dev/student
echo.
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8210 --reload
popd
exit /b 0
:failed
popd
exit /b 1
