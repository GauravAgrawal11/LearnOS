import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.types import VectorColumn, json_type

if TYPE_CHECKING:
    from app.models.job import Job
    from app.models.resource import Resource


class ContentAsset(Base):
    """
    Deduplicated extracted content identified uniquely by (kind, external_key).
    kind: "youtube" | "file" | "web"
    external_key: canonical video id | file sha256 | canonical url
    """
    __tablename__ = "content_assets"
    __table_args__ = (
        UniqueConstraint("kind", "external_key", name="uq_content_assets_kind_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    external_key: Mapped[str] = mapped_column(String(512), nullable=False)
    title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(json_type(), default=dict, nullable=False)
    pipeline_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # Separate status per pipeline layer (section 0.5)
    metadata_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    text_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    index_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    visual_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)

    error: Mapped[dict[str, Any] | None] = mapped_column(json_type(), nullable=True)
    file_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)

    # Relationships
    chunks: Mapped[list["AssetChunk"]] = relationship("AssetChunk", back_populates="asset", cascade="all, delete-orphan", passive_deletes=True)
    resources: Mapped[list["Resource"]] = relationship("Resource", back_populates="asset")
    jobs: Mapped[list["Job"]] = relationship("Job", back_populates="asset", cascade="all, delete-orphan", passive_deletes=True)


class AssetChunk(Base):
    """
    Modality-specific chunks belonging to an asset.
    Modality: transcript | text | ocr | visual
    """
    __tablename__ = "asset_chunks"
    __table_args__ = (
        UniqueConstraint(
            "asset_id",
            "pipeline_version",
            "modality",
            "chunk_index",
            name="uq_asset_chunks_asset_version_modality_index",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    asset_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("content_assets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    modality: Mapped[str] = mapped_column(String(32), nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    start_time: Mapped[float | None] = mapped_column(Float, nullable=True)
    end_time: Mapped[float | None] = mapped_column(Float, nullable=True)
    embedding: Mapped[Any | None] = mapped_column(VectorColumn(), nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(json_type(), nullable=True)
    pipeline_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    asset: Mapped["ContentAsset"] = relationship("ContentAsset", back_populates="chunks")
