import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ChatCreate(BaseModel):
    title: str = Field(default="New Chat", max_length=255)


class CitationResponse(BaseModel):
    id: uuid.UUID
    chunk_id: uuid.UUID | None = None
    label: str
    source_type: str
    page_number: int | None = None
    start_time: float | None = None
    end_time: float | None = None
    url: str | None = None

    model_config = {"from_attributes": True}


class MessageResponse(BaseModel):
    id: uuid.UUID
    chat_id: uuid.UUID
    role: str
    content: str
    interrupted: bool = False
    citations: list[CitationResponse] = Field(default_factory=list)
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0

    model_config = {"from_attributes": True}


class ChatDetailResponse(ChatResponse):
    messages: list[MessageResponse] = Field(default_factory=list)


class MessagePromptRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000, description="User question or prompt")
    mode: Literal["sources_only", "sources_and_web", "web_only"] = Field(
        default="sources_only",
        description="Search mode: sources only (default), sources + web, or web only",
    )
    resource_ids: list[uuid.UUID] | None = Field(default=None, description="Optional scope to specific resources")
    stream: bool = Field(default=False, description="Whether to stream tokens via SSE")
