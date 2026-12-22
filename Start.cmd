@echo off
title 3D Shorts Studio
cd /d "%~dp0"
set "NODE=node"
where node >nul 2>nul && goto run
if exist "%ProgramFiles%\nodejs\node.exe" set "NODE=%ProgramFiles%\nodejs\node.exe" && goto run
echo.
echo  This app needs Node.js (free). Installing it now, Windows may ask for permission.
winget install --exact --id OpenJS.NodeJS.LTS --source winget --accept-package-agreements --accept-source-agreements
set "NODE=%ProgramFiles%\nodejs\node.exe"
if not exist "%NODE%" (
  echo  Could not install it. Get it from https://nodejs.org and start this file again.
  pause
  exit /b 1
)
:run
"%NODE%" app\server.mjs --open
if errorlevel 1 pause
