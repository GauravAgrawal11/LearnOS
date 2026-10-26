import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ResourceCreateURL(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048, description="YouTube, website, or public Google Sheet URL")
    type: Literal["youtube", "web", "google_sheet"] = Field(..., description="Resource source type")


class AssetLayerStatuses(BaseModel):
    metadata_status: str
    text_status: str
    index_status: str
    visual_status: str


class ResourceResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    asset_id: uuid.UUID
    title: str
    kind: str
    status: str
    layer_statuses: AssetLayerStatuses
    current_stage: str | None = None
    batches_done: int = 0
    batches_total: int = 1
    shared_count: int = 1
    error: dict[str, Any] | None = None
    file_path: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ResourceRetryResponse(BaseModel):
    message: str
    resource_id: uuid.UUID


class ChunkBoundingBox(BaseModel):
    x0: float
    y0: float
    x1: float
    y1: float


class ChunkLocateResponse(BaseModel):
    chunk_index: int
    page: int
    boxes: list[ChunkBoundingBox] = Field(default_factory=list)
    approximate: bool = False
    citation_label: str | None = None
