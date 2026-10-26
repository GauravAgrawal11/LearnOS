from typing import Literal

from pydantic import BaseModel


class DatabaseHealth(BaseModel):
    connected: bool
    latency_ms: float
    pgvector_installed: bool
    pgvector_version: str | None = None
    error: str | None = None


class SystemConfigHealth(BaseModel):
    app_env: str
    gpu_vram_gb: int
    embedding_model: str
    embedding_dimension: int
    llm_provider: str
    llm_model: str
    web_search_enabled: bool


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded", "unhealthy"]
    version: str
    timestamp: str
    database: DatabaseHealth
    config: SystemConfigHealth


class ComponentHealth(BaseModel):
    status: Literal["ok", "degraded", "unhealthy"]
    latency_ms: float
    details: dict[str, str | int | float | bool | None] | None = None
    error: str | None = None


class DeepHealthResponse(BaseModel):
    status: Literal["ok", "degraded", "unhealthy"]
    version: str
    timestamp: str
    database: ComponentHealth
    embedding_model: ComponentHealth
    vector_store: ComponentHealth
