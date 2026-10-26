import time
from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Engine configuration
connect_args: dict = {"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {"connect_timeout": 3}
engine_kwargs: dict = {"pool_pre_ping": True, "connect_args": connect_args}
if "sqlite" not in settings.DATABASE_URL:
    engine_kwargs["pool_size"] = 5
    engine_kwargs["max_overflow"] = 10

engine = create_engine(
    settings.DATABASE_URL,
    **engine_kwargs,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Base declarative class for all SQLAlchemy models."""
    pass


def get_db() -> Generator[Session]:
    """Dependency that provides a database session and ensures closure."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_connectivity() -> tuple[bool, float, str | None]:
    """
    Checks database connection and measures latency.
    Returns: (is_connected, latency_ms, error_message)
    """
    start_time = time.perf_counter()
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
        return True, latency_ms, None
    except Exception as exc:
        latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
        logger.error("Database connectivity check failed: %s", str(exc))
        return False, latency_ms, str(exc)


def check_pgvector_extension() -> tuple[bool, str | None]:
    """
    Checks if pgvector extension is present in the database.
    Returns: (is_installed, version)
    """
    try:
        with engine.connect() as conn:
            result = conn.execute(
                text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            ).fetchone()
            if result:
                return True, str(result[0])
            return False, None
    except Exception as exc:
        logger.warning("Failed to check pgvector extension: %s", str(exc))
        return False, None
