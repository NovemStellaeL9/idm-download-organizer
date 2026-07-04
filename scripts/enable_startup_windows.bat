@echo off
setlocal
cd /d "%~dp0\.."

set STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup
set TARGET=%CD%\scripts\run_windows.bat
set SHORTCUT=%STARTUP%\Download Organizer UI.bat

copy /Y "%TARGET%" "%SHORTCUT%"
echo Startup enabled.
pause
