# LearnOS Master Startup Script (Windows PowerShell)
# Starts Backend (FastAPI), Worker (Ingestion & OCR), and Frontend (Next.js)

$ErrorActionPreference = "Stop"
$WorkspaceRoot = $PSScriptRoot

Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "              LearnOS - One-Click Launcher              " -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan
Write-Host ""

# 1. Setup Environment Paths
$PortableNodePath = Join-Path $WorkspaceRoot "backend\tools\node-v20.18.0-win-x64"
if (Test-Path $PortableNodePath) {
    $env:PATH = "$PortableNodePath;$env:PATH"
    Write-Host "[OK] Using portable Node.js v20 from $PortableNodePath" -ForegroundColor Green
}

$VenvPython = Join-Path $WorkspaceRoot "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    $VenvPython = "python"
}

# 2. Check Ollama Service
Write-Host "Checking local Ollama service..." -NoNewline
try {
    $ollamaCheck = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -Method Get -TimeoutSec 3 -ErrorAction SilentlyContinue
    Write-Host " [ONLINE]" -ForegroundColor Green
} catch {
    Write-Host " [OFFLINE - starting or ensure Ollama is running on 11434]" -ForegroundColor Yellow
}

# 3. Launch Backend Server in new window
Write-Host "Starting Backend Server (FastAPI on http://127.0.0.1:8000)..." -ForegroundColor Cyan
Start-Process cmd.exe -ArgumentList "/k", "run_backend.bat" -WorkingDirectory $WorkspaceRoot

# 4. Launch Ingestion Worker in new window
Write-Host "Starting Ingestion & OCR Worker..." -ForegroundColor Cyan
Start-Process cmd.exe -ArgumentList "/k", "run_worker.bat" -WorkingDirectory $WorkspaceRoot

# 5. Launch Frontend Web App in new window
Write-Host "Starting Frontend Web App (Next.js on http://localhost:3000)..." -ForegroundColor Cyan
Start-Process cmd.exe -ArgumentList "/k", "run_frontend.bat" -WorkingDirectory $WorkspaceRoot

Write-Host ""
Write-Host "========================================================" -ForegroundColor Green
Write-Host " All 3 LearnOS services launched in separate windows!   " -ForegroundColor Green
Write-Host " Open your browser at: http://localhost:3000            " -ForegroundColor Yellow
Write-Host " Backend API Docs at:  http://127.0.0.1:8000/docs       " -ForegroundColor Yellow
Write-Host "========================================================" -ForegroundColor Green
Write-Host ""

Start-Sleep -Seconds 3
Start-Process "http://localhost:3000"
