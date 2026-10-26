import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, description="Name of the project")
    description: str | None = Field(None, max_length=2000, description="Optional project description")


class ProjectUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = Field(None, max_length=2000)


class ProjectResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None = None
    status: str
    resource_count: int = 0
    created_at: datetime
    updated_at: datetime
    last_activity_at: datetime

    model_config = {"from_attributes": True}


class ProjectListResponse(BaseModel):
    items: list[ProjectResponse]
    total: int


class DeleteAllRequest(BaseModel):
    confirmation: str = Field(..., description="Must be exactly 'DELETE ALL'")


class DeletionReceiptResponse(BaseModel):
    id: uuid.UUID
    entity_type: str
    entity_id: str
    counts: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class StorageUsageResponse(BaseModel):
    total_projects: int
    total_assets: int
    total_chunks: int
    total_files: int
    total_disk_bytes: int
    pending_file_deletions: int
    projects: list[dict[str, Any]]
