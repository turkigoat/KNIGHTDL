@echo off
title Build KNIGHTDL.exe
cd /d "%~dp0\.."

echo ==================================================
echo        Building Standalone KNIGHTDL.exe
echo ==================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Creating virtual environment...
    python -m venv .venv
)

echo [2/4] Installing dependencies and PyInstaller...
".venv\Scripts\python.exe" -m pip install -r requirements.txt pyinstaller -q

echo [3/4] Checking for FFmpeg to bundle inside KNIGHTDL.exe...
set "FFMPEG_ARG="
if not exist "bin" mkdir bin

if exist "bin\ffmpeg.exe" (
    echo   Found bin\ffmpeg.exe - will bundle into KNIGHTDL.exe!
    set "FFMPEG_ARG=--add-binary bin\ffmpeg.exe;bin"
) else (
    for /f "delims=" %%F in ('where ffmpeg 2^>nul') do (
        copy /y "%%F" "bin\ffmpeg.exe" >nul
        echo   Copied system ffmpeg.exe into bin\ - will bundle into KNIGHTDL.exe!
        set "FFMPEG_ARG=--add-binary bin\ffmpeg.exe;bin"
        goto :ffmpeg_done
    )
    echo   [NOTE] FFmpeg not found in PATH or bin\. Building without bundled FFmpeg.
)
:ffmpeg_done

echo [4/4] Compiling KNIGHTDL.exe (this takes ~1-2 minutes)...
".venv\Scripts\python.exe" -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --onefile ^
    --windowed ^
    --name KNIGHTDL ^
    --icon "static\knightdl.ico" ^
    --add-data "static;static" ^
    %FFMPEG_ARG% ^
    --hidden-import uvicorn.logging ^
    --hidden-import uvicorn.loops.auto ^
    --hidden-import uvicorn.protocols.http.auto ^
    --hidden-import uvicorn.protocols.websockets.auto ^
    --hidden-import uvicorn.lifespan.on ^
    --hidden-import yt_dlp ^
    --hidden-import pydantic ^
    --collect-all yt_dlp ^
    launcher.py

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Build failed! Check the messages above.
    pause
    exit /b 1
)

echo.
echo ==================================================
echo   [SUCCESS] Built: dist\KNIGHTDL.exe
echo   Upload dist\KNIGHTDL.exe to GitHub Releases!
echo ==================================================
explorer /select,"%CD%\dist\KNIGHTDL.exe"
pause
