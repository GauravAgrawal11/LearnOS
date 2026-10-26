import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.chat import Chat
    from app.models.note import Note
    from app.models.resource import Resource
    from app.models.study import Artifact, Flashcard, Quiz, RevisionItem, TopicStat


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)  # active | deleting
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships with full CASCADE deletion
    resources: Mapped[list["Resource"]] = relationship("Resource", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
    chats: Mapped[list["Chat"]] = relationship("Chat", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
    notes: Mapped[list["Note"]] = relationship("Note", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
    quizzes: Mapped[list["Quiz"]] = relationship("Quiz", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
    flashcards: Mapped[list["Flashcard"]] = relationship("Flashcard", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
    artifacts: Mapped[list["Artifact"]] = relationship("Artifact", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
    topic_stats: Mapped[list["TopicStat"]] = relationship("TopicStat", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
    revision_items: Mapped[list["RevisionItem"]] = relationship("RevisionItem", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
