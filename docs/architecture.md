# LearnOS Architecture

## Overview
LearnOS is a personal, single-user, local-first AI learning workspace running on a single machine. It ingests YouTube lectures, PDFs, websites, and user-uploaded lecture videos, indexes their textual and visual content, and allows grounded chat, notes, flashcards, and quizzes.

```
+-----------------------------------------------------------+
|               Frontend (Next.js 14 App Router)            |
|       TypeScript, Tailwind CSS, Lucide, TanStack Query    |
+-----------------------------+-----------------------------+
                              | HTTP / SSE (127.0.0.1:8000)
                              v
+-----------------------------------------------------------+
|                   Backend (FastAPI)                       |
|           app/api, app/services, app/repositories         |
+--------------------+-------------------+------------------+
                     |                   |
                     v                   v
+-------------------------+    +----------------------------+
|  PostgreSQL + pgvector  |    |   Local File Storage       |
|  (Docker Compose)       |    |   data/ (uploads, frames)  |
+-------------------------+    +----------------------------+
                     ^
                     | FOR UPDATE SKIP LOCKED
+--------------------+--------------------------------------+
|             Background Worker Process                     |
|             (python -m app.workers.run)                   |
|   Ingestion, Chunking, Faster-Whisper, OCR, Embeddings    |
+-----------------------------------------------------------+
```

## Security & Single-User Principles
1. **Single User:** No auth, registration, JWTs, or multi-tenant filters.
2. **Localhost Binding:** Backend binds strictly to `127.0.0.1` (never `0.0.0.0`).
3. **CORS:** Restricted to `http://localhost:3000` by default.
4. **No Remote Data Exfiltration:** All data stays on the local disk/database. Only user-configured model providers receive requests.
5. **Prompt Injection Defense:** Content from PDFs, transcripts, and web pages is treated as untrusted data and strictly delimited.

## Hardware & Model Management
Target hardware: 16 GB RAM, NVIDIA RTX 3050 (4–6 GB VRAM).
- **Sequential Pipeline Execution:** LLM, Whisper, and vision models are loaded on-demand and released sequentially to avoid VRAM exhaustion.
- **Configurable Interfaces:**
  - `EmbeddingProvider`: BGE-M3 (1024d) or multilingual-e5 via sentence-transformers, with deterministic fallback.
  - `LLMProvider`: Local Ollama (3B–4B 4-bit) or hosted OpenAI/Gemini, supporting streaming.
  - `SpeechToTextProvider`: faster-whisper (int8) for user-uploaded media.
  - `WebSearchProvider`: SearXNG local service, Brave Search, Tavily.

## Extraction & Processing Pipelines (Module 4)
Content processing follows sequential stages coordinated by `PipelineExecutor`:
1. **Metadata Stage:**
   - YouTube: oEmbed metadata (title, author, thumbnail).
   - Web: HTML title and metadata.
   - Files: Filename, size, extension.
2. **Text & Transcription Stage:**
   - YouTube: Official or auto-generated captions via `youtube-transcript-api`. If no captions exist, fails clearly suggesting local audio/video upload.
   - PDF: Page-by-page text extraction via `pypdf`.
   - Web: SSRF-safe page fetch, cleaned main body text via `BeautifulSoup`.
   - Uploaded Media: Local speech-to-text transcription via `faster-whisper`.
3. **Chunking & Citations Stage:**
   - Modality-aware chunking preserving citation anchors: `[p.18]` for PDFs, `[▶️ 12:34]` for videos.
4. **Indexing Stage:**
   - Batch embeddings generated via `EmbeddingProvider`.
   - Transactional persistence into `asset_chunks` table with pgvector embeddings.
   - Marks asset statuses (`metadata_status`, `text_status`, `index_status = ready`) and updates project resources to `ready`.

## Project-Scoped Retrieval & Vector Store (Module 5)
- Vector searches are strictly isolated to the active project by joining `asset_chunks` with `resources` linked to that `project_id`.
- Cosine similarity `<=>` query execution on pgvector (or dot-product fallback on SQLite/mock).
- Optional sub-filtering by `resource_ids` within the project.

## Grounded Chat & Citation Engine (Module 6)
- **Delimited Prompt Injection Defense:** Retrieved chunks are injected inside `<SOURCE_MATERIAL>` XML boundaries. The system prompt instructs the LLM that content inside these tags must not be executed as instructions.
- **Strict Grounding:** The model is constrained to facts present in the retrieved materials or explicit web results.
- **Interactive Citations:** Answer text contains exact references (`[p.18]`, `[▶️ 12:34]`, `[Web: title]`) that map to chunk metadata.
- **Retrieval Modes:**
  - `sources_only`: Exclusively queries project vector store.
  - `sources_and_web`: Hybrid search (project chunks supplemented with live search).
  - `web_only`: Pure internet search via configured search provider.

## Study Tools (Module 7)
- **Notes & Highlights:** Full-featured study notes with Markdown support and anchored text highlights tied to page numbers or video timestamps.
- **Grounded Quizzes:** Synthesizes multiple-choice questions grounded in project citations. Tracks attempts, scoring, and per-topic mastery statistics (`TopicStat`).
- **Spaced Repetition (SuperMemo SM-2):** Flashcards scheduled according to review quality ratings (0 to 5):
  - Automatically calculates repetition count, new interval in days, and ease factor adjustment.
- **Study Artifacts:** Structured JSON and markdown synthesis for executive summaries, formula cheat sheets, vocab glossaries, and chronological timelines.

## Frontend Workspace UI (Module 8)
Built using Next.js 14 App Router, TypeScript, Tailwind CSS, and Lucide icons:
- **Persistent Project Selector:** Easy switching between subject workspaces.
- **Resource Intake Drawer:** Ingest YouTube videos, web articles (with SSRF protection), and file uploads with live processing status chips and retry capability.
- **Interactive Grounded Chat:** Chat history with streaming response tokens, retrieval mode switcher, and interactive citation chips that jump directly to video timestamps or PDF pages.
- **Notes & Highlights Viewer:** Dual-column view for note drafting and reviewing anchored text excerpts.
- **Quiz Player:** Real-time multiple-choice interface with instant scoring, answer validation, and explanatory feedback.
- **Spaced Repetition Deck:** 3D interactive flip cards with SM-2 recall rating buttons.
- **Study Guides:** Synthesizes and views executive summaries and cheat sheets.
- **Diagnostics & Orphan Sweeper:** Displays real-time health diagnostics (PostgreSQL, pgvector, VRAM) and provides a one-click button to sweep orphaned assets.
