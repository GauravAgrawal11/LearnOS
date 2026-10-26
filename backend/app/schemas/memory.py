import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class MemoryCreate(BaseModel):
    fact: str = Field(..., min_length=2, max_length=5000, description="Durable user fact to remember")
    project_id: uuid.UUID | None = Field(None, description="Optional project scope (null = global memory)")
    source_query: str | None = Field(None, description="Prompt or query that generated this memory")


class MemoryUpdate(BaseModel):
    fact: str | None = Field(None, min_length=2, max_length=5000)


class MemoryResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID | None = None
    fact: str
    source_query: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
