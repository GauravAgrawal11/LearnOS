# LearnOS

LearnOS is a local-first personal study and research workspace. It ingests PDFs, web pages, YouTube videos, spreadsheets, and lecture recordings into project-scoped indexes so you can ask questions with inline citations, keep Markdown notes and highlights, generate quizzes, and review flashcards with SM-2 spaced repetition.

Everything runs locally on your machine using FastAPI, PostgreSQL (`pgvector`), Qdrant, Next.js, and Ollama.

---

## Stack

- **Backend:** Python 3.12+, FastAPI, SQLAlchemy, PostgreSQL + `pgvector`
- **Worker & Ingestion:** PostgreSQL job queue (`FOR UPDATE SKIP LOCKED`), PyPDF, BeautifulSoup4, `faster-whisper`, OpenCV, Tesseract OCR
- **Models (local):** Ollama (`qwen2.5:7b` / `llama3.2:3b` for chat, `llava:7b` for slide/diagram vision, `bge-m3` / `BAAI/bge-m3` for embeddings)
- **Frontend:** Next.js 14 (App Router), TypeScript, Tailwind CSS, Zustand, React Query
- **Optional Web Search:** SearXNG (Docker profile `web-search`), Brave, Tavily, or Serper

---

## What It Does

- **Resource ingestion & deduplication:** Upload PDFs, spreadsheets, or audio/video files, or add YouTube links and web URLs. Assets are deduplicated by content hash / canonical key, and outbound URL fetches enforce SSRF checks across redirects.
- **Lecture video processing:** Extracts speech transcripts via `faster-whisper`, detects slide/scene changes for keyframes, runs Tesseract OCR, and optionally passes diagrams or equations to a vision model.
- **Grounded chat:** Retrieves chunks scoped strictly to the active project and streams responses with verifiable page, timestamp, or web citations. Supports `sources_only`, `sources_and_web`, and `web_only` modes.
- **Study tools:** Create Markdown notes, save highlights anchored to pages or timestamps, generate quizzes with scoring, review flashcards on an SM-2 schedule, and generate study artifacts (summaries, cheat sheets, glossaries, timelines).
- **Export & cleanup:** Export or restore full projects as self-contained ZIP archives (`/projects/{id}/export`, `/projects/import`), cascade asset deletions across database and disk, and run orphan sweeps (`/maintenance/sweep`).

---

## Repository Layout

```text
.
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers (projects, resources, retrieval, chat, study, studio, memory, models, health, maintenance)
│   │   ├── core/           # Config, DB session, prompts, SSRF checks, rate limiting, logging
│   │   ├── evaluation/     # Retrieval metrics and citation-support checks
│   │   ├── models/         # SQLAlchemy models
│   │   ├── pipelines/      # PDF, web, YouTube, spreadsheet, visual/OCR, chunker, indexer
│   │   ├── providers/      # LLM, embedding, speech, vision, and web search adapters
│   │   ├── repositories/   # Vector store access
│   │   ├── services/       # Business logic, job queue, deletion engine, export/import
│   │   └── workers/        # Background ingestion worker
│   ├── scripts/            # Evaluation and citation verification scripts
│   └── tests/              # Unit, API, and pipeline test suite
├── frontend/               # Next.js 14 workspace UI
├── config/models.yml       # Default model configuration
├── docs/                   # Architecture, API reference, database notes, backup guide, eval dataset
├── scripts/                # Setup, smoke test, and verification scripts
├── docker-compose.yml      # Postgres (pgvector), Qdrant, optional SearXNG
├── start.ps1 / run_all.bat # Windows launchers
└── start.sh                # macOS / Linux launcher
```

---

## Prerequisites

- Python 3.12 or 3.13
- Node.js 18+ (20 recommended)
- Docker & Docker Compose
- [Ollama](https://ollama.com/) (for local LLM, embedding, and vision inference)
- Tesseract OCR and FFmpeg installed on PATH if processing scanned PDFs or video/audio files

---

## Getting Started

### 1. Start infrastructure containers

```bash
docker compose up -d
```

This starts PostgreSQL with `pgvector` (`127.0.0.1:5432`) and Qdrant (`127.0.0.1:6333`). To also start the local SearXNG container for web search:

```bash
docker compose --profile web-search up -d
```

Check container health:

```bash
docker compose ps
```

### 2. Pull local models in Ollama

Default model choices live in `config/models.yml` and `.env.example` (tuned for 4–6 GB VRAM GPUs):

```bash
ollama pull qwen2.5:7b
ollama pull bge-m3
ollama pull llava:7b
```

You can also run `python scripts/pull_qwen_bge.py` to pull `qwen2.5:7b` and `bge-m3` with progress output.

### 3. Configure environment and install dependencies

Create `backend/.env` (or `.env` in the repo root) from `.env.example`:

```bash
cp .env.example backend/.env
```

Set up the Python virtual environment and install backend dependencies:

```powershell
# Windows PowerShell
python -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt -r backend/requirements-dev.txt
```

```bash
# macOS / Linux
python3 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -r backend/requirements.txt -r backend/requirements-dev.txt
```

Install frontend dependencies:

```bash
cd frontend
npm install
cd ..
```

### 4. Run the application

**One-command launchers:**

- Windows (PowerShell): `.\start.ps1` (or double-click `run_all.bat`)
- macOS / Linux: `./start.sh`

**Or run each service in its own terminal:**

1. **API server** (`http://127.0.0.1:8000`, docs at `http://127.0.0.1:8000/docs`):
   ```bash
   cd backend
   uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
2. **Background ingestion worker**:
   ```bash
   cd backend
   python -m app.workers.run
   ```
   Use `python -m app.workers.run --once` for a single heartbeat/poll pass.
3. **Frontend** (`http://localhost:3000`):
   ```bash
   cd frontend
   npm run dev
   ```

Health checks are exposed at `GET /health` and `GET /health/deep`.

---

## Testing, Linting, and Evaluation

### Backend tests & checks

```bash
pytest backend
ruff check backend
mypy backend --config-file backend/pyproject.toml
```

### Frontend checks

```bash
cd frontend
npm run lint
npm run build
```

### Retrieval & citation scripts

```bash
python backend/scripts/evaluate_retrieval.py
python backend/scripts/check_citations.py
python scripts/smoke_test.py
```

---

## Backup & Export

- **Single project:** Export a ZIP bundle with `GET /projects/{id}/export` and restore it with `POST /projects/import`.
- **Full database dump:**
  ```bash
  docker exec -t learnos-postgres pg_dump -U postgres -d learnos > backup_learnos.sql
  ```

See [docs/backup_restore.md](docs/backup_restore.md) for full restore steps and [docs/api.md](docs/api.md) / [docs/architecture.md](docs/architecture.md) for API and system details.
