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
  - `EmbeddingProvider`: BGE-M3 (1024d) or multilingual-e5.
  - `LLMProvider`: Local Ollama (3B–4B 4-bit) or hosted OpenAI/Gemini.
  - `SpeechToTextProvider`: faster-whisper (int8) for user-uploaded media.
