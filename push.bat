@echo off
REM Git Push Script for Windows
REM Usage: push.bat [branch] [message]
REM If no branch specified, pushes current branch

setlocal enabledelayedexpansion

set BRANCH=%1
set MESSAGE=%2

echo.
echo Git Push Script
echo ================
echo.

REM Check if we're in a git repo
git rev-parse --git-dir >nul 2>&1
if errorlevel 1 (
    echo Error: Not in a git repository
    exit /b 1
)

REM Get current branch if not specified
if "%BRANCH%"=="" (
    for /f "tokens=*" %%i in ('git rev-parse --abbrev-ref HEAD') do set BRANCH=%%i
    echo Using current branch: !BRANCH!
)

REM Commit changes if message provided
if not "%MESSAGE%"=="" (
    echo.
    echo Adding changes...
    git add .
    echo Creating commit: %MESSAGE%
    git commit -m "%MESSAGE%"
)

REM Check for unpushed commits
git rev-list --count @{u}.. >nul 2>&1
if errorlevel 1 (
    echo.
    echo No commits to push
    exit /b 0
)

REM Show commits to be pushed
echo.
echo Commits to push:
git log @{u}.. --oneline

REM Confirm push
echo.
set /p CONFIRM="Push to origin/%BRANCH%? (y/n): "
if /i not "%CONFIRM%"=="y" (
    echo Push cancelled
    exit /b 0
)

REM Push
echo.
echo Pushing to origin/%BRANCH%...
git push origin %BRANCH%
if errorlevel 1 (
    echo Error: Push failed
    exit /b 1
)

echo.
echo Push successful!
echo.
