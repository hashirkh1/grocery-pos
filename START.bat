@echo off
title Grocery POS - Point of Sale System
cd /d "%~dp0"

echo.
echo  ==============================================================
echo    GROCERY POS - Point of Sale System
echo  ==============================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo  [X] Python is not installed.
    echo      Install Python 3.8+ from https://www.python.org/downloads/
    echo      and tick "Add Python to PATH" during the installation.
    echo.
    pause
    exit /b 1
)

echo  Starting the server... the browser will open by itself.
echo  To stop it, close this window or press Ctrl+C.
echo.

python run.py

echo.
echo  The server has stopped.
pause
