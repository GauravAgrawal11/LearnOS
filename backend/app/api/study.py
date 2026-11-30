import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.study import (
    ArtifactGenerateRequest,
    ArtifactResponse,
    FlashcardCreate,
    FlashcardGenerateRequest,
    FlashcardResponse,
    FlashcardReviewSubmit,
    HighlightCreate,
    HighlightResponse,
    NoteCreate,
    NoteGenerateRequest,
    NoteResponse,
    NoteUpdate,
    QuizAttemptResponse,
    QuizAttemptSubmit,
    QuizGenerateRequest,
    QuizResponse,
)
from app.services.study import study_service

router = APIRouter(tags=["Study Tools"])


# --- Notes Endpoints ---
@router.post(
    "/projects/{project_id}/notes",
    response_model=NoteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new note in a project",
)
def create_note(
    project_id: uuid.UUID,
    payload: NoteCreate,
    db: Session = Depends(get_db),
) -> NoteResponse:
    note = study_service.create_note(
        project_id=project_id,
        title=payload.title,
        content=payload.content,
        resource_id=payload.resource_id,
        db=db,
    )
    return NoteResponse(
        id=note.id,
        project_id=note.project_id,
        resource_id=note.resource_id,
        title=note.title,
        content=note.content,
        highlights=[],
        created_at=note.created_at,
        updated_at=note.updated_at,
    )


@router.post(
    "/projects/{project_id}/notes/generate",
    response_model=NoteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a comprehensive study note from context or sources",
)
def generate_note(
    project_id: uuid.UUID,
    payload: NoteGenerateRequest,
    db: Session = Depends(get_db),
) -> NoteResponse:
    note = study_service.generate_note(
        project_id=project_id,
        title=payload.title,
        topic=payload.topic,
        context_text=payload.context_text,
        resource_ids=payload.resource_ids,
        style=payload.style,
        origin=payload.origin,
        chat_id=payload.chat_id,
        db=db,
    )
    return NoteResponse(
        id=note.id,
        project_id=note.project_id,
        resource_id=note.resource_id,
        title=note.title,
        content=note.content,
        origin=payload.origin,
        chat_id=payload.chat_id,
        highlights=[],
        created_at=note.created_at,
        updated_at=note.updated_at,
    )


@router.get(
    "/projects/{project_id}/notes",
    response_model=list[NoteResponse],
    summary="List all notes for a project",
)
def list_notes(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[NoteResponse]:
    notes = study_service.list_notes(project_id, db)
    from app.models.study import Artifact
    meta_artifacts = db.execute(
        select(Artifact).where(
            Artifact.project_id == project_id,
            Artifact.kind == "note_meta",
        )
    ).scalars().all()
    meta_map = {a.content.get("note_id"): a.content for a in meta_artifacts}

    return [
        NoteResponse(
            id=n.id,
            project_id=n.project_id,
            resource_id=n.resource_id,
            title=n.title,
            content=n.content,
            origin=meta_map.get(str(n.id), {}).get("origin"),
            chat_id=meta_map.get(str(n.id), {}).get("chat_id"),
            highlights=[
                HighlightResponse(
                    id=h.id,
                    resource_id=h.resource_id,
                    note_id=h.note_id,
                    text=h.text,
                    anchor_data=h.anchor_data,
                    created_at=h.created_at,
                )
                for h in n.highlights
            ],
            created_at=n.created_at,
            updated_at=n.updated_at,
        )
        for n in notes
    ]


@router.get(
    "/notes/{note_id}",
    response_model=NoteResponse,
    summary="Get note details by ID",
)
def get_note(
    note_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> NoteResponse:
    n = study_service.get_note(note_id, db)
    return NoteResponse(
        id=n.id,
        project_id=n.project_id,
        resource_id=n.resource_id,
        title=n.title,
        content=n.content,
        highlights=[
            HighlightResponse(
                id=h.id,
                resource_id=h.resource_id,
                note_id=h.note_id,
                text=h.text,
                anchor_data=h.anchor_data,
                created_at=h.created_at,
            )
            for h in n.highlights
        ],
        created_at=n.created_at,
        updated_at=n.updated_at,
    )


@router.patch(
    "/notes/{note_id}",
    response_model=NoteResponse,
    summary="Update a note",
)
def update_note(
    note_id: uuid.UUID,
    payload: NoteUpdate,
    db: Session = Depends(get_db),
) -> NoteResponse:
    n = study_service.update_note(note_id, payload.title, payload.content, db)
    return NoteResponse(
        id=n.id,
        project_id=n.project_id,
        resource_id=n.resource_id,
        title=n.title,
        content=n.content,
        highlights=[],
        created_at=n.created_at,
        updated_at=n.updated_at,
    )


@router.delete(
    "/notes/{note_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a note",
)
def delete_note(
    note_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> None:
    study_service.delete_note(note_id, db)


@router.post(
    "/resources/{resource_id}/highlights",
    response_model=HighlightResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save a text highlight anchored to a resource",
)
def create_highlight(
    resource_id: uuid.UUID,
    payload: HighlightCreate,
    note_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
) -> HighlightResponse:
    h = study_service.create_highlight(
        resource_id=resource_id,
        text=payload.text,
        anchor_data=payload.anchor_data,
        note_id=note_id,
        db=db,
    )
    return HighlightResponse(
        id=h.id,
        resource_id=h.resource_id,
        note_id=h.note_id,
        text=h.text,
        anchor_data=h.anchor_data,
        created_at=h.created_at,
    )


@router.get(
    "/resources/{resource_id}/highlights",
    response_model=list[HighlightResponse],
    summary="List all highlights for a resource",
)
def list_highlights(
    resource_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[HighlightResponse]:
    highlights = study_service.list_highlights(resource_id, db)
    return [
        HighlightResponse(
            id=h.id,
            resource_id=h.resource_id,
            note_id=h.note_id,
            text=h.text,
            anchor_data=h.anchor_data,
            created_at=h.created_at,
        )
        for h in highlights
    ]


# --- Quizzes Endpoints ---
@router.post(
    "/projects/{project_id}/quizzes/generate",
    response_model=QuizResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a multiple-choice quiz grounded in project resources",
)
def generate_quiz(
    project_id: uuid.UUID,
    payload: QuizGenerateRequest,
    db: Session = Depends(get_db),
) -> QuizResponse:
    quiz = study_service.generate_quiz(
        project_id=project_id,
        title=payload.title,
        num_questions=payload.num_questions,
        topic=payload.topic,
        resource_ids=payload.resource_ids,
        context_text=payload.context_text,
        origin=payload.origin,
        chat_id=payload.chat_id,
        db=db,
    )
    questions = study_service.get_quiz_questions(quiz.id, db)
    meta = study_service.get_quiz_metadata(quiz.id, db)
    return QuizResponse(
        id=quiz.id,
        project_id=quiz.project_id,
        title=quiz.title,
        questions=questions,
        origin=meta.get("origin") or payload.origin,
        chat_id=meta.get("chat_id") or payload.chat_id,
        created_at=quiz.created_at,
    )


@router.get(
    "/projects/{project_id}/quizzes",
    response_model=list[QuizResponse],
    summary="List all quizzes in a project",
)
def list_quizzes(project_id: uuid.UUID, db: Session = Depends(get_db)) -> list[QuizResponse]:
    from app.models.study import Quiz

    quizzes = (
        db.execute(
            select(Quiz).where(Quiz.project_id == project_id).order_by(Quiz.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [
        QuizResponse(
            id=q.id,
            project_id=q.project_id,
            title=q.title,
            questions=study_service.get_quiz_questions(q.id, db),
            origin=study_service.get_quiz_metadata(q.id, db).get("origin"),
            chat_id=study_service.get_quiz_metadata(q.id, db).get("chat_id"),
            created_at=q.created_at,
        )
        for q in quizzes
    ]


@router.get(
    "/quizzes/{quiz_id}",
    response_model=QuizResponse,
    summary="Get quiz questions by ID",
)
def get_quiz(
    quiz_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> QuizResponse:
    from app.models.study import Quiz
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        from app.core.errors import NotFoundError
        raise NotFoundError(f"Quiz with ID '{quiz_id}' not found")
    questions = study_service.get_quiz_questions(quiz.id, db)
    meta = study_service.get_quiz_metadata(quiz.id, db)
    return QuizResponse(
        id=quiz.id,
        project_id=quiz.project_id,
        title=quiz.title,
        questions=questions,
        origin=meta.get("origin"),
        created_at=quiz.created_at,
    )



@router.post(
    "/quizzes/{quiz_id}/attempts",
    response_model=QuizAttemptResponse,
    summary="Submit answers for a quiz attempt and calculate score",
)
def submit_quiz_attempt(
    quiz_id: uuid.UUID,
    payload: QuizAttemptSubmit,
    db: Session = Depends(get_db),
) -> QuizAttemptResponse:
    attempt = study_service.submit_quiz_attempt(quiz_id, payload.selected_answers, db)
    percentage = (attempt.score / attempt.max_score * 100.0) if attempt.max_score > 0 else 0.0
    return QuizAttemptResponse(
        id=attempt.id,
        quiz_id=attempt.quiz_id,
        score=attempt.score,
        max_score=attempt.max_score,
        percentage=round(percentage, 1),
        details=attempt.details or {},
        created_at=attempt.created_at,
    )


@router.delete(
    "/quizzes/{quiz_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a quiz",
)
def delete_quiz(
    quiz_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    from app.models.study import Quiz, Artifact
    quiz = db.get(Quiz, quiz_id)
    if quiz:
        db.delete(quiz)
        db.commit()
    return None


# --- Flashcards Endpoints ---
@router.post(
    "/projects/{project_id}/flashcards/generate",
    response_model=list[FlashcardResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Generate flashcards grounded in project resources",
)
def generate_flashcards(
    project_id: uuid.UUID,
    payload: FlashcardGenerateRequest,
    db: Session = Depends(get_db),
) -> list[FlashcardResponse]:
    cards = study_service.generate_flashcards(
        project_id=project_id,
        num_cards=payload.num_cards,
        topic=payload.topic,
        resource_ids=payload.resource_ids,
        context_text=payload.context_text,
        origin=payload.origin,
        chat_id=payload.chat_id,
        title=payload.title,
        db=db,
    )
    return [
        FlashcardResponse(
            id=c.id,
            project_id=c.project_id,
            resource_id=c.resource_id,
            front=c.front,
            back=c.back,
            created_at=c.created_at,
        )
        for c in cards
    ]


@router.post(
    "/projects/{project_id}/flashcards",
    response_model=FlashcardResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a custom flashcard manually",
)
def create_flashcard(
    project_id: uuid.UUID,
    payload: FlashcardCreate,
    db: Session = Depends(get_db),
) -> FlashcardResponse:
    from app.models.study import Flashcard, RevisionItem
    card = Flashcard(
        project_id=project_id,
        resource_id=payload.resource_id,
        front=payload.front,
        back=payload.back,
    )
    db.add(card)
    db.commit()
    db.refresh(card)

    from datetime import UTC, datetime
    rev = RevisionItem(
        project_id=project_id,
        item_type="flashcard",
        item_id=card.id,
        due_date=datetime.now(UTC),
        interval=1,
        ease_factor=2.5,
        repetitions=0,
    )
    db.add(rev)
    db.commit()

    return FlashcardResponse(
        id=card.id,
        project_id=card.project_id,
        resource_id=card.resource_id,
        front=card.front,
        back=card.back,
        created_at=card.created_at,
    )


@router.get(
    "/projects/{project_id}/flashcards",
    response_model=list[FlashcardResponse],
    summary="List all flashcards in a project",
)
def list_flashcards(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[FlashcardResponse]:
    cards = study_service.list_flashcards(project_id, db)
    return [
        FlashcardResponse(
            id=c.id,
            project_id=c.project_id,
            resource_id=c.resource_id,
            front=c.front,
            back=c.back,
            created_at=c.created_at,
        )
        for c in cards
    ]


@router.get(
    "/projects/{project_id}/flashcards/due",
    response_model=list[FlashcardResponse],
    summary="Get flashcards due for spaced repetition review today",
)
def get_due_flashcards(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[FlashcardResponse]:
    cards = study_service.get_due_flashcards(project_id, db)
    return [
        FlashcardResponse(
            id=c.id,
            project_id=c.project_id,
            resource_id=c.resource_id,
            front=c.front,
            back=c.back,
            created_at=c.created_at,
        )
        for c in cards
    ]


@router.post(
    "/flashcards/{flashcard_id}/review",
    summary="Submit SM-2 recall rating (0 to 5) for a flashcard",
)
def review_flashcard(
    flashcard_id: uuid.UUID,
    payload: FlashcardReviewSubmit,
    db: Session = Depends(get_db),
):
    rev = study_service.review_flashcard(flashcard_id, payload.quality, db)
    return {
        "flashcard_id": str(flashcard_id),
        "quality": payload.quality,
        "next_due_date": rev.due_date.isoformat(),
        "interval_days": rev.interval,
        "repetitions": rev.repetitions,
        "ease_factor": round(rev.ease_factor, 2),
    }


# --- Artifacts Endpoints ---
@router.post(
    "/projects/{project_id}/artifacts/generate",
    response_model=ArtifactResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a structured summary, study guide, or cheat sheet artifact",
)
def generate_artifact(
    project_id: uuid.UUID,
    payload: ArtifactGenerateRequest,
    db: Session = Depends(get_db),
) -> ArtifactResponse:
    art = study_service.generate_artifact_summary(
        project_id=project_id,
        kind=payload.kind,
        topic=payload.topic,
        resource_ids=payload.resource_ids,
        context_text=payload.context_text,
        origin=payload.origin,
        chat_id=payload.chat_id,
        db=db,
    )
    return ArtifactResponse(
        id=art.id,
        project_id=art.project_id,
        kind=art.kind,
        content=art.content,
        created_at=art.created_at,
    )


@router.get(
    "/projects/{project_id}/artifacts",
    response_model=list[ArtifactResponse],
    summary="List all generated artifacts for a project",
)
def list_artifacts(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[ArtifactResponse]:
    artifacts = study_service.list_artifacts(project_id, db)
    return [
        ArtifactResponse(
            id=a.id,
            project_id=a.project_id,
            kind=a.kind,
            content=a.content,
            created_at=a.created_at,
        )
        for a in artifacts
    ]
