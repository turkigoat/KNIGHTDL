@echo off
title Release KNIGHTDL to GitHub
cd /d "%~dp0\.."

echo ==================================================
echo        Publish KNIGHTDL v1.0.0 to GitHub
echo ==================================================
echo.

where git >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Git is not installed.
    echo Install it with: winget install Git.Git
    pause
    exit /b 1
)

if not exist ".git" (
    git init
    git branch -M main
)

git add .
git commit -m "Release KNIGHTDL v1.0.0"

where gh >nul 2>nul
if %errorlevel% equ 0 (
    echo.
    echo GitHub CLI detected! Creating public repository "KNIGHTDL" and v1.0.0 release...
    gh repo create KNIGHTDL --public --source=. --remote=origin --push
    git tag -a v1.0.0 -m "KNIGHTDL v1.0.0"
    git push origin v1.0.0
    gh release create v1.0.0 --title "KNIGHTDL v1.0.0" --notes-file CHANGELOG.md
    echo.
    echo [DONE] Published and released v1.0.0 on GitHub!
) else (
    echo.
    echo GitHub CLI ^(gh^) not found. No problem!
    echo 1. Create a new empty repository named "KNIGHTDL" on GitHub.
    echo 2. Paste your repository URL below ^(e.g. git@github.com:username/KNIGHTDL.git^):
    set /p REPO_URL=Repository URL: 
    if "%REPO_URL%"=="" (
        echo Aborted: no URL entered.
        pause
        exit /b 1
    )
    git remote remove origin >nul 2>nul
    git remote add origin "%REPO_URL%"
    git push -u origin main
    git tag -a v1.0.0 -m "KNIGHTDL v1.0.0"
    git push origin v1.0.0
    echo.
    echo [DONE] Pushed main branch and v1.0.0 tag to GitHub!
)
pause
