@echo off
title Release KNIGHTDL v1.0.2 to GitHub
cd /d "%~dp0\.."

echo ==================================================
echo        Publish KNIGHTDL v1.0.2 to GitHub
echo ==================================================
echo.

where git >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Git is not installed.
    echo Install it with: winget install Git.Git
    pause
    exit /b 1
)

git add .
git commit -m "Release KNIGHTDL v1.0.2: Fix SSL certificate verification errors"
git push origin main
git tag -f -a v1.0.2 -m "KNIGHTDL v1.0.2"
git push -f origin v1.0.2

echo.
echo [DONE] Pushed v1.0.2 to GitHub!
echo Check the Actions tab to watch the new KNIGHTDL.exe build automatically.
pause
