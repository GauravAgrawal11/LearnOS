@echo off
title LearnOS - Master Launcher
color 0F
echo ========================================================
echo               LearnOS System Launcher
echo ========================================================
echo.
cd /d "%~dp0"

echo Launching 1. Backend Server (FastAPI on http://127.0.0.1:8000)...
start "LearnOS Backend" cmd /k "run_backend.bat"

echo Launching 2. Ingestion Worker...
start "LearnOS Worker" cmd /k "run_worker.bat"

echo Launching 3. Frontend Web App (Next.js on http://localhost:3000)...
start "LearnOS Frontend" cmd /k "run_frontend.bat"

echo.
echo ========================================================
echo  All 3 services have been launched in separate windows!
echo  Opening browser at: http://localhost:3000
echo ========================================================
ping 127.0.0.1 -n 4 >nul
start http://localhost:3000
