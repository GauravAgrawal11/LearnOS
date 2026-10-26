# LearnOS Hardening & Security Audit (Module 10)

This document details the hardening controls, operational limits, log privacy, and dependency audit applied to LearnOS.

---

## 1. Hardening & Operational Controls

### A. Strict Localhost Binding
- **Host Binding:** Strictly bound to `127.0.0.1` (never `0.0.0.0`). Prevents LAN exposure on public Wi-Fi or shared networks.
- **CORS:** Restricted to `http://localhost:3000` via FastAPI CORS middleware.

### B. Timeouts
All external model and HTTP invocations enforce strict timeouts to prevent process hangs and GPU lockups:
- `LLM_TIMEOUT_SECONDS`: 60.0s (Ollama text & stream generation)
- `EMBEDDING_TIMEOUT_SECONDS`: 30.0s (embedding model calls)
- `WHISPER_TIMEOUT_SECONDS`: 300.0s (speech-to-text audio transcribing)
- `HTTP_CLIENT_TIMEOUT_SECONDS`: 15.0s (web scraping and search queries)

### C. Rate Limits & VRAM Protection
- **Model Call Rate Limiter:** `SlidingWindowRateLimiter` enforces a maximum of 60 requests per minute per endpoint, returning HTTP 429 (`Too Many Requests`) with a dynamic `Retry-After` header.
- **GPU_VRAM_GB Sequential Pipeline Execution:** Heavy models (Whisper audio transcription, Vision VLM, and Ollama text generation) are invoked sequentially rather than simultaneously, releasing memory between pipeline stages to guarantee stability on 4–6 GB GPUs.

### D. Upload Quotas
- **Per-file Upload Quota:** `MAX_UPLOAD_SIZE_BYTES = 104,857,600` (100 MB). Evaluated before and during stream intake. Files exceeding this raise HTTP 413 (`Payload Too Large`).
- **Project Storage Quota:** `MAX_PROJECT_STORAGE_BYTES = 2,147,483,648` (2 GB per project).
- **Video Frame Capping:** `MAX_VIDEO_FRAMES = 50` keyframes extracted per video to avoid disk bloating and excessive OCR latency.

### E. SSRF (Server-Side Request Forgery) Defense
- All web resource URLs undergo strict DNS resolution verification across every redirect hop.
- All IPv4 loopback (`127.0.0.0/8`), private RFC1918 (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local (`169.254.0.0/16`), multicast (`224.0.0.0/4`), and AWS/GCP cloud metadata IP (`169.254.169.254`) requests are rejected with HTTP 400.

### F. Structured Logging & Sensitive Data Masking
- All log messages pass through `mask_sensitive_data()`, automatically masking patterns matching `api_key`, `authorization`, `password`, `bearer`, `secret`, and `token`.
- Error handlers avoid returning raw SQL exceptions or stack traces in API response payloads.

---

## 2. Dependency Audit

| Package | Version | Purpose | Security Review |
| :--- | :--- | :--- | :--- |
| `fastapi` | `>=0.115.0` | API routing & request handling | Fully async, high throughput |
| `uvicorn` | `>=0.32.0` | ASGI web server | Bound to loopback interface |
| `sqlalchemy` | `>=2.0.36` | Database ORM & PostgreSQL queries | Parameterized queries prevent SQL injection |
| `psycopg` | `>=3.2.0` | Modern PostgreSQL async driver | Safe binary encoding |
| `pgvector` | `>=0.3.6` | Vector cosine distance operator (`<=>`) | In-database SIMD acceleration |
| `pydantic` | `>=2.9.0` | Strict data validation & schema contracts | Input sanitization |
| `httpx` | `>=0.27.0` | HTTP client with strict timeout control | Validates redirect chains |
| `beautifulsoup4` | `>=4.12.0` | Web page content extraction | HTML parsing with script/style stripping |
| `pypdf` | `>=5.1.0` | PDF text and bounding box extraction | Isolated local parsing |
| `pillow` | `>=10.0.0` | Image processing & keyframe manipulation | Safe image handling |
| `opencv-python-headless` | `>=4.8.0` | Frame differencing & Canny edge detection | Headless build, no GUI dependencies |
| `openpyxl` | `>=3.1.0` | Excel spreadsheet parsing | Safe cell extraction |
| `faster-whisper` | `>=1.0.0` | Fast local speech transcription | Local CTranslate2 engine |
