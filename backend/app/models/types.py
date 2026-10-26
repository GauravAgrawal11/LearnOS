from typing import Any

from pgvector.sqlalchemy import Vector as PgVector
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import JSON, TypeDecorator

from app.core.config import settings


class VectorColumn(TypeDecorator):
    """
    SQLAlchemy TypeDecorator for vector embeddings.
    Uses pgvector's Vector(dim) on PostgreSQL, and JSON on SQLite/mock dialects.
    """
    impl = JSON
    cache_ok = True

    def __init__(self, dimension: int | None = None, *args: Any, **kwargs: Any) -> None:
        self.dimension = dimension or settings.EMBEDDING_DIMENSION
        super().__init__(*args, **kwargs)

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PgVector(self.dimension))
        return dialect.type_descriptor(JSON())


def json_type(dialect_name: str | None = None) -> Any:
    """Returns JSONB on postgresql and standard JSON on other engines."""
    return JSONB().with_variant(JSON(), "sqlite")
