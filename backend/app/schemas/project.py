import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, description="Name of the project")
    description: str | None = Field(None, max_length=2000, description="Optional project description")
    chat_model: str | None = Field(None, description="Preferred chat LLM")
    embedding_model: str | None = Field(None, description="Preferred embedding model")
    temperature: float = Field(0.2, ge=0.0, le=1.0)
    max_output_tokens: int = Field(2048, ge=256, le=8192)
    chunk_size: int = Field(500, ge=100, le=2000)
    chunk_overlap: int = Field(50, ge=0, le=500)
    highlight_color: str = Field("#FFE066", description="Highlighter hex color")
    language: str = Field("en", description="Project language code ('en', 'hi', 'ar')")


class ProjectUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = Field(None, max_length=2000)
    chat_model: str | None = None
    embedding_model: str | None = None
    temperature: float | None = Field(None, ge=0.0, le=1.0)
    max_output_tokens: int | None = Field(None, ge=256, le=8192)
    chunk_size: int | None = Field(None, ge=100, le=2000)
    chunk_overlap: int | None = Field(None, ge=0, le=500)
    highlight_color: str | None = None
    language: str | None = None


class ProjectResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None = None
    status: str
    resource_count: int = 0
    chat_model: str | None = None
    embedding_model: str | None = None
    temperature: float = 0.2
    max_output_tokens: int = 2048
    chunk_size: int = 500
    chunk_overlap: int = 50
    highlight_color: str = "#FFE066"
    language: str = "en"
    created_at: datetime
    updated_at: datetime
    last_activity_at: datetime

    model_config = {"from_attributes": True}


class ReindexPreviewResponse(BaseModel):
    project_id: uuid.UUID
    chunks_count: int
    current_embedding_model: str
    target_embedding_model: str
    current_chunk_size: int
    target_chunk_size: int
    will_rechunk: bool
    will_reembed: bool
    notice: str


class ReindexExecuteRequest(BaseModel):
    target_embedding_model: str | None = None
    target_chunk_size: int | None = None
    target_chunk_overlap: int | None = None
    confirmed: bool = Field(..., description="Confirmation flag required to run reindexing")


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


class ProjectImportReceiptResponse(BaseModel):
    status: str
    project_id: uuid.UUID
    project_name: str
    counts: dict[str, int]
    imported_at: datetime
