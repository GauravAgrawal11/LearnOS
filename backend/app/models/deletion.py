import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.types import json_type


class PendingFileDeletion(Base):
    """
    Tracks local files under data/ whose filesystem deletion failed post-commit.
    Retried by deletion engine and orphan sweeper. Never leave silent leftovers.
    """
    __tablename__ = "pending_file_deletions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False, unique=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)


class DeletionReceipt(Base):
    """
    Audit receipt for deletions: stores ONLY IDs and counts (rows deleted, files deleted, bytes freed).
    NEVER stores deleted content.
    """
    __tablename__ = "deletion_receipts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)  # project | resource | full_wipe
    entity_id: Mapped[str] = mapped_column(String(255), nullable=False)
    counts: Mapped[dict[str, Any]] = mapped_column(json_type(), nullable=False)  # e.g. {"resources": 2, "chats": 3, "files_deleted": 5}
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)
