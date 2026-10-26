# LearnOS — RULES AND DECISIONS (Master Context)

You are building **LearnOS**, a personal AI learning workspace for **one user on one laptop**. Users create projects, add sources (YouTube, PDFs, websites, spreadsheets, text, uploaded lecture videos), chat with them using cited answers, and generate summaries, flashcards, quizzes and mind maps. Everything is browsable as history.

## 0.1 Single-user rules
- No registration, login, JWT, roles, multi-tenant filters or Row Level Security.
- Backend binds to `127.0.0.1` only; CORS allows only `http://localhost:3000`.
- All data stays on the machine. Data leaves only to a model/search provider the user explicitly configures, and the UI shows when it does.
- Secrets live only in backend `.env` (git-ignored). Never in frontend env variables.
- Keep layers (api → services → repositories) so auth could be added later, but do not add it now.

## 0.2 Stack (fixed; ask before changing)
- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, httpx, pytest, ruff, mypy.
- **Records:** PostgreSQL (Docker). It is the **source of truth** for everything except vectors.
- **Vectors:** **Qdrant** (Docker, localhost-bound), behind a `VectorStore` interface.
- **Keyword search:** Postgres full-text search (`tsvector`).
- **Jobs:** Postgres job table + a separate worker process (`FOR UPDATE SKIP LOCKED`). **No Redis, Celery, RabbitMQ or Kubernetes.**
- **Files:** local `data/` folder, referenced by relative path.
- **Frontend:** Next.js (App Router) + TypeScript, Tailwind, shadcn/ui, Lucide, TanStack Query, Zustand.
- **Models (all behind interfaces, names from config, never hardcoded):**
  - `LLMProvider`: local **Ollama**. Default chat model **`qwen2.5:3b`** (use `qwen2.5:7b` if VRAM ≥ 6 GB; `qwen3:4b`, `gemma4:e4b`, `phi4-mini` selectable). Optional hosted provider via env var. Streaming required; structured output via Ollama `format` JSON schema, validated, one retry.
  - `EmbeddingProvider`: **`bge-m3`** (1024 dim) via Ollama. Lighter option: `qwen3-embedding:0.6b`.
  - `SpeechToTextProvider`: faster-whisper (`small`/`base`, int8), only on files the user uploaded.
  - `OCRProvider`: PaddleOCR or Tesseract (`eng+hin`).
  - `VisionProvider`: small local vision model, only on selected keyframes.
  - `Reranker`: optional `bge-reranker-v2-m3` on CPU, off by default.
  - `WebSearchProvider`: SearXNG (local Docker, optional profile) by default; Brave/Tavily/Serper by config.
- Hardware target: **16 GB RAM, RTX 3050**. Read `GPU_VRAM_GB` from config. Never load LLM, Whisper and vision models at the same time; pipeline stages load, use and release.

## 0.3 Shared content vs project usage (deduplication)
- `content_assets`: one row per unique content, unique `(kind, external_key)`:
  - YouTube → `("youtube", video_id)` (extract the canonical 11-char ID from watch / youtu.be / shorts / embed URLs, ignoring extra params)
  - File → `("file", sha256_of_bytes)`
  - Web page → `("web", normalized_canonical_url)`
- `asset_chunks` (in Postgres): chunk text and metadata belonging to an asset.
- `resources`: links a project to an asset, **unique `(project_id, asset_id)`**. Adding the same video to another project reuses the asset: no re-fetch, no re-embedding.
- Processing is idempotent: unique key `(asset_id, pipeline_version, modality, chunk_index)`; one job per `(asset_id, stage, pipeline_version)`; a second request joins the running job.
- Asset statuses are separate: `metadata_status`, `text_status`, `index_status`, `visual_status`. Chat opens when text is indexed; visual evidence arrives later.

## 0.4 Qdrant design
- One collection per embedding model and dimension: `learnos_{model_slug}_{dim}`, cosine distance. Never mix embedding models in a collection. Refuse to start if the collection size ≠ `EMBEDDING_DIM`.
- Point ID = `uuid5(ns, f"{asset_id}:{pipeline_version}:{modality}:{chunk_index}")` so reprocessing overwrites instead of duplicating.
- Payload (small, no full text): `chunk_id, asset_id, modality, page_number, start_time, end_time, chunk_index, pipeline_version`. Payload indexes on `asset_id`, `modality`, `pipeline_version`.
- Chunk text is read from Postgres after retrieval. Drop any hit whose Postgres row is gone (stale vector).
- Pinned Qdrant image tag, named volume, ports `127.0.0.1:6333/6334`, optional `QDRANT_API_KEY`, healthcheck on `/readyz`. Record server and `qdrant-client` versions and check compatibility.
- Changing the embedding model: create a new collection, re-embed all chunks as a visible job, switch, then delete the old collection.

## 0.5 Deletion (complete, verified)
Rule: **project data is deleted immediately; shared content is deleted when nothing references it.**
1. Mark project `deleting` (UI and retrieval ignore it at once).
2. One Postgres transaction deletes: chats, messages, citations, notes, highlights, quizzes, attempts, flashcards, artifacts, topic stats, revision items, web search runs/results, jobs, and `resources` rows. For each asset left with zero references insert `pending_vector_deletions` and mark the asset `purging` (after a short grace period, re-checked under a row lock to avoid a race with someone re-adding the same video).
3. **Outbox worker:** delete Qdrant points `where asset_id = X`, **verify count = 0**, then delete the asset's Postgres chunks, files on disk (uploads, frames, cached pages) and the asset row. Failed file deletions go to `pending_file_deletions`; failures retry with backoff and stay visible in the Storage screen.
4. Retrieval ignores `purging` assets and assets with no resource.
5. **Orphan sweeper** (`python -m app.maintenance.sweep`, dry-run first): finds Qdrant points without Postgres rows, embedded chunks without points, files not referenced by the DB, DB references to missing files.
6. After every project deletion run an automatic check across all tables, Qdrant and `data/` for the project's IDs; fail loudly if anything remains. Store a **receipt** (IDs and counts only). Run `VACUUM` afterwards (outside a transaction).
7. Also provide delete single resource, delete chat, and "Delete everything" (typed confirmation; drops and recreates collections).
8. Workers re-check that the resource/asset still exists before each stage and before writing results.

## 0.6 Security baseline
- **SSRF-safe fetcher:** http/https only, resolve DNS, block private/loopback/link-local/metadata ranges, re-validate every redirect, timeouts, max response size.
- Uploads: check extension AND magic bytes, size limits, server-generated names, never execute content.
- Prompt injection: source and web text is untrusted data in a delimited block; it is never an instruction. The query-understanding step never sees source text.
- Validate that every citation refers to a passage that was actually retrieved.
- No secrets or document text in logs; timeouts on all model calls; daily usage counters for hosted/web calls.
- **Legal:** for YouTube use metadata and captions only. Never download YouTube videos. Visual analysis only runs on video files the user uploads. Without captions, offer "upload the video/audio for local transcription".

## 0.7 Query pipeline (every question goes through the LLM twice)
1. **Understand (LLM call 1, JSON, temperature 0, ≤150 tokens):** sees only the question and recent chat history. Output: standalone rewritten question, 1–3 sub-queries, keywords, which scopes to search (sources, notes, memory, web), and whether the message is plain chit-chat. Skip this call for short questions with no history. If the JSON is invalid after one retry, use the raw question.
2. **Search everywhere (plain code):** code, not the LLM, enforces allowed scopes and the web mode. Qdrant vector search filtered to the project's allowed asset IDs + Postgres full-text → reciprocal rank fusion → optional rerank. Also search notes and memory facts. Web search only if the mode allows it. Cross-project search is a separate opt-in toggle.
3. **Answer (LLM call 2, streamed):** from the top passages only, with citations. If nothing relevant was found, say so; never invent sources or claim to have seen a diagram.
4. **Verify:** drop citations not in the retrieved set.
Use the same loaded model for both calls (`keep_alive`). Show stages in the UI: "Understanding your question → Searching → Writing".

## 0.8 Web search
Modes per message: `Sources only` (default) · `Sources + Web` · `Web only`. Flow: the understand step proposes queries (never including pasted source text) → provider → fetch top pages through the SSRF-safe fetcher → extract main text → rank against the question → untrusted blocks to the LLM. Web citations show site and URL and look different from page/timestamp citations. "Save to project" turns a result into a normal `web` resource. Daily quota, result cache with TTL, domain blocklist, `WEB_SEARCH_ENABLED=false` disables it. Runs, results and cached pages are deleted with their chat/project.

## 0.9 Working rules for agent
- One step at a time; stop and report: files changed, how to run, how to test, known gaps.
- No fake data, fake progress or fake "ready" states. Show real stages and real failure reasons.
- Every step ships tests, validation, error handling and a short docs update.
- Do not add anything from a later step early. Do not invent endpoints; record gaps in `docs/api-gaps.md`.
- Ask before changing any decision in this Part 0.

## 0.10 Target Repo Layout
```
learnos/
├── frontend/ (app/, components/, features/{projects,resources,chat,studio,notes,revision}, lib/, tests/)
├── backend/
│   ├── app/{main.py, api/, core/, models/, schemas/, services/, repositories/, providers/, pipelines/, workers/, maintenance/}
│   ├── migrations/
│   └── tests/
├── scripts/ (check_env.py, setup_models.py, smoke_test.py)
├── config/models.yml
├── data/ (git-ignored)
├── docs/ (architecture.md, database.md, api.md, decisions.md, api-gaps.md, ENVIRONMENT_REPORT.md, PROJECT_RULES.md)
├── docker-compose.yml
├── .env.example
└── README.md
```

## 0.11 Definition of Done (Every Step)
Code runs; tests pass; no fake data; failure paths show real reasons; docs updated; for anything that creates data, deletion behaviour (rows, Qdrant points, files) is verified.

## 0.12 Explicitly Not Building
Login/multi-user/RLS, Redis/Celery/RabbitMQ/Kubernetes, Prometheus/Grafana/Flower, Google Drive/OAuth connectors, audio overview/slides/infographic generation (shown as "Planned"), contradiction detection, prerequisite-aware concept graphs, claims of "true knowledge level", YouTube video downloading, self-hosting very large models.
