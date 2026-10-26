import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.asset import ContentAsset
    from app.models.note import Highlight, Note
    from app.models.project import Project
    from app.models.study import Flashcard


class Resource(Base):
    """
    Usage of a shared content_asset in a specific project.
    Unique constraint (project_id, asset_id) prevents duplicate addition in same project.
    """
    __tablename__ = "resources"
    __table_args__ = (
        UniqueConstraint("project_id", "asset_id", name="uq_resources_project_asset"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    asset_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("content_assets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)

    # Relationships
    project: Mapped["Project"] = relationship("Project", back_populates="resources")
    asset: Mapped["ContentAsset"] = relationship("ContentAsset", back_populates="resources")
    notes: Mapped[list["Note"]] = relationship("Note", back_populates="resource")
    highlights: Mapped[list["Highlight"]] = relationship("Highlight", back_populates="resource", cascade="all, delete-orphan")
    flashcards: Mapped[list["Flashcard"]] = relationship("Flashcard", back_populates="resource")
