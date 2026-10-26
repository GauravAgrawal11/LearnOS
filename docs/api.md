# LearnOS API Specification

## Conventions
- **Base URL:** `http://127.0.0.1:8000` (strictly local loopback).
- **CORS:** Only `http://localhost:3000` allowed by default.
- **Content Type:** `application/json` (unless SSE or multipart upload).

## Standard Error Format
All errors return a consistent envelope:
```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human readable explanation",
    "details": null
  }
}
```

Common error codes:
- `NOT_FOUND`: Resource does not exist (404)
- `CONFLICT`: Unique constraint or state conflict (409)
- `VALIDATION_ERROR`: Input parameters failed schema validation (422)
- `DATABASE_UNAVAILABLE`: Database connectivity down (503)
- `INTERNAL_SERVER_ERROR`: Unhandled error (500)

## Implemented Endpoints

### `GET /health`
Returns real-time health diagnostics for the backend, database connection, pgvector extension, and hardware configuration.

#### Response (200 OK or 503 Service Unavailable)
```json
{
  "status": "ok",
  "version": "0.1.0",
  "timestamp": "2026-10-26T14:00:00Z",
  "database": {
    "connected": true,
    "latency_ms": 1.45,
    "pgvector_installed": true,
    "pgvector_version": "0.5.1",
    "error": null
  },
  "config": {
    "app_env": "development",
    "gpu_vram_gb": 4,
    "embedding_model": "BAAI/bge-m3",
    "embedding_dimension": 1024,
    "llm_provider": "ollama",
    "llm_model": "llama3.2:3b",
    "web_search_enabled": false
  }
}
```
Status values:
- `"ok"`: Database is reachable and `pgvector` extension is active.
- `"degraded"`: Database is reachable but `pgvector` extension is missing.
- `"unhealthy"`: Database connection failed (HTTP 503).

### `POST /projects`
Creates a new project.
- **Body:** `{"name": "Machine Learning", "description": "Optional notes"}`
- **Response:** `201 Created` with project details.

### `GET /projects`
Lists all active projects with their resource count and activity timestamps.
- **Response:** `200 OK` `[{ id, name, description, status, resource_count, created_at, last_activity_at }]`

### `GET /projects/{project_id}`
Retrieves a project by its UUID.
- **Response:** `200 OK` or `404 Not Found`.

### `PATCH /projects/{project_id}`
Updates project name or description.
- **Body:** `{"name": "Updated", "description": "New description"}`
- **Response:** `200 OK`.

### `DELETE /projects/{project_id}`
Deletes a project, cascading immediately to child entities, queuing unreferenced assets for purging, and returning a deletion receipt.
- **Response:** `200 OK` with `DeletionReceiptResponse` (IDs and counts only, no content).

### `POST /projects/{project_id}/resources`
Adds a resource to a project via YouTube URL, website URL, or file upload (PDF/video).
- **JSON Body:** `{"url": "https://youtu.be/...", "type": "youtube"}` or `{"url": "https://...", "type": "web"}`
- **Multipart Form:** `file=@lecture.pdf`
- **Response:** `201 Created` with resource details, layer statuses (`metadata_status`, `text_status`, `index_status`, `visual_status`), and current stage.
- Deduplicates automatically against existing `ContentAsset` by canonical video ID or SHA-256 hash. Reusing an asset across projects incurs zero duplicate disk usage and zero duplicate processing.

### `GET /resources/{resource_id}`
Retrieves resource status and current background pipeline stage.
- **Response:** `200 OK` with layer statuses and stage name.

### `POST /resources/{resource_id}/retry`
Resets failed pipeline states and re-queues processing jobs.
- **Response:** `200 OK` with `{"message": "...", "resource_id": "..."}`.

### `DELETE /resources/{resource_id}`
Deletes a resource reference from a project and purges the shared asset if unreferenced.
- **Response:** `200 OK` with deletion receipt.

### `GET /resources/{resource_id}/progress`
Server-Sent Events (SSE) stream delivering real-time progress events until the resource reaches `ready` or `failed`.
- **Media Type:** `text/event-stream`

### `POST /maintenance/sweep`
Executes the orphan sweeper to inspect or remove unreferenced files and orphaned chunks.
- **Query Params:** `dry_run=true|false`, `grace_period_seconds=60.0`
- **Response:** `200 OK` with detected/removed counts.

### `POST /projects/{project_id}/search`
Project-scoped semantic vector search across indexed chunks of resources belonging strictly to the project.
- **Body:** `{"query": "backpropagation loss gradients", "top_k": 5, "resource_ids": null, "min_score": 0.0}`
- **Response:** `200 OK`
```json
{
  "project_id": "b3d6deb5-c43b-40a5-bbd0-dd75d9d5ab88",
  "query": "backpropagation loss gradients",
  "results_count": 2,
  "chunks": [
    {
      "chunk_id": "...",
      "asset_id": "...",
      "resource_id": "...",
      "resource_title": "Lecture Slides",
      "modality": "text",
      "content": "...",
      "metadata_json": { "page_number": 12 },
      "citation_label": "[p.12]",
      "score": 0.8842
    }
  ]
}
```

### `POST /projects/{project_id}/chats`
Creates a new grounded chat conversation within a project.
- **Body:** `{"title": "Exam Prep Q&A"}`
- **Response:** `201 Created` with chat record.

### `GET /projects/{project_id}/chats`
Lists all chat conversations for a project ordered by last update.
- **Response:** `200 OK` `[{ id, project_id, title, created_at, updated_at, message_count }]`

### `GET /chats/{chat_id}`
Retrieves a chat conversation with its full message history and verified source citations.
- **Response:** `200 OK` with messages and citations array.

### `DELETE /chats/{chat_id}`
Deletes a chat conversation and cascades deletion to messages, citations, and associated web search runs.
- **Response:** `204 No Content`.

### `POST /chats/{chat_id}/messages`
Sends a message to the assistant, executes grounded retrieval, and generates a cited answer.
- **Body:**
  - `content`: question text
  - `mode`: `"sources_only"` (default), `"sources_and_web"`, or `"web_only"`
  - `resource_ids`: optional list of resource UUIDs to restrict retrieval
  - `stream`: boolean (default `false`). When `true`, returns a Server-Sent Events stream (`text/event-stream`).
- **Response:** `200 OK` with `MessageResponse` and verified citations (`[p.12]`, `[▶️ 04:15]`, `[Web: title]`).

### `POST /projects/{project_id}/notes`
Creates a new note associated with a project and optional resource.
- **Body:** `{"title": "Backprop Notes", "content": "Details...", "resource_id": null}`
- **Response:** `201 Created`.

### `GET /projects/{project_id}/notes`
Lists all notes for a project.
- **Response:** `200 OK` `[{ id, title, content, highlights, created_at, updated_at }]`.

### `POST /resources/{resource_id}/highlights`
Creates a highlighted snippet anchored to a page or timestamp in a resource.
- **Body:** `{"text": "Key quote", "anchor_data": {"page": 3}}`
- **Response:** `201 Created`.

### `POST /projects/{project_id}/quizzes/generate`
Generates a multiple-choice quiz grounded in project resources with JSON schema validation.
- **Body:** `{"title": "Module Quiz", "num_questions": 5, "topic": "Optimization"}`
- **Response:** `201 Created` with quiz ID and questions array.

### `POST /quizzes/{quiz_id}/attempts`
Submits student answers, scores the quiz, saves attempt history, and updates topic mastery statistics.
- **Body:** `{"selected_answers": {"q1": 0, "q2": 3}}`
- **Response:** `200 OK` with score, percentage, and explanation details per question.

### `POST /projects/{project_id}/flashcards/generate`
Generates front/back concept flashcards grounded in project resources and schedules them for spaced repetition.
- **Body:** `{"num_cards": 5, "topic": "Formulas"}`
- **Response:** `201 Created` with flashcards array.

### `GET /projects/{project_id}/flashcards/due`
Retrieves all flashcards due for spaced repetition review today based on SM-2 scheduling.
- **Response:** `200 OK` with flashcard list.

### `POST /flashcards/{flashcard_id}/review`
Submits an SM-2 recall rating (0 to 5) for a flashcard, recalculating interval, repetitions, and ease factor.
- **Body:** `{"quality": 4}`
- **Response:** `200 OK` with next due date and interval.

### `POST /projects/{project_id}/artifacts/generate`
Generates executive summaries, study guides, or cheat sheets saved as project artifacts.
- **Body:** `{"kind": "summary", "topic": "Course Overview"}`
- **Response:** `201 Created` with artifact content.

