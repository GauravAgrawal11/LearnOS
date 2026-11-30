import tempfile
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401
from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.services.deletion import deletion_engine

# Use SQLite with static pool and foreign keys enabled for fast, isolated testing
TEST_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


@event.listens_for(test_engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(autouse=True)
def setup_test_db() -> Generator[None]:
    """Creates all tables before each test and drops them afterwards."""
    old_app_env = settings.APP_ENV
    settings.APP_ENV = "test"
    Base.metadata.create_all(bind=test_engine)
    try:
        yield
    finally:
        Base.metadata.drop_all(bind=test_engine)
        settings.APP_ENV = old_app_env


@pytest.fixture
def db() -> Generator[Session]:
    """Yields a database session connected to the test database."""
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def temp_data_dir() -> Generator[Path]:
    """Provides an isolated temporary data/ directory for file operations."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        old_data_dir = settings.DATA_DIR
        old_engine_data_dir = deletion_engine.data_dir
        settings.DATA_DIR = tmp_path
        deletion_engine.data_dir = tmp_path
        try:
            yield tmp_path
        finally:
            settings.DATA_DIR = old_data_dir
            deletion_engine.data_dir = old_engine_data_dir


@pytest.fixture
def client(db: Session) -> Generator[TestClient]:
    """TestClient configured with test database session override."""
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app, base_url="http://127.0.0.1:8000") as test_client:
        yield test_client
    app.dependency_overrides.clear()
