# LearnOS — Master Context & Project Rules (Single-User, Local-First)

## 0.1 Product Summary
LearnOS is a personal AI learning workspace, built as a single-user, local-first application that runs on one person's laptop.
The user creates *projects* (e.g. "Machine Learning"), adds *resources* (YouTube URLs, PDFs, websites, and uploaded lecture video files), and LearnOS extracts and indexes their content so the user can chat with the sources, get cited answers, and generate summaries, flashcards, and quizzes. All history (projects, resources, chats, notes, quizzes) is preserved and browsable.

---

## 0.2 Single-User Rules (IMPORTANT)
- **Single User:** There is exactly ONE user: the owner of the machine. Do not build registration, login, Supabase Auth, JWTs, roles, multi-tenant filters, or Row Level Security.
- **Local Binding:** The backend binds to `127.0.0.1` only. Never bind to `0.0.0.0` by default. CORS allows only `http://localhost:3000` (configurable).
- **Layered Architecture:** Keep code layered (`api` → `services` → `repositories`) so authentication could be added later, but do not add it now.
- **Local Data Storage:** All data lives on the user's machine (PostgreSQL in Docker volume + a local `data/` folder). No data is sent anywhere except to a model provider the user explicitly configures.
- **Secrets Management:** Secrets (hosted API keys) live only in the backend `.env`. Never expose them to the frontend. `.env` is git-ignored; ship `.env.example`.

---

## 0.3 Hardware and Model Constraints
Target machine: **16 GB RAM, NVIDIA RTX 3050 (assume 4–6 GB VRAM; read it from config `GPU_VRAM_GB`)**.
- **Resource Management:** Never run LLM, Whisper, and vision models simultaneously. Pipeline stages load a model, use it, and release it.
- **Pluggable Model Interfaces:**
  - `EmbeddingProvider` — default: local *BGE-M3* or *multilingual-e5-small/base* via sentence-transformers (CPU or GPU). Embedding dimension comes from config; never hardcode it in more than one place.
  - `LLMProvider` — default: local *Ollama* with a 3B–4B 4-bit model (model name from config; do not hardcode it). Optional hosted provider (OpenAI-compatible or Gemini) enabled by env var. Support streaming.
  - `SpeechToTextProvider` — *faster-whisper* (small or base, int8). Only used on audio from files the user uploaded.
  - `OCRProvider` — PaddleOCR or Tesseract.
  - `VisionProvider` — small local VLM via Ollama, or hosted. Optional, called only on selected keyframes.
  - `Reranker` — optional small cross-encoder, off by default.
  - `WebSearchProvider` — pluggable web search. Default: self-hosted *SearXNG* in Docker Compose (free, private). Alternatives selectable by config: Brave Search API, Tavily, Serper (API key in backend `.env`).
- **Validation:** Small local models produce weaker output. Therefore: validate every structured LLM output (JSON schema), retry once on invalid output, and fail with a clear error rather than storing garbage.

---

## 0.4 Tech Stack
- **Frontend:** Next.js (App Router) + TypeScript, Tailwind CSS, shadcn/ui, Lucide icons, TanStack Query (server state), Zustand (small UI state).
- **Backend:** FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic migrations.
- **Database:** PostgreSQL + *pgvector* (single database for records AND vectors, so deletion is transactional). Run via Docker Compose.
- **Background Jobs:** A PostgreSQL-backed job table + separate worker process (`FOR UPDATE SKIP LOCKED` polling). *No Redis, no Celery, no Kubernetes.*
- **File Storage:** Local folder `data/` (uploads, extracted frames), referenced by relative path in the DB.
- **Tooling:** pytest, ruff, mypy (backend); eslint, prettier, vitest/Playwright (frontend); GitHub Actions CI.
- Vector search sits behind a `VectorStore` interface (pgvector implementation now).

---

## 0.5 Core Design Principle: Shared Content vs. Project Usage (Deduplication)
Content is stored *once*; projects merely reference it.

- `content_assets` = the unique extracted content. One row per unique source, identified by a unique `(kind, external_key)`:
  - YouTube: `("youtube", video_id)` — extract canonical 11-char video ID from any supported URL format (watch, youtu.be, shorts, embed, with extra params/timestamps).
  - PDF / uploaded file: `("file", sha256_of_bytes)`.
  - Website: `("web", normalized_canonical_url)` (lowercase host, strip fragments and tracking params, resolve safe redirects).
- `asset_chunks` = transcript chunks, PDF text chunks, OCR text, and visual descriptions, with embeddings, belonging to an asset.
- `resources` = "this asset is used in this project" with project-specific title/tags. Unique constraint `(project_id, asset_id)`, so the same video cannot be added twice to the same project; adding it to a different project reuses the existing asset with **zero re-fetching, re-embedding or extra cost**.
- **Idempotency:** Unique key `(asset_id, pipeline_version, modality, chunk_index)` on chunks, and jobs keyed by `(asset_id, stage, pipeline_version)`. Retrying never creates duplicates. If a job for the asset is already running, a second request attaches to it instead of starting another.
- **Separate Asset Statuses:** `metadata_status`, `transcript_status` (or `text_status`), `index_status`, `visual_status`. Chat becomes available when text is indexed; visual evidence arrives later without blocking chat.
- **Retrieval Scope:** SQL resolves the *asset IDs belonging to the selected project/resources*, then vector search is restricted to exactly those asset IDs. Chunks of other projects are never retrieved.

---

## 0.6 Core Design Principle: Deletion
**Rule:** *Project-specific data is deleted immediately; shared content is deleted when nothing references it anymore.*

### Deleting a project:
1. Mark the project `deleting` (UI and retrieval ignore it immediately).
2. In ONE transaction, delete the project's chats, messages, citations, notes, highlights, quizzes, quiz attempts, flashcards, artifacts, topic stats, revision items, and resources rows (use `ON DELETE CASCADE` where appropriate).
3. For every asset that lost a reference, count remaining resources. If zero, enqueue `purge_asset` (after a short grace period, e.g. 60 s, re-checking refcount under a row lock to avoid race conditions with someone re-adding the same resource).
4. `purge_asset` deletes the asset's chunks and vectors (transactional), uploaded files, extracted frames, and the asset row.
5. Delete the project row and write a deletion receipt (IDs and counts only, no content).
6. Deleting a single resource uses the same refcount logic. Also implement *"Delete everything"* (wipe all projects, assets, files) behind a typed confirmation.
7. Cancel/skip running jobs for deleted resources: workers must re-check that the resource/asset still exists before each stage and before writing results.

### 0.6.1 Deletion Must Be COMPLETE (Database AND Disk)
When a project is deleted, nothing that belongs only to that project may remain anywhere:
- **Database rows:** project, resources, chats, messages, citations, notes, highlights, quizzes, quiz attempts, flashcards, artifacts, topic stats, revision items, web search runs/results/cached pages, and finished/queued jobs for its resources.
- **Orphaned shared content:** asset row, all `asset_chunks` rows and their embeddings (vectors), extracted text, OCR/visual descriptions.
- **Files on disk:** uploaded PDFs/videos, extracted audio, keyframes, thumbnails, cached web pages, export ZIPs, under `data/`. Delete files AFTER the DB transaction commits; if a file delete fails, record it in a `pending_file_deletions` table and retry (never leave silent leftovers).
- **Caches:** any in-memory or on-disk cache keyed by the deleted IDs.
- **Reclaim space:** after large deletions run `VACUUM` (or let autovacuum run) and reindex vector indexes when needed (never run `VACUUM` inside a transaction).
- **Orphan sweeper:** a maintenance command/job (`python -m app.maintenance.sweep`) that finds and removes chunks without a valid asset, assets without any resource past the grace period, files in `data/` not referenced by DB, and DB references pointing to missing files. Run it on startup in dry-run mode and report findings.
- **Deletion receipt:** store only IDs and counts (rows deleted per table, files deleted, bytes freed). Never store deleted content in logs.
- **Verification:** after every project deletion, run an automatic check that queries every table and `data/` folder for deleted IDs and fails loudly if anything remains.
- **Storage usage screen:** shows disk and DB size per project so the user can observe space being freed.

---

## 0.7 Security Baseline (Single-User)
- **SSRF Protection:** For website fetching: allow only http/https, resolve DNS, block private/loopback/link-local/metadata IP ranges, re-validate every redirect hop, set timeouts, and enforce max response size.
- **File Uploads:** Check extension AND magic bytes, enforce size limits, generate server-side filenames, never trust client filenames, never execute uploaded content.
- **Prompt Injection Defense:** Extracted transcript/PDF/web text is untrusted DATA. Put it in a clearly delimited context block and instruct the model that text inside it is never an instruction.
- **Secrets & Quotas:** No secrets in logs. Add request timeouts, model-call timeouts, and per-day usage counters (useful when using hosted APIs).
- **Legal & Boundaries:** For YouTube, use metadata and captions/transcripts via permitted methods. Do NOT build a feature that downloads YouTube videos. Visual analysis runs on video files the user uploads themselves. If no captions exist for a YouTube video, report clearly and offer to transcribe an uploaded video/audio file locally.

---

## 0.8 Answer Quality Rules (Grounded Chat)
- Answers must be generated strictly from retrieved chunks.
- Citations: `[p.18]` for PDFs, `[▶️ 12:34]` for video (timestamp link `https://www.youtube.com/watch?v=<video_id>&t=<seconds>s` built from validated ID and integer seconds).
- If retrieval finds nothing relevant, clearly state so. Do not invent sources or hallucinate diagrams.
- Verify that cited chunk IDs exist in the retrieved set; drop invalid citations.

---

## 0.9 Working Rules for Agent
- Build **one module at a time**. Do not implement features from later modules early.
- Every module must include: working code, tests, error handling, input validation, and a short update to `docs/`.
- Never fake functionality: no hardcoded sample answers, no fake progress percentages, no marking a resource "ready" before processing actually succeeded.
- Show real processing stages and real failure reasons.
- After each module, report: files changed, how to run it, how to test it, and known limitations.
- Ask the user before changing any decision in this Master Context.

---

## 0.10 Target Repo Layout
```
learnos/
├── frontend/            (Next.js app, features/{projects,resources,chat,notes,quizzes,flashcards})
├── backend/
│   ├── app/{main.py, api/, core/, models/, schemas/, services/, repositories/, providers/, pipelines/, workers/}
│   ├── migrations/
│   └── tests/
├── data/                (git-ignored: uploads, frames)
├── docs/{architecture.md, database.md, api.md, decisions.md, PROJECT_RULES.md}
├── docker-compose.yml   (postgres+pgvector)
├── .env.example
└── README.md
```

---

## 0.11 Web Search Option
Chat has an optional Web search capability. By default, answers come only from the user's own sources; web search is a deliberate, visible choice.
- **Modes (per chat message, toggle in composer):** `Sources only` (default) · `Sources + Web` · `Web only`.
- **Flow:** LLM turns question into 1–3 short search queries (never include large pasted source text or private note content) → `WebSearchProvider` returns title/URL/snippet → select top N results → fetch page content through SSRF-safe fetcher → extract main text → chunk and rank against question (embed on the fly) → pass to LLM as untrusted delimited blocks → answer.
- **Citations:** Web citations show site name and URL and are visually distinct from source citations (e.g., globe icon vs. page/timestamp chips). Never mix them up; answer indicates which claims come from user's sources vs. web.
- **Privacy & Limits:** Show indicator when query leaves machine; log only query text, provider, timestamp. `WEB_SEARCH_ENABLED=false` disables feature entirely. Configurable per-day quota, max pages fetched, timeouts, response size caps, domain blocklist, results cache with TTL.
- **Save to Project:** "Save to project" button converts web result into normal web resource via existing ingestion pipeline.
- **Storage & Deletion:** Search runs, results, cached pages stored per chat (`web_search_runs`, `web_search_results`) and deleted with the chat or project.
- **Safety:** Web page text is untrusted data.
- **Offline Behavior:** If no provider is reachable, disable web modes and explain why.
- Docker Compose includes optional SearXNG service (profile `web-search`) bound to localhost only.
