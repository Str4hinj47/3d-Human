@echo off
rem 3d-Human / Humanoit - double-click starter for Windows.
rem Runs, in order: npm ci, npm run setup:local, npm run dev.
rem During setup: press Enter for the default folder, review the Epic
rem terms, then type: I agree
setlocal
cd /d "%~dp0"
title 3d-Human - local setup and run

where node >nul 2>nul
if errorlevel 1 goto :nonode
node -e "process.exit(Number(process.versions.node.split('.')[0])>=22?0:1)"
if errorlevel 1 goto :oldnode

echo [1/3] Installing dependencies (npm ci) - first time only, a few seconds...
call npm ci
if errorlevel 1 goto :fail

echo.
echo [2/3] Downloading the character pack (npm run setup:local)
echo       About 83 MB. Press Enter for the default folder outside this
echo       project folder, review the terms, then type: I agree
call npm run setup:local
if errorlevel 1 goto :fail

echo.
echo [3/3] Starting the editor (npm run dev)
echo       When it says ready, open http://localhost:5848/ in desktop
echo       Chrome or Edge, then choose New Project.
echo       Leave this window open. Press Ctrl+C to stop the editor.
call npm run dev
goto :end

:nonode
echo.
echo Node.js was not found. Install Node.js 22.12 or newer from
echo https://nodejs.org/ - tick "Add to PATH" in the installer -
echo then run this file again.
goto :failpause

:oldnode
echo.
echo Node.js 22.12 or newer is required. Your version:
node -v
echo Install a current LTS from https://nodejs.org/ and run this again.
goto :failpause

:fail
echo.
echo Something above failed. Scroll up for the actual error.
echo Common fixes: internet connection for the download, Node.js 22.12+
echo (node -v), and free port 5848. See INTEGRATION.md.
goto :failpause

:failpause
pause
exit /b 1

:end
echo.
echo Editor stopped.
pause
