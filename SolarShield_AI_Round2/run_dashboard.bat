@echo off
REM SolarShield AI - one-click launcher for Windows
cd /d "%~dp0"
set STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

set PY=python
where python >nul 2>nul
if errorlevel 1 (
    where py >nul 2>nul
    if errorlevel 1 (
        echo Python was not found. Install Python 3.10 or newer from https://www.python.org/downloads/
        echo IMPORTANT: tick "Add python.exe to PATH" during installation, then run this file again.
        pause
        exit /b 1
    )
    set PY=py -3
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating a private Python environment in .venv ...
    %PY% -m venv .venv
)
call ".venv\Scripts\activate.bat"

echo Installing required packages (first run can take a few minutes) ...
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt
if errorlevel 1 (
    echo Package installation failed. Check your internet connection and try again.
    pause
    exit /b 1
)

echo Starting the dashboard. A browser tab will open. Close this window to stop it.
python -m streamlit run dashboard\app.py
pause
