@echo off
title LearnOS - Next.js Frontend
color 0A
echo ========================================================
echo               LearnOS Web Interface
echo               http://localhost:3000
echo ========================================================
cd /d "%~dp0"
set PATH=%~dp0backend\tools\node-v20.18.0-win-x64;%PATH%
cd frontend
cmd /c npm run dev
pause
