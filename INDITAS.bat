@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Felskalazo inditasa

where python >nul 2>nul
if errorlevel 1 (
    echo.
    echo  Nincs telepitve a Python!
    echo  Toltsd le innen: https://www.python.org/downloads/
    echo  Telepiteskor pipald be: "Add python.exe to PATH"
    echo.
    pause
    exit /b
)

if not exist ".telepitve" (
    echo  Elso inditas: szukseges csomagok telepitese...
    python -m pip install --upgrade pip >nul
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo  A telepites nem sikerult.
        pause
        exit /b
    )
    echo ok > .telepitve
)

set "ABLAK=Fortnite"
set /p ABLAK="Jatek ablakanak neve [Enter = Fortnite]: "

echo.
echo  Inditas... Kilepes: F10
echo.
python felskalazo.py --ablak "%ABLAK%" --elesites 0.5
pause
