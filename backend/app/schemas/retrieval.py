import uuid
from typing import Any

from pydantic import BaseModel, Field


class RetrievalQuery(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000, description="Natural language search query")
    top_k: int = Field(default=5, ge=1, le=50, description="Maximum number of relevant chunks to retrieve")
    resource_ids: list[uuid.UUID] | None = Field(default=None, description="Optional filter to specific resource IDs")
    min_score: float = Field(default=0.0, ge=0.0, le=1.0, description="Minimum similarity threshold")
    hybrid: bool = Field(default=False, description="Enable hybrid dense + keyword search")


class RetrievedChunkResponse(BaseModel):
    chunk_id: uuid.UUID
    asset_id: uuid.UUID
    resource_id: uuid.UUID | None = None
    resource_title: str
    modality: str
    content: str
    metadata_json: dict[str, Any]
    citation_label: str
    score: float


class RetrievalResponse(BaseModel):
    project_id: uuid.UUID
    query: str
    results_count: int
    chunks: list[RetrievedChunkResponse]
