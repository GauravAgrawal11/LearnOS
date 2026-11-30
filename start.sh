#!/usr/bin/env bash
# LearnOS Master Startup Script (macOS / Linux)
# Starts Backend (FastAPI), Worker (Ingestion & OCR), and Frontend (Next.js)

set -e
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_ROOT"

echo "========================================================"
echo "          LearnOS - Master Startup (macOS/Linux)        "
echo "========================================================"

# Activate virtualenv if present
if [ -d "$PROJECT_ROOT/backend/.venv" ]; then
    source "$PROJECT_ROOT/backend/.venv/bin/activate"
fi

# Check Ollama
if curl -s http://127.0.0.1:11434/api/tags > /dev/null 2>&1; then
    echo "[OK] Ollama is running"
else
    echo "[WARN] Ollama is not responding on http://127.0.0.1:11434"
fi

# Launch backend in background
echo "Starting Backend Server on http://127.0.0.1:8000..."
(
    cd "$PROJECT_ROOT/backend"
    python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
) &
BACKEND_PID=$!

# Launch worker in background
echo "Starting Ingestion Worker..."
(
    cd "$PROJECT_ROOT/backend"
    python -m app.workers.run
) &
WORKER_PID=$!

# Launch frontend in background
echo "Starting Frontend Web App on http://localhost:3000..."
(
    cd "$PROJECT_ROOT/frontend"
    npm run dev
) &
FRONTEND_PID=$!

echo "========================================================"
echo " All services running in background!"
echo " Web UI:     http://localhost:3000"
echo " API Docs:   http://127.0.0.1:8000/docs"
echo " Press Ctrl+C to terminate all services."
echo "========================================================"

trap "kill $BACKEND_PID $WORKER_PID $FRONTEND_PID 2>/dev/null; exit 0" SIGINT SIGTERM
wait
