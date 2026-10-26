from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Response, status

from app.core.config import settings
from app.core.database import check_db_connectivity, check_pgvector_extension
from app.schemas.health import (
    ComponentHealth,
    DatabaseHealth,
    DeepHealthResponse,
    HealthResponse,
    SystemConfigHealth,
)

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="System Health & pgvector Status")
def get_health(response: Response) -> HealthResponse:
    db_connected, latency_ms, db_error = check_db_connectivity()
    pgvector_installed = False
    pgvector_version = None

    if db_connected:
        pgvector_installed, pgvector_version = check_pgvector_extension()

    overall_status: Literal["ok", "degraded", "unhealthy"]
    if not db_connected:
        overall_status = "unhealthy"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    elif not pgvector_installed:
        overall_status = "degraded"
        response.status_code = status.HTTP_200_OK
    else:
        overall_status = "ok"
        response.status_code = status.HTTP_200_OK

    return HealthResponse(
        status=overall_status,
        version=settings.VERSION,
        timestamp=datetime.now(UTC).isoformat(),
        database=DatabaseHealth(
            connected=db_connected,
            latency_ms=latency_ms,
            pgvector_installed=pgvector_installed,
            pgvector_version=pgvector_version,
            error=db_error,
        ),
        config=SystemConfigHealth(
            app_env=settings.APP_ENV,
            gpu_vram_gb=settings.GPU_VRAM_GB,
            embedding_model=settings.EMBEDDING_MODEL,
            embedding_dimension=settings.EMBEDDING_DIMENSION,
            llm_provider=settings.LLM_PROVIDER,
            llm_model=settings.LLM_MODEL,
            web_search_enabled=settings.WEB_SEARCH_ENABLED,
        ),
    )


@router.get("/health/deep", response_model=DeepHealthResponse, summary="Deep Health Probe testing DB, Embeddings & Vectors")
def get_deep_health(response: Response) -> DeepHealthResponse:
    import time

    from app.providers.embedding import get_embedding_provider

    # 1. Database check
    db_connected, db_latency, db_err = check_db_connectivity()
    db_health = ComponentHealth(
        status="ok" if db_connected else "unhealthy",
        latency_ms=round(db_latency, 2),
        details={"connected": db_connected},
        error=db_err,
    )

    # 2. Embedding model check
    t1 = time.perf_counter()
    embed_health: ComponentHealth
    try:
        provider = get_embedding_provider()
        vec = provider.embed_text("learnos health probe")
        embed_latency = (time.perf_counter() - t1) * 1000.0
        if len(vec) == settings.EMBEDDING_DIMENSION:
            embed_health = ComponentHealth(
                status="ok",
                latency_ms=round(embed_latency, 2),
                details={"dimension": len(vec), "model": settings.EMBEDDING_MODEL},
            )
        else:
            embed_health = ComponentHealth(
                status="degraded",
                latency_ms=round(embed_latency, 2),
                details={"dimension": len(vec), "expected": settings.EMBEDDING_DIMENSION},
                error=f"Vector dimension {len(vec)} does not match expected {settings.EMBEDDING_DIMENSION}",
            )
    except Exception as exc:
        embed_latency = (time.perf_counter() - t1) * 1000.0
        embed_health = ComponentHealth(
            status="unhealthy",
            latency_ms=round(embed_latency, 2),
            error=str(exc),
        )

    # 3. Vector store check
    t2 = time.perf_counter()
    pg_ok, pg_version = check_pgvector_extension()
    vec_latency = (time.perf_counter() - t2) * 1000.0
    vec_health = ComponentHealth(
        status="ok" if pg_ok else "degraded",
        latency_ms=round(vec_latency, 2),
        details={"pgvector_installed": pg_ok, "version": pg_version},
        error=None if pg_ok else "pgvector extension not active",
    )

    statuses = [db_health.status, embed_health.status, vec_health.status]
    if "unhealthy" in statuses:
        overall_status: Literal["ok", "degraded", "unhealthy"] = "unhealthy"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    elif "degraded" in statuses:
        overall_status = "degraded"
        response.status_code = status.HTTP_200_OK
    else:
        overall_status = "ok"
        response.status_code = status.HTTP_200_OK

    return DeepHealthResponse(
        status=overall_status,
        version=settings.VERSION,
        timestamp=datetime.now(UTC).isoformat(),
        database=db_health,
        embedding_model=embed_health,
        vector_store=vec_health,
    )
