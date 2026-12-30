@echo off
rem CP/A Workbench - Starter fuer eine Git-Arbeitskopie unter Windows.
rem Eine Installation startet ueber das Startmenue.
setlocal
set "PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo FEHLER: keine Python-Umgebung unter %~dp0.venv
    echo.
    echo Anlegen mit:
    echo   python -m venv .venv
    echo   .venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)
"%PYTHON%" "%~dp0cpa_workbench.py" %*
