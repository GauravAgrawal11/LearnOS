import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class MindMapNode(BaseModel):
    id: str
    label: str
    explanation: str | None = None
    chunk_id: str | None = None
    edited: bool = False
    children: list["MindMapNode"] = []


class MindMapPayload(BaseModel):
    title: str
    root: MindMapNode


class FlashcardStudioItem(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    front: str
    back: str
    chunk_id: str | None = None
    edited: bool = False


class QuizQuestionStudioItem(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    question: str
    options: list[str]
    correct_option_index: int
    explanation: str
    chunk_id: str | None = None
    edited: bool = False


class StudioJobResponse(BaseModel):
    id: str
    project_id: uuid.UUID
    kind: str
    status: Literal["queued", "running", "succeeded", "failed", "planned"]
    batches_done: int = 0
    batches_total: int = 1
    error: str | None = None
    data: Any | None = None
    created_at: datetime


class StudioPlannedResponse(BaseModel):
    kind: str
    status: Literal["planned"] = "planned"
    message: str = "This studio artifact is planned and not yet available"


class StudioItemUpdate(BaseModel):
    label: str | None = None
    front: str | None = None
    back: str | None = None
    question: str | None = None
    options: list[str] | None = None
    correct_option_index: int | None = None
    explanation: str | None = None
