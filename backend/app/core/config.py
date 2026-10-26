from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # General
    APP_ENV: Literal["development", "production", "test"] = "development"
    APP_NAME: str = "LearnOS"
    DEBUG: bool = True
    VERSION: str = "0.1.0"

    # Server (bind to 127.0.0.1 only for single-user security)
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    CORS_ORIGINS: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # Database
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "learnos"
    POSTGRES_HOST: str = "127.0.0.1"
    POSTGRES_PORT: int = 5432
    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/learnos"

    # Hardware & Model Constraints (section 0.3)
    GPU_VRAM_GB: int = Field(default=4, ge=1, le=64)

    # Embeddings (Configurable dimension; never hardcoded in multiple places)
    EMBEDDING_PROVIDER: Literal["local", "hosted"] = "local"
    EMBEDDING_MODEL: str = "BAAI/bge-m3"
    EMBEDDING_DIMENSION: int = Field(default=1024, gt=0)

    # LLM
    LLM_PROVIDER: Literal["ollama", "openai", "gemini"] = "ollama"
    LLM_MODEL: str = "llama3.2:3b"
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"

    # Speech & OCR & Vision
    WHISPER_MODEL: str = "base"
    OCR_ENGINE: str = "tesseract"
    MAX_VIDEO_FRAMES: int = Field(default=50, ge=1, le=500)
    VISION_PROVIDER: Literal["ollama", "mock", "openai"] = "ollama"
    VISION_MODEL: str = "llava:7b"
    FRAME_DIFF_THRESHOLD: float = Field(default=25.0, ge=1.0, le=100.0)
    EDGE_DENSITY_THRESHOLD: float = Field(default=0.08, ge=0.01, le=1.0)

    # Local Storage Directory
    DATA_DIR: Path = Path("data")

    # Hardening: Timeouts (seconds)
    LLM_TIMEOUT_SECONDS: float = Field(default=60.0, ge=1.0)
    EMBEDDING_TIMEOUT_SECONDS: float = Field(default=30.0, ge=1.0)
    WHISPER_TIMEOUT_SECONDS: float = Field(default=300.0, ge=1.0)
    HTTP_CLIENT_TIMEOUT_SECONDS: float = Field(default=15.0, ge=1.0)

    # Hardening: Upload & Storage Quotas
    MAX_UPLOAD_SIZE_BYTES: int = Field(default=100 * 1024 * 1024, ge=1024)  # 100 MB per file
    MAX_PROJECT_STORAGE_BYTES: int = Field(default=2 * 1024 * 1024 * 1024, ge=1024)  # 2 GB per project

    # Hardening: Rate Limits (model calls per minute)
    RATE_LIMIT_MODEL_CALLS_PER_MINUTE: int = Field(default=60, ge=1)

    # Web Search (section 0.11)
    WEB_SEARCH_ENABLED: bool = False
    WEB_SEARCH_PROVIDER: Literal["searxng", "brave", "tavily", "serper"] = "searxng"
    SEARXNG_BASE_URL: str = "http://127.0.0.1:8080"
    BRAVE_API_KEY: str | None = None
    TAVILY_API_KEY: str | None = None
    SERPER_API_KEY: str | None = None

    # Worker Settings
    WORKER_POLL_INTERVAL_SECONDS: float = Field(default=2.0, gt=0.0)
    WORKER_HEARTBEAT_INTERVAL_SECONDS: float = Field(default=10.0, gt=0.0)

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            import json
            try:
                parsed = json.loads(value)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed]
            except Exception:
                return [origin.strip() for origin in value.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(item).strip() for item in value]
        return ["http://localhost:3000"]


settings = Settings()
