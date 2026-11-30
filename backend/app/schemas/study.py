import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# --- Notes & Highlights ---
class HighlightCreate(BaseModel):
    text: str = Field(..., min_length=1)
    anchor_data: dict[str, Any] | None = None


class HighlightResponse(BaseModel):
    id: uuid.UUID
    resource_id: uuid.UUID
    note_id: uuid.UUID | None = None
    text: str
    anchor_data: dict[str, Any] | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class NoteCreate(BaseModel):
    title: str = Field(default="Untitled Note", max_length=255)
    content: str = Field(default="")
    resource_id: uuid.UUID | None = None


class NoteUpdate(BaseModel):
    title: str | None = None
    content: str | None = None


class NoteResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    resource_id: uuid.UUID | None = None
    title: str
    content: str
    origin: str | None = None
    chat_id: str | None = None
    highlights: list[HighlightResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# --- Quizzes ---
class NoteGenerateRequest(BaseModel):
    title: str = Field(default="Generated Study Note", max_length=255)
    topic: str | None = None
    context_text: str | None = None
    resource_ids: list[uuid.UUID] | None = None
    style: str = Field(default="comprehensive", description="comprehensive | key_points | summary")
    origin: str | None = "manual"
    chat_id: str | None = None


class QuizQuestion(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    question: str
    options: list[str] = Field(..., min_length=2, max_length=6)
    correct_option_index: int = Field(..., ge=0, le=5)
    explanation: str = Field(default="")
    citation: str = Field(default="")


class QuizGenerateRequest(BaseModel):
    title: str = Field(default="Topic Quiz")
    num_questions: int = Field(default=5, ge=1, le=20)
    topic: str | None = None
    resource_ids: list[uuid.UUID] | None = None
    context_text: str | None = None
    origin: str | None = "manual"
    chat_id: str | None = None


class QuizResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    title: str
    questions: list[QuizQuestion]
    origin: str | None = None
    chat_id: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class QuizAttemptSubmit(BaseModel):
    selected_answers: dict[str, int] = Field(..., description="Mapping question_id to chosen option index")


class QuizAttemptResponse(BaseModel):
    id: uuid.UUID
    quiz_id: uuid.UUID
    score: float
    max_score: float
    percentage: float
    details: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Flashcards ---
class FlashcardCreate(BaseModel):
    front: str = Field(..., min_length=1)
    back: str = Field(..., min_length=1)
    resource_id: uuid.UUID | None = None


class FlashcardGenerateRequest(BaseModel):
    num_cards: int = Field(default=5, ge=1, le=20)
    title: str | None = None
    topic: str | None = None
    resource_ids: list[uuid.UUID] | None = None
    context_text: str | None = None
    origin: str | None = "manual"
    chat_id: str | None = None


class FlashcardResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    resource_id: uuid.UUID | None = None
    front: str
    back: str
    due_date: datetime | None = None
    interval: int = 1
    repetitions: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


class FlashcardReviewSubmit(BaseModel):
    quality: int = Field(..., ge=0, le=5, description="SM-2 recall quality (0=blackout, 5=perfect recall)")


# --- Artifacts ---
class ArtifactGenerateRequest(BaseModel):
    kind: str = Field(default="summary", description="summary | study_guide | cheat_sheet")
    topic: str | None = None
    resource_ids: list[uuid.UUID] | None = None
    context_text: str | None = None
    origin: str | None = "manual"
    chat_id: str | None = None


class ArtifactResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    kind: str
    content: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}

