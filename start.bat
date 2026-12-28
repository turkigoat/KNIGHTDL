@echo off
title KNIGHTDL - Local Video ^& Audio Downloader
cd /d "%~dp0"

echo ==================================================
echo    KNIGHTDL v1.0.0 - Local yt-dlp + FFmpeg App
echo ==================================================
echo.

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python 3 is not installed or not in PATH.
    echo Install it with: winget install Python.Python.3.12
    pause
    exit /b 1
)

where ffmpeg >nul 2>nul
if %errorlevel% neq 0 (
    echo [WARNING] FFmpeg was not found in PATH!
    echo Install it with: winget install Gyan.FFmpeg
    echo.
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creating local Python virtual environment...
    python -m venv .venv
)

echo [2/3] Installing/verifying dependencies...
".venv\Scripts\python.exe" -m pip install -r requirements.txt -q

echo [3/3] Launching KNIGHTDL desktop window...
".venv\Scripts\python.exe" launcher.py
pause
