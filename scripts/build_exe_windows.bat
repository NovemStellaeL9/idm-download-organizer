@echo off
setlocal
cd /d "%~dp0\.."

where py >nul 2>&1
if %errorlevel%==0 (
    set PYTHON_CMD=py
) else (
    set PYTHON_CMD=python
)

if not exist .venv (
    %PYTHON_CMD% -m venv .venv
)

call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt

python -m PyInstaller --name DownloadOrganizerUI --onefile --noconsole ui\dashboard.py

echo Build complete. Check the dist folder.
pause
