import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ResourceCreateURL(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048, description="YouTube or website URL")
    type: Literal["youtube", "web"] = Field(..., description="Resource source type")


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
    error: dict[str, Any] | None = None
    file_path: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ResourceRetryResponse(BaseModel):
    message: str
    resource_id: uuid.UUID
