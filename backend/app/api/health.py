from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Response, status

from app.core.config import settings
from app.core.database import check_db_connectivity, check_pgvector_extension
from app.schemas.health import DatabaseHealth, HealthResponse, SystemConfigHealth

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
