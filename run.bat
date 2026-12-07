@echo off
title Crimson ASCII IK Spider
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Download Python 3.10+ from https://www.python.org/downloads/
    echo and check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/2] Creating virtual environment...
    python -m venv .venv
)

echo [2/2] Checking dependencies (numpy, pygame)...
".venv\Scripts\python.exe" -m pip install -q --upgrade pip >nul 2>nul
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt

echo.
echo Starting Crimson ASCII Spider Desktop Overlay...
echo   Ctrl + Shift + Q   Quit
echo   Ctrl + Shift + T   Switch Theme
echo   Ctrl + Shift + H   Toggle Cursor Hijack
echo   Ctrl + Shift + M   Mute / Unmute Soft Audio
echo.
".venv\Scripts\python.exe" spider_ik.py %*
