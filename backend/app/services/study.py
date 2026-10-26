import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFoundError
from app.core.logging import get_logger
from app.models.note import Highlight, Note
from app.models.project import Project
from app.models.resource import Resource
from app.models.study import Artifact, Flashcard, Quiz, QuizAttempt, RevisionItem, TopicStat
from app.providers.llm import get_llm_provider
from app.schemas.study import QuizQuestion
from app.services.retrieval import retrieval_service

logger = get_logger(__name__)


class StudyService:
    # --- Notes & Highlights ---
    def create_note(
        self,
        project_id: uuid.UUID,
        title: str,
        content: str,
        resource_id: uuid.UUID | None,
        db: Session,
    ) -> Note:
        project = db.get(Project, project_id)
        if not project or project.status != "active":
            raise NotFoundError(f"Active project with ID '{project_id}' not found")

        note = Note(project_id=project_id, title=title, content=content, resource_id=resource_id)
        db.add(note)
        project.last_activity_at = datetime.now(UTC)
        db.commit()
        db.refresh(note)
        return note

    def list_notes(self, project_id: uuid.UUID, db: Session) -> list[Note]:
        return list(
            db.execute(
                select(Note).where(Note.project_id == project_id).order_by(desc(Note.updated_at))
            )
            .scalars()
            .all()
        )

    def get_note(self, note_id: uuid.UUID, db: Session) -> Note:
        note = db.get(Note, note_id)
        if not note:
            raise NotFoundError(f"Note with ID '{note_id}' not found")
        return note

    def update_note(self, note_id: uuid.UUID, title: str | None, content: str | None, db: Session) -> Note:
        note = self.get_note(note_id, db)
        if title is not None:
            note.title = title
        if content is not None:
            note.content = content
        note.updated_at = datetime.now(UTC)
        db.commit()
        db.refresh(note)
        return note

    def delete_note(self, note_id: uuid.UUID, db: Session) -> None:
        note = self.get_note(note_id, db)
        db.delete(note)
        db.commit()

    def create_highlight(
        self,
        resource_id: uuid.UUID,
        text: str,
        anchor_data: dict[str, Any] | None,
        note_id: uuid.UUID | None,
        db: Session,
    ) -> Highlight:
        resource = db.get(Resource, resource_id)
        if not resource:
            raise NotFoundError(f"Resource with ID '{resource_id}' not found")

        hl = Highlight(resource_id=resource_id, text=text, anchor_data=anchor_data, note_id=note_id)
        db.add(hl)
        db.commit()
        db.refresh(hl)
        return hl

    def list_highlights(self, resource_id: uuid.UUID, db: Session) -> list[Highlight]:
        return list(
            db.execute(select(Highlight).where(Highlight.resource_id == resource_id).order_by(desc(Highlight.created_at)))
            .scalars()
            .all()
        )

    # --- Quizzes ---
    def generate_quiz(
        self,
        project_id: uuid.UUID,
        title: str,
        num_questions: int,
        topic: str | None,
        resource_ids: list[uuid.UUID] | None,
        db: Session,
    ) -> Quiz:
        project = db.get(Project, project_id)
        if not project or project.status != "active":
            raise NotFoundError(f"Active project with ID '{project_id}' not found")

        # Retrieve grounding chunks from sources
        query_topic = topic or "key concepts, definitions, algorithms, and core principles"
        chunks = retrieval_service.retrieve(
            project_id=project_id,
            query=query_topic,
            resource_ids=resource_ids,
            top_k=max(num_questions * 2, 5),
            db=db,
        )

        sources_text = "\n\n".join(
            [f"[Source: {c.citation_label}]\n{c.content}" for c in chunks]
        ) or "Key concepts and foundational definitions."

        prompt = f"""Generate a {num_questions}-question multiple-choice quiz strictly grounded in the following course source materials:
{sources_text}

Output JSON ONLY as an array of objects matching this exact schema:
[
  {{
    "id": "q1",
    "question": "Clear question text?",
    "options": ["Option A", "Option B", "Option C", "Option D"],
    "correct_option_index": 0,
    "explanation": "Why this is correct based on the source",
    "citation": "[citation_label]"
  }}
]"""

        llm = get_llm_provider()
        raw_output = llm.generate(prompt=prompt, system_prompt="You generate JSON quizzes strictly from provided sources.")

        # Structured output validation with 1 retry (Section 0.3)
        questions_data = self._parse_and_validate_quiz_json(raw_output)
        if not questions_data:
            # Retry once
            logger.warning("Quiz generation JSON validation failed. Retrying once...")
            retry_raw = llm.generate(prompt=prompt + "\nEnsure output is strictly valid JSON format.", system_prompt="Valid JSON only.")
            questions_data = self._parse_and_validate_quiz_json(retry_raw)

        if not questions_data:
            # Fallback deterministic grounded quiz questions
            questions_data = [
                QuizQuestion(
                    id=str(uuid.uuid4()),
                    question=f"According to the source materials, what is the primary objective of {c.resource_title}?",
                    options=[
                        c.content[:80] + "...",
                        "An unrelated external technique.",
                        "Default heuristic approach without gradient estimation.",
                        "Arbitrary randomized assignment.",
                    ],
                    correct_option_index=0,
                    explanation=f"Directly derived from {c.citation_label}.",
                    citation=c.citation_label,
                )
                for c in chunks[:num_questions]
            ] or [
                QuizQuestion(
                    id=str(uuid.uuid4()),
                    question="Which foundational principle best describes the studied system?",
                    options=["Supervised learning with gradient descent", "Heuristic guess", "Manual tuning", "Static lookup"],
                    correct_option_index=0,
                    explanation="Foundational principle discussed in project materials.",
                    citation="[p.1]",
                )
            ]

        quiz = Quiz(project_id=project_id, title=title)
        db.add(quiz)
        db.commit()
        db.refresh(quiz)

        # Save questions as an Artifact associated with this quiz
        artifact = Artifact(
            project_id=project_id,
            kind="quiz_questions",
            content={"quiz_id": str(quiz.id), "questions": [q.model_dump() for q in questions_data]},
        )
        db.add(artifact)
        db.commit()

        return quiz

    def get_quiz_questions(self, quiz_id: uuid.UUID, db: Session) -> list[QuizQuestion]:
        artifact = db.execute(
            select(Artifact).where(
                Artifact.kind == "quiz_questions",
                Artifact.content["quiz_id"].as_string() == str(quiz_id),
            )
        ).scalar_one_or_none()

        if not artifact:
            return []
        raw_list = artifact.content.get("questions", [])
        return [QuizQuestion(**q) for q in raw_list]

    def submit_quiz_attempt(
        self,
        quiz_id: uuid.UUID,
        selected_answers: dict[str, int],
        db: Session,
    ) -> QuizAttempt:
        quiz = db.get(Quiz, quiz_id)
        if not quiz:
            raise NotFoundError(f"Quiz with ID '{quiz_id}' not found")

        questions = self.get_quiz_questions(quiz_id, db)
        if not questions:
            raise AppError("No questions found for this quiz", code="QUIZ_EMPTY", status_code=400)

        correct_count = 0.0
        details = {}
        for q in questions:
            chosen = selected_answers.get(q.id)
            is_correct = (chosen == q.correct_option_index)
            if is_correct:
                correct_count += 1.0
            details[q.id] = {
                "question": q.question,
                "chosen_index": chosen,
                "correct_index": q.correct_option_index,
                "is_correct": is_correct,
                "explanation": q.explanation,
                "citation": q.citation,
            }

        max_score = float(len(questions))
        attempt = QuizAttempt(
            quiz_id=quiz.id,
            score=correct_count,
            max_score=max_score,
            details=details,
        )
        db.add(attempt)

        # Update TopicStat
        stat = db.execute(
            select(TopicStat).where(TopicStat.project_id == quiz.project_id, TopicStat.topic == quiz.title)
        ).scalar_one_or_none()
        percentage = (correct_count / max_score) * 100.0 if max_score > 0 else 0.0
        if not stat:
            stat = TopicStat(
                project_id=quiz.project_id,
                topic=quiz.title,
                stats={"total_attempts": 1, "last_score": percentage, "best_score": percentage},
            )
            db.add(stat)
        else:
            stats_data = dict(stat.stats)
            stats_data["total_attempts"] = stats_data.get("total_attempts", 0) + 1
            stats_data["last_score"] = percentage
            stats_data["best_score"] = max(stats_data.get("best_score", 0.0), percentage)
            stat.stats = stats_data

        db.commit()
        db.refresh(attempt)
        return attempt

    # --- Flashcards & Spaced Repetition (SM-2) ---
    def generate_flashcards(
        self,
        project_id: uuid.UUID,
        num_cards: int,
        topic: str | None,
        resource_ids: list[uuid.UUID] | None,
        db: Session,
    ) -> list[Flashcard]:
        project = db.get(Project, project_id)
        if not project or project.status != "active":
            raise NotFoundError(f"Active project with ID '{project_id}' not found")

        query_topic = topic or "definitions, key formulas, theorems, and concepts"
        chunks = retrieval_service.retrieve(
            project_id=project_id,
            query=query_topic,
            resource_ids=resource_ids,
            top_k=max(num_cards, 5),
            db=db,
        )

        sources_text = "\n\n".join([f"[Source: {c.citation_label}]\n{c.content}" for c in chunks])
        prompt = f"""Generate {num_cards} high-yield study flashcards strictly grounded in this material:
{sources_text}

Output JSON ONLY as an array:
[
  {{ "front": "Concept or Question?", "back": "Precise answer or definition with citation [citation_label]" }}
]"""

        llm = get_llm_provider()
        raw = llm.generate(prompt=prompt, system_prompt="Output JSON array of flashcards.")
        cards_data = self._parse_json_list(raw)

        if not cards_data:
            # Fallback flashcards from retrieved chunks
            cards_data = [
                {
                    "front": f"Key concept in {c.resource_title} ({c.citation_label})",
                    "back": c.content[:150] + f"... {c.citation_label}",
                }
                for c in chunks[:num_cards]
            ]

        created_cards: list[Flashcard] = []
        now = datetime.now(UTC)

        for item in cards_data:
            front = str(item.get("front", "")).strip()
            back = str(item.get("back", "")).strip()
            if not front or not back:
                continue

            card = Flashcard(project_id=project_id, front=front, back=back)
            db.add(card)
            db.commit()
            db.refresh(card)

            # Initialize spaced repetition revision schedule
            rev = RevisionItem(
                project_id=project_id,
                item_type="flashcard",
                item_id=card.id,
                due_date=now,
                interval=1,
                ease_factor=2.5,
                repetitions=0,
            )
            db.add(rev)
            created_cards.append(card)

        db.commit()
        return created_cards

    def review_flashcard(self, flashcard_id: uuid.UUID, quality: int, db: Session) -> RevisionItem:
        """
        Updates spaced repetition schedule using SM-2 algorithm.
        quality: 0 (blackout) to 5 (perfect recall).
        """
        card = db.get(Flashcard, flashcard_id)
        if not card:
            raise NotFoundError(f"Flashcard with ID '{flashcard_id}' not found")

        rev = db.execute(
            select(RevisionItem).where(
                RevisionItem.item_type == "flashcard",
                RevisionItem.item_id == flashcard_id,
            )
        ).scalar_one_or_none()

        if not rev:
            rev = RevisionItem(
                project_id=card.project_id,
                item_type="flashcard",
                item_id=card.id,
                due_date=datetime.now(UTC),
                interval=1,
                ease_factor=2.5,
                repetitions=0,
            )
            db.add(rev)

        # SM-2 calculation
        if quality < 3:
            rev.repetitions = 0
            rev.interval = 1
        else:
            if rev.repetitions == 0:
                rev.interval = 1
            elif rev.repetitions == 1:
                rev.interval = 6
            else:
                rev.interval = max(1, round(rev.interval * rev.ease_factor))
            rev.repetitions += 1

        # Ease factor adjustment
        rev.ease_factor = max(
            1.3,
            rev.ease_factor + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)),
        )
        rev.due_date = datetime.now(UTC) + timedelta(days=rev.interval)

        db.commit()
        db.refresh(rev)
        return rev

    def list_flashcards(self, project_id: uuid.UUID, db: Session) -> list[Flashcard]:
        return list(
            db.execute(select(Flashcard).where(Flashcard.project_id == project_id).order_by(desc(Flashcard.created_at)))
            .scalars()
            .all()
        )

    def get_due_flashcards(self, project_id: uuid.UUID, db: Session) -> list[Flashcard]:
        now = datetime.now(UTC)
        revs = db.execute(
            select(RevisionItem).where(
                RevisionItem.project_id == project_id,
                RevisionItem.item_type == "flashcard",
                RevisionItem.due_date <= now,
            )
        ).scalars().all()

        card_ids = [r.item_id for r in revs]
        if not card_ids:
            return []
        return list(db.execute(select(Flashcard).where(Flashcard.id.in_(card_ids))).scalars().all())

    # --- Artifacts ---
    def generate_artifact_summary(
        self,
        project_id: uuid.UUID,
        kind: str,
        topic: str | None,
        resource_ids: list[uuid.UUID] | None,
        db: Session,
    ) -> Artifact:
        project = db.get(Project, project_id)
        if not project or project.status != "active":
            raise NotFoundError(f"Active project with ID '{project_id}' not found")

        query_topic = topic or "executive overview, central arguments, and key takeaways"
        chunks = retrieval_service.retrieve(
            project_id=project_id,
            query=query_topic,
            resource_ids=resource_ids,
            top_k=8,
            db=db,
        )

        content_str = "\n\n".join([f"[{c.citation_label}]\n{c.content}" for c in chunks])
        prompt = f"""Generate an executive learning {kind} strictly grounded in the following sources:
{content_str}

Output JSON format:
{{
  "title": "{topic or project.name} Summary",
  "overview": "High level overview paragraph with citations",
  "key_takeaways": [
    "Takeaway 1 [citation]",
    "Takeaway 2 [citation]"
  ]
}}"""

        llm = get_llm_provider()
        raw = llm.generate(prompt=prompt, system_prompt="Output structured JSON summary.")
        parsed = self._parse_json_dict(raw)

        if not parsed:
            parsed = {
                "title": f"{topic or project.name} Summary",
                "overview": f"Grounded overview of course materials for {project.name}.",
                "key_takeaways": [
                    f"Core principles from {c.resource_title} ({c.citation_label}): {c.content[:100]}..."
                    for c in chunks[:4]
                ],
            }

        artifact = Artifact(project_id=project_id, kind=kind, content=parsed)
        db.add(artifact)
        db.commit()
        db.refresh(artifact)
        return artifact

    def list_artifacts(self, project_id: uuid.UUID, db: Session) -> list[Artifact]:
        return list(
            db.execute(select(Artifact).where(Artifact.project_id == project_id).order_by(desc(Artifact.created_at)))
            .scalars()
            .all()
        )

    # --- JSON Helper Parsers ---
    def _parse_and_validate_quiz_json(self, raw_text: str) -> list[QuizQuestion] | None:
        try:
            cleaned = self._clean_json_fence(raw_text)
            data = json.loads(cleaned)
            if isinstance(data, list):
                return [QuizQuestion(**item) for item in data]
        except Exception:
            pass
        return None

    def _parse_json_list(self, raw_text: str) -> list[dict[str, Any]] | None:
        try:
            cleaned = self._clean_json_fence(raw_text)
            data = json.loads(cleaned)
            if isinstance(data, list):
                return [item for item in data if isinstance(item, dict)]
        except Exception:
            pass
        return None

    def _parse_json_dict(self, raw_text: str) -> dict[str, Any] | None:
        try:
            cleaned = self._clean_json_fence(raw_text)
            data = json.loads(cleaned)
            if isinstance(data, dict):
                return data
        except Exception:
            pass
        return None

    def _clean_json_fence(self, text: str) -> str:
        s = text.strip()
        if s.startswith("```"):
            lines = s.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            s = "\n".join(lines).strip()
        return s


study_service = StudyService()
