# LearnOS — Personal AI Learning Workspace

LearnOS is a **single-user, local-first personal AI learning workspace** designed to run on a single machine. It extracts and indexes content from YouTube lectures, PDFs, websites, and uploaded lecture video recordings so you can chat with your sources, receive cited answers, and generate notes, flashcards, and quizzes.

All data stays strictly local in PostgreSQL (via Docker Compose) and the local `data/` directory.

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
Open `http://localhost:3000` in your browser. The system diagnostics dashboard will display live health of the API, PostgreSQL connection, pgvector extension, and hardware configuration.

---

## Testing & Code Quality

### Backend Tests
```bash
# Run test suite
backend/.venv/Scripts/pytest backend

# Code linting
backend/.venv/Scripts/ruff check backend

# Type checking
backend/.venv/Scripts/mypy --config-file backend/pyproject.toml backend/app
```

### Frontend Linting
```bash
cd frontend
npm run lint
```

---

## Monorepo Layout

```
learnos/
├── frontend/            (Next.js App Router, Tailwind CSS, shadcn/ui, TanStack Query)
│   ├── src/app/         (App layout, health diagnostics page)
│   └── src/features/    (Feature modules: projects, resources, chat, notes, quizzes, flashcards)
├── backend/
│   ├── app/             (FastAPI, core, api, models, schemas, services, repositories, providers, pipelines, workers)
│   ├── migrations/      (Alembic database migrations)
│   └── tests/           (Pytest test suite)
├── data/                (Local storage for uploads, extracted frames — git-ignored)
├── docs/                (architecture.md, database.md, api.md, decisions.md, PROJECT_RULES.md)
├── docker-compose.yml   (PostgreSQL + pgvector container, optional SearXNG)
├── .env.example         (Template for backend environment configuration)
└── README.md
```
