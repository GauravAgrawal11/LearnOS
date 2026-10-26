# Architectural Decision Records (ADRs)

## ADR-001: Single-User, Local-First Architecture
- **Context:** LearnOS is built for a single learner on their own workstation.
- **Decision:** Strip out registration, login, JWT verification, multi-tenant database partitioning, and row-level security. Bind backend strictly to `127.0.0.1`.
- **Consequences:** Dramatically lower complexity, zero external server dependencies, guaranteed privacy, and reduced attack surface.

## ADR-002: PostgreSQL + pgvector as Unified Data & Vector Store
- **Context:** Content assets and vectors need strict synchronization during updates and deletions. Separate vector databases (e.g. Pinecone, Qdrant, Chroma) create dual-write and orphan cleanup issues.
- **Decision:** Use PostgreSQL with the `pgvector` extension for both relational data and vector storage in one transactional database.
- **Consequences:** Project and asset deletions are fully transactional (`ON DELETE CASCADE`). Zero orphaned vectors.

## ADR-003: PostgreSQL-Backed Job Queue with SKIP LOCKED
- **Context:** Background jobs (transcription, OCR, chunking, embedding) require persistence and retry handling.
- **Decision:** Use a `jobs` table with `FOR UPDATE SKIP LOCKED` polled by `python -m app.workers.run` instead of introducing Redis, Celery, or RabbitMQ.
- **Consequences:** Fewer infrastructure moving parts; worker status and queue are transactional with database state.

## ADR-004: Deduplication of Content Assets
- **Context:** Users may add the same YouTube lecture or PDF to multiple projects.
- **Decision:** Separate `content_assets` (content keyed by hash or canonical video ID) from `resources` (project membership).
- **Consequences:** Reusing resources across projects incurs zero duplicate disk usage and zero duplicate embedding/transcription costs.

## ADR-005: Strict VRAM Budgeting for RTX 3050 (4–6 GB VRAM)
- **Context:** Large Language Models (LLM), Whisper speech-to-text, and Vision Language Models (VLM) cannot run concurrently within 4–6 GB VRAM.
- **Decision:** Pipeline stages must load a model, execute the batch, and release the memory before launching another model stage.
- **Consequences:** Smooth operation on consumer laptop hardware without Out-Of-Memory (OOM) crashes.
