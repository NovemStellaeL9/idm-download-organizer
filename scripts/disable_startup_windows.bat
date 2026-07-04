@echo off
setlocal
set STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup
del "%STARTUP%\Download Organizer UI.bat" >nul 2>&1
echo Startup disabled.
pause
