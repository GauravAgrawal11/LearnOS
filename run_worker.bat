@echo off
title LearnOS - Ingestion Worker
color 0E
echo ========================================================
echo          LearnOS Ingestion and OCR Worker
echo ========================================================
cd /d "%~dp0backend"
.venv\Scripts\python.exe -m app.workers.run
pause
