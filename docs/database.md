# LearnOS Database & Storage Model

## Core Philosophy: Unified PostgreSQL + pgvector
LearnOS uses a single PostgreSQL database with the `pgvector` extension for both relational application state and vector embeddings. This ensures transactional integrity during deletions: when an asset is deleted, its embeddings are removed in the exact same transaction without leaving orphaned vectors.

## Content Deduplication (Section 0.5)
Content is stored once and referenced by projects:

- **`content_assets`**: Unique extracted content identified by `(kind, external_key)`.
  - YouTube: `("youtube", video_id)`
  - Files/PDFs: `("file", sha256_of_bytes)`
  - Web: `("web", normalized_canonical_url)`
- **`resources`**: Represents usage of an asset in a project. Unique constraint on `(project_id, asset_id)`. Adding an existing asset to a new project reuses the existing chunks and vectors with zero re-processing.
- **`asset_chunks`**: Modality-specific chunks (`transcript`, `text`, `ocr`, `visual`) with vector embeddings of dimension `EMBEDDING_DIMENSION` (read from config).

## Deletion Engine (Section 0.6)
- Project-owned rows (chats, messages, notes, quizzes, flashcards, resources) are removed immediately via `ON DELETE CASCADE`.
- Assets whose reference count drops to 0 are marked for purging after a short grace period.
- Physical files in `data/` are deleted post-transaction, with failures queued in `pending_file_deletions`.
- An orphan sweeper (`python -m app.maintenance.sweep`) periodically reclaims untracked files or chunks.
