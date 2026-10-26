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
8. **Interactive Frontend Workspace (Module 8):** Complete responsive workspace UI in Next.js 14 App Router, Tailwind CSS, and Lucide icons:
   - Workspace Manager: Project switcher, creation modal, delete project with deletion receipts.
   - Resource Intake: Drawers for YouTube, Web, and PDF/media uploads with live status chips and retry actions.
   - Grounded Chat: Multi-session chat thread, mode pills, and interactive citation chips (jumping to timestamps/pages).
   - Notes & Highlights: Dual-pane markdown editor with anchored highlights viewer.
   - Quiz Center: Interactive quiz generator, option selector, and score breakdown with explanations.
   - Spaced Repetition Player: 3D flip-card deck with SM-2 recall rating buttons (0–5).
   - Study Guides: Artifact synthesizer and formatted view.
   - System Diagnostics: Live probe of backend, PostgreSQL latency, pgvector version, and one-click orphan sweeper.

---

## Prerequisites
- **Python:** 3.12 or 3.13
- **Docker & Docker Compose:** for PostgreSQL + `pgvector`
- **Node.js:** v18+ or v20+ (for Next.js frontend)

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
# From repository root, create virtual environment if not already present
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

### 4. Run the Frontend
In a separate terminal:
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000` in your browser.

---

## Testing & Code Quality

### Backend Tests (64 Passing Tests)
```bash
# Run test suite
backend\.venv\Scripts\pytest backend

# Code linting (0 errors)
backend\.venv\Scripts\ruff check backend

# Type checking (0 errors across all 77 files)
backend\.venv\Scripts\mypy backend --config-file backend\pyproject.toml
```

---

## Monorepo Layout

```
learnos/
├── frontend/            (Next.js App Router, Tailwind CSS, Lucide icons)
│   ├── src/app/         (App layout, master workspace navigation)
│   └── src/features/    (Features: projects, resources, chat, notes, quizzes, flashcards, artifacts, diagnostics)
├── backend/
│   ├── app/             (FastAPI, core, api, models, schemas, services, repositories, providers, pipelines, workers)
│   ├── migrations/      (Alembic database migrations)
│   └── tests/           (Pytest test suite - 64 unit & integration tests)
├── data/                (Local storage for uploads, extracted audio/frames — git-ignored)
├── docs/                (architecture.md, database.md, api.md, decisions.md, PROJECT_RULES.md)
├── docker-compose.yml   (PostgreSQL + pgvector container, optional SearXNG)
├── .env.example         (Template for backend environment configuration)
└── README.md
```
