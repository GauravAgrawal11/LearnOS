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
