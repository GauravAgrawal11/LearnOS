# LearnOS — Personal AI Learning Workspace

LearnOS is a **single-user, local-first personal AI learning workspace** designed to run entirely on a local machine (optimized for a 4–6 GB VRAM GPU such as an RTX 3050). It extracts and indexes content from YouTube lectures, PDFs, websites, and lecture recordings so you can chat with your sources, receive verified cited answers, and generate notes, flashcards with spaced repetition, and quizzes.

All data stays strictly local in PostgreSQL (with `pgvector` via Docker Compose) and the local `data/` directory.

---

## Architecture & Features (Modules 1–8 Completed)

1. **Monorepo Foundation & Health Engine (Module 1):** FastAPI server bound strictly to `127.0.0.1:8000`, live system diagnostics endpoint (`/health`), background worker heartbeat, and Next.js frontend skeleton.
2. **Unified Data Model & Complete Deletion (Module 2):** Single PostgreSQL + pgvector schema, deduplicated `content_assets` keyed by `(kind, external_key)`, project CRUD (`/projects`), complete deletion engine cascading without leftovers, and orphan sweeper (`/maintenance/sweep`).
3. **Resource Intake & Job Queue (Module 3):** Deduplicating intake for YouTube IDs, Web URLs, and file uploads (SHA-256 + magic bytes). Strict SSRF defense blocking loopback, link-local, private, and cloud metadata IPs across all redirect hops. Robust PostgreSQL job queue (`FOR UPDATE SKIP LOCKED`) with exponential backoff and stale lock crash recovery.
4. **Extraction & Processing Pipelines (Module 4):**
   - Modality-aware chunker with visual/timestamp anchors (`[p.18]`, `[▶️ 12:34]`).
   - YouTube transcripts & oEmbed metadata extraction.
   - PDF page extraction and text structuring via PyPDF.
   - SSRF-safe web article extraction via BeautifulSoup4.
   - Faster-Whisper audio transcription and deterministic/sentence-transformer embeddings.
5. **Project-Scoped Retrieval & Vector Store (Module 5):** Pgvector `<=>` cosine similarity search strictly scoped to resources linked to the active project (`/projects/{id}/search`).
6. **Grounded Chat, Citations & Web Search (Module 6):**
   - Delimited prompt injection defense for untrusted source content.
   - Real verified citation matching (`[p.X]`, `[▶️ MM:SS]`, `[Web: title]`).
   - 3 retrieval modes: `sources_only` (🔒 Sources Only), `sources_and_web` (🌐 Sources + Web), and `web_only` (🔍 Web Only).
   - Real-time token streaming and message persistence.
7. **Study Tools (Module 7):**
   - Notes & Highlights: Note editor with Markdown and resource text highlights anchored to page/timestamp.
   - Quizzes: LLM structured question generation, retry validation, attempt scoring, and topic mastery tracking.
   - Spaced Repetition Flashcards: SuperMemo SM-2 algorithm schedule tracking (quality 0–5, ease factor, interval calculation).
   - Study Artifacts: Executive summaries, cheat sheets, glossaries, and timelines.
8. **Interactive Frontend Workspace (Module 8):** Complete responsive workspace UI in Next.js 14 App Router, Tailwind CSS, and Lucide icons.
9. **Visual Pipeline for Uploaded Lecture Videos (Module 9):**
   - Scene & slide change keyframe extraction at 1 fps using frame difference & histogram correlation.
   - Near-identical frame deduplication with per-video frame capping (`MAX_VIDEO_FRAMES`).
   - Tesseract OCR extraction on keyframes.
   - Vision Language Model (Ollama LLaVA / mock) inference on diagrams, equations, and charts based on Canny edge density & math heuristics.
   - Creates and indexes `ocr` and `visual` modality chunks with `[Slide ▶ MM:SS]` / `[Visual ▶ MM:SS]` citations, linked to the nearest speech transcript chunk.
   - Independent `visual_status` allowing grounded chat to function before visual analysis completes.
   - Complete asset deletion cascades to all stored frames on disk and visual chunks.
10. **Evaluation, Hardening, Backup & Export (Module 10):**
    - **Retrieval Evaluation Harness:** Automated evaluation script (`backend/scripts/evaluate_retrieval.py`) evaluating Recall@k, MRR, and search latency across configurations (dense vs hybrid search, chunk sizes 250/500/1000) using `docs/eval/benchmark_dataset.json`, generating `docs/eval/report.md`.
    - **Citation-Support Checker:** Fact grounding verification (`backend/scripts/check_citations.py`) analyzing cited chunks for claims and flagging unsupported statements.
    - **Hardening:** Timeouts (`LLM_TIMEOUT_SECONDS`, `WHISPER_TIMEOUT_SECONDS`), sliding-window model rate limiting with HTTP 429 & `Retry-After`, upload quota enforcement (`MAX_UPLOAD_SIZE_BYTES = 100MB`), sensitive credential masking in structured logs, and SSRF defenses.
    - **Project Export & Import:** Single-click export of projects to self-contained ZIP archives (`GET /projects/{id}/export`) with `project.json`, `manifest.json`, and Markdown notes with YAML frontmatter, and round-trip restore (`POST /projects/import`).
    - Full system backup and disaster recovery instructions documented in `docs/backup_restore.md`.

---

## Prerequisites
- **Python:** 3.12 or 3.13
- **Docker & Docker Compose:** for PostgreSQL + `pgvector`
- **Node.js:** v18+ or v20+ (for Next.js frontend)
- **Ollama:** for local LLM and Vision models (optional for mock mode)

---

## Ollama Model Setup (Local GPU Optimization)

Pull the models recommended for 4–6 GB VRAM GPUs (e.g., RTX 3050):
```bash
# Chat LLM (Fast, high-quality instruction following)
ollama pull llama3.2:3b

# Vision Language Model for slide diagrams and equations (Module 9)
ollama pull llava:7b

# Dense Embedding Model (1024-dim, multilingual)
ollama pull nomic-embed-text
```

---

## Quickstart

### 1. Start the Database (PostgreSQL + pgvector)
```bash
docker compose up -d
```
Verify the container is healthy:
```bash
docker compose ps
```

### 2. Set Up the Backend
In a terminal:
```bash
# Create virtual environment if not already present
python -m venv backend/.venv

# Activate virtual environment (Windows PowerShell)
.\backend\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r backend/requirements.txt -r backend/requirements-dev.txt

# Copy environment variables
cp .env.example backend/.env

# Run FastAPI backend (bound to 127.0.0.1:8000 only)
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Backend API will be live at: `http://127.0.0.1:8000`  
Health check endpoint: `http://127.0.0.1:8000/health`  
Deep health probe: `http://127.0.0.1:8000/health/deep`

### 3. Run the Background Worker
In a separate terminal:
```bash
cd backend
.\.venv\Scripts\Activate.ps1
python -m app.workers.run
```
To run a single heartbeat check:
```bash
python -m app.workers.run --once
```

### 4. Run the Evaluation & Citation Verification Scripts
```bash
# Run retrieval evaluation benchmark matrix
python backend/scripts/evaluate_retrieval.py

# Run citation grounding and support verification
python backend/scripts/check_citations.py
```

### 5. Run the Frontend
In a separate terminal:
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000` in your browser.

---

## Testing & Code Quality

```bash
# Run full backend test suite (unit, integration & pipeline tests)
backend\.venv\Scripts\pytest backend

# Code linting (0 errors)
backend\.venv\Scripts\ruff check backend

# Type checking (0 errors across all 99 source files)
backend\.venv\Scripts\mypy backend --config-file backend\pyproject.toml
```

---

## Backup & Recovery

- **Export Project (ZIP):** `GET /projects/{id}/export` downloads a complete bundle including `project.json`, `manifest.json`, and Markdown notes.
- **Import Project (ZIP):** `POST /projects/import` restores the project graph atomically.
- **Full Database Dump:** `docker exec -t learnos-db pg_dump -U postgres -d learnos > backup_learnos.sql`
- Detailed recovery instructions are in `docs/backup_restore.md`.
