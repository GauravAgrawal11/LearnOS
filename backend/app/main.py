import time
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.chat import router as chat_router
from app.api.health import router as health_router
from app.api.maintenance import router as maintenance_router
from app.api.memory import router as memory_router
from app.api.models import router as models_router
from app.api.projects import router as projects_router
from app.api.resources import router as resources_router
from app.api.retrieval import router as retrieval_router
from app.api.studio import router as studio_router
from app.api.study import router as study_router
from app.core.config import settings
from app.core.database import SessionLocal, check_db_connectivity
from app.core.errors import (
    AppError,
    app_error_handler,
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.logging import get_logger, setup_logging
from app.services.deletion import deletion_engine

# Configure logging at import
setup_logging(app_env=settings.APP_ENV, debug=settings.DEBUG)
logger = get_logger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    logger.info(
        "Starting %s v%s (Host: %s, Port: %d, Env: %s)",
        settings.APP_NAME,
        settings.VERSION,
        settings.HOST,
        settings.PORT,
        settings.APP_ENV,
    )
    # Ensure data directory exists
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Ensure database schema is initialized
    try:
        import app.models as _models  # noqa: F401
        from app.core.database import Base, engine

        Base.metadata.create_all(bind=engine)
    except Exception as exc:
        logger.warning("Database schema auto-creation skipped: %s", exc)

    # Startup dry-run orphan check (section 0.6.1)
    try:
        db_conn, _, _ = check_db_connectivity()
        if db_conn:
            with SessionLocal() as db:
                findings = deletion_engine.sweep_orphans(db, dry_run=True)
                logger.info(
                    "Startup orphan sweeper (dry-run): %d orphan chunks, %d orphan assets, %d orphan files, %d missing files",
                    findings["orphan_chunks"],
                    findings["orphan_assets"],
                    len(findings["orphan_files"]),
                    len(findings["missing_files"]),
                )
    except Exception as exc:
        logger.warning("Startup orphan sweeper skipped: %s", exc)

    yield
    logger.info("Stopping %s", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    debug=settings.DEBUG,
    lifespan=lifespan,
)

# CORS: Allow only configured local origin(s), e.g. http://localhost:3000
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_process_time_and_log(request: Request, call_next):
    start_time = time.perf_counter()
    response = await call_next(request)
    process_time = (time.perf_counter() - start_time) * 1000
    response.headers["X-Process-Time-Ms"] = f"{process_time:.2f}"
    logger.debug(
        "%s %s - %d (%.2fms)",
        request.method,
        request.url.path,
        response.status_code,
        process_time,
    )
    return response


# Register consistent error handlers
app.add_exception_handler(AppError, app_error_handler)  # type: ignore[arg-type]
app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore[arg-type]
app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore[arg-type]
app.add_exception_handler(Exception, unhandled_exception_handler)

# Include API Routers
app.include_router(health_router)
app.include_router(models_router)
app.include_router(memory_router)
app.include_router(projects_router)
app.include_router(resources_router)
app.include_router(retrieval_router)
app.include_router(chat_router)
app.include_router(studio_router)
app.include_router(study_router)
app.include_router(maintenance_router)
