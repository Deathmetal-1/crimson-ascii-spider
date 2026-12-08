@echo off
setlocal EnableExtensions
title Crimson ASCII IK Spider
cd /d "%~dp0"

:: Detect if user ran run.bat directly inside an unextracted ZIP archive
echo "%CD%" | findstr /i "\\Temp\\Temp" >nul
if not errorlevel 1 (
    echo [ERROR] Please EXTRACT the ZIP archive first!
    echo Right-click the ZIP file -^> "Extract All..." -^> then run run.bat from the extracted folder.
    echo.
    echo [OSHIBKA] Snachala RASPACUITE ZIP-arhiv v otdelnuyu papku, a potom zapuskaite run.bat!
    echo.
    pause
    exit /b 1
)

:: Find a REAL Python interpreter (skipping the fake Microsoft Store WindowsApps stub!)
set "PY_CMD="

:: 1. Try Windows Python Launcher (`py -3`)
py -3 -c "import sys; assert sys.version_info >= (3, 9)" >nul 2>nul
if not errorlevel 1 (
    set "PY_CMD=py -3"
    goto :found_python
)

:: 2. Try `python` ONLY if it actually executes Python (not the Microsoft Store redirect)
python -c "import sys; assert sys.version_info >= (3, 9)" >nul 2>nul
if not errorlevel 1 (
    set "PY_CMD=python"
    goto :found_python
)

:: 3. Try `python3`
python3 -c "import sys; assert sys.version_info >= (3, 9)" >nul 2>nul
if not errorlevel 1 (
    set "PY_CMD=python3"
    goto :found_python
)

echo ============================================================================
echo  [ERROR] Python 3.9+ is not installed!
echo ============================================================================
echo  Option 1 (EASIEST - NO PYTHON NEEDED):
echo    Download CrimsonSpider.exe from GitHub Releases or https://t.me/larpmde
echo.
echo  Option 2 (Install Python):
echo    1. Download Python 3.12 from https://www.python.org/downloads/
echo    2. IMPORTANT: Check the box "Add python.exe to PATH" during install!
echo    3. Run run.bat again.
echo ============================================================================
echo.
pause
exit /b 1

:found_python
echo [OK] Found Python: %PY_CMD%

if not exist ".venv\Scripts\python.exe" (
    echo [1/2] Creating virtual environment...
    %PY_CMD% -m venv .venv
    if errorlevel 1 (
        echo [WARN] Could not create .venv, trying direct install...
        goto :run_direct
    )
)

set "VENV_PY=.venv\Scripts\python.exe"
echo [2/2] Installing / checking dependencies (numpy, pygame)...
"%VENV_PY%" -c "import numpy, pygame" >nul 2>nul
if errorlevel 1 (
    "%VENV_PY%" -m pip install -q --upgrade pip >nul 2>nul
    "%VENV_PY%" -m pip install numpy pygame
    if errorlevel 1 (
        echo [INFO] Trying pygame-ce fallback for newer Python versions...
        "%VENV_PY%" -m pip install numpy pygame-ce
        if errorlevel 1 (
            echo.
            echo [ERROR] Failed to install dependencies. Check your internet connection
            echo         or download the ready-to-run CrimsonSpider.exe from GitHub Releases!
            echo.
            pause
            exit /b 1
        )
    )
)

echo.
echo Starting Crimson ASCII Spider Desktop Overlay...
echo   Ctrl + Shift + Q   Quit
echo   Ctrl + Shift + T   Switch Theme
echo   Ctrl + Shift + H   Toggle Cursor Hijack
echo   Ctrl + Shift + M   Mute / Unmute Soft Audio
echo.
"%VENV_PY%" spider_ik.py %*
if errorlevel 1 (
    echo.
    echo [ERROR] spider_ik.py exited with an error. See message above.
    pause
    exit /b 1
)
exit /b 0

:run_direct
%PY_CMD% -m pip install --user numpy pygame-ce
%PY_CMD% spider_ik.py %*
if errorlevel 1 (
    echo.
    echo [ERROR] spider_ik.py exited with an error.
    pause
    exit /b 1
)
exit /b 0
