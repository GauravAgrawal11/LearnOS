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

    def generate_note(
        self,
        project_id: uuid.UUID,
        title: str,
        topic: str | None,
        context_text: str | None,
        resource_ids: list[uuid.UUID] | None,
        style: str,
        origin: str | None,
        chat_id: str | None,
        db: Session,
    ) -> Note:
        project = db.get(Project, project_id)
        if not project or project.status != "active":
            raise NotFoundError(f"Active project with ID '{project_id}' not found")

        if context_text and context_text.strip():
            sources_text = context_text.strip()
            prompt = f"""You are an expert tutor. Generate a comprehensive, well-structured Markdown study note based directly and faithfully on the following provided content (from chat or student notes):

=== PROVIDED CONTENT ===
{sources_text}
========================

Format the note using clean GitHub-flavored Markdown:
# {title}
## Core Concepts & Key Ideas
## In-Depth Explanations & Walkthroughs
## Formulas, Code Snippets & Key Rules
## Summary & Actionable Takeaways

Capture all concepts, technical terms, code explanations, and answers from the provided content with high clarity and depth. Do not invent unrelated topics."""
        else:
            chunks = retrieval_service.retrieve(
                project_id=project_id,
                query=topic or title or "core principles, concepts, definitions, and takeaways",
                resource_ids=resource_ids,
                top_k=8,
                db=db,
            )
            sources_text = "\n\n".join([f"[{c.citation_label}]\n{c.content}" for c in chunks]) or "Overview of study concepts."
            prompt = f"""Generate a comprehensive, structured Markdown study note based on the following material:
{sources_text}

Format the note using clean Markdown:
# {title}
## Core Concepts & Key Ideas
## In-Depth Explanations
## Key Insights, Formulas or Quotes
## Summary & Actionable Takeaways
"""
        llm = get_llm_provider()
        content = llm.generate(prompt=prompt, system_prompt="You write clear, comprehensive study notes in clean GitHub-flavored Markdown.")

        note = Note(project_id=project_id, title=title, content=content)
        db.add(note)
        db.commit()
        db.refresh(note)

        # Store note metadata artifact with origin and chat_id
        meta_artifact = Artifact(
            project_id=project_id,
            kind="note_meta",
            content={
                "note_id": str(note.id),
                "origin": origin or ("Full Chat" if chat_id else "Manual"),
                "chat_id": chat_id,
            },
        )
        db.add(meta_artifact)
        db.commit()
        return note

    # --- Quizzes ---
    def generate_quiz(
        self,
        project_id: uuid.UUID,
        title: str,
        num_questions: int,
        topic: str | None,
        resource_ids: list[uuid.UUID] | None,
        db: Session,
        context_text: str | None = None,
        origin: str | None = None,
        chat_id: str | None = None,
    ) -> Quiz:
        project = db.get(Project, project_id)
        if not project or project.status != "active":
            raise NotFoundError(f"Active project with ID '{project_id}' not found")

        if context_text and context_text.strip():
            sources_text = context_text.strip()
            prompt = f"""Generate a {num_questions}-question multiple-choice quiz strictly grounded in the following study conversation/notes content:
=== PROVIDED CONTENT ===
{sources_text}
========================

Test specific concepts, terms, code principles, and ideas discussed in the provided content. Do not invent unrelated topics.

Output JSON ONLY as an array of objects matching this exact schema:
[
  {{
    "id": "q1",
    "question": "Clear question text based directly on the provided content?",
    "options": ["Option A", "Option B", "Option C", "Option D"],
    "correct_option_index": 0,
    "explanation": "Why this is correct based on the provided content",
    "citation": "From Chat / Notes"
  }}
]"""
        else:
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
                    question=f"Which core concept is central to {title}?",
                    options=[
                        sources_text[:75] + "...",
                        "An unrelated external technique.",
                        "Default heuristic approach without gradient estimation.",
                        "Arbitrary randomized assignment.",
                    ],
                    correct_option_index=0,
                    explanation="Directly derived from the provided content.",
                    citation="[Source]",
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
            content={
                "quiz_id": str(quiz.id),
                "questions": [q.model_dump() for q in questions_data],
                "origin": origin or ("Full Chat" if chat_id else "Sources"),
                "chat_id": chat_id,
            },
        )
        db.add(artifact)
        db.commit()

        return quiz

    def get_quiz_metadata(self, quiz_id: uuid.UUID, db: Session) -> dict[str, Any]:
        artifact = db.execute(
            select(Artifact).where(
                Artifact.kind == "quiz_questions",
                Artifact.content["quiz_id"].as_string() == str(quiz_id),
            )
        ).scalar_one_or_none()
        if not artifact:
            return {}
        return {
            "origin": artifact.content.get("origin"),
            "chat_id": artifact.content.get("chat_id"),
        }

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
        context_text: str | None = None,
        origin: str | None = None,
        chat_id: str | None = None,
        title: str | None = None,
    ) -> list[Flashcard]:
        project = db.get(Project, project_id)
        if not project or project.status != "active":
            raise NotFoundError(f"Active project with ID '{project_id}' not found")

        deck_title = title or (f"{topic} Deck" if topic else f"{project.name} Flashcard Deck")

        if context_text and context_text.strip():
            sources_text = context_text.strip()
            prompt = f"""Generate {num_cards} high-yield study flashcards based directly on the following study session/notes content:
=== PROVIDED CONTENT ===
{sources_text}
========================

Extract key definitions, formulas, terms, and core concepts directly from the provided content. Do not invent unrelated topics.

Output JSON ONLY as an array:
[
  {{ "front": "Concept or Question?", "back": "Precise answer or definition directly from the content" }}
]"""
        else:
            query_topic = topic or "definitions, key formulas, theorems, and concepts"
            chunks = retrieval_service.retrieve(
                project_id=project_id,
                query=query_topic,
                resource_ids=resource_ids,
                top_k=max(num_cards * 2, 6),
                db=db,
            )
            sources_text = "\n\n".join([f"[Source: {c.citation_label}]\n{c.content}" for c in chunks]) or "Key definitions and concepts."

            prompt = f"""Generate {num_cards} high-yield study flashcards strictly grounded in this material:
{sources_text}

Output JSON ONLY as an array:
[
  {{ "front": "Concept or Question?", "back": "Precise answer or definition" }}
]"""

        llm = get_llm_provider()
        raw = llm.generate(prompt=prompt, system_prompt="Output JSON array of flashcards.")
        cards_data = self._parse_json_list(raw)

        if not cards_data:
            cards_data = [
                {
                    "front": f"Key concept in {topic or project.name}",
                    "back": sources_text[:180] + "...",
                }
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

        # Store flashcard deck artifact with title, origin, and chat_id
        deck_artifact = Artifact(
            project_id=project_id,
            kind="flashcard_deck",
            content={
                "title": deck_title,
                "card_ids": [str(c.id) for c in created_cards],
                "cards": [
                    {"id": str(c.id), "front": c.front, "back": c.back}
                    for c in created_cards
                ],
                "card_count": len(created_cards),
                "origin": origin or ("From Chat" if chat_id else "Sources"),
                "chat_id": chat_id,
            },
        )
        db.add(deck_artifact)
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
        context_text: str | None = None,
        origin: str | None = None,
        chat_id: str | None = None,
    ) -> Artifact:
        project = db.get(Project, project_id)
        if not project or project.status != "active":
            raise NotFoundError(f"Active project with ID '{project_id}' not found")

        if context_text and context_text.strip():
            content_str = context_text.strip()
        else:
            query_topic = topic or "executive overview, central arguments, and key takeaways"
            chunks = retrieval_service.retrieve(
                project_id=project_id,
                query=query_topic,
                resource_ids=resource_ids,
                top_k=8,
                db=db,
            )
            content_str = "\n\n".join([f"[{c.citation_label}]\n{c.content}" for c in chunks])

        guide_title = topic or (f"{project.name} Executive Study Guide" if "guide" in kind else f"{project.name} Summary")

        if kind in ("study_guide", "guide"):
            prompt = f"""You are an expert tutor. Generate an in-depth, comprehensive Executive Study Guide based strictly and faithfully on the following study material:

=== MATERIAL ===
{content_str}
================

Format the study guide using clean, professional GitHub-flavored Markdown:
# {guide_title}

## Executive Summary & Purpose
Explain the core focus, context, and fundamental significance of these topics.

## Core Frameworks & Key Principles
Break down the primary theories, algorithms, mechanisms, or rules in clear detail with bullet lists.

## In-Depth Analysis & Comparative Breakdown
Provide thorough explanations of terms, tradeoffs, formulas or case studies mentioned in the material.

## Key Takeaways & Exam Preparation Tips
Highlight actionable study tips, memory anchors, and critical points to remember for exams and viva.
"""
            llm = get_llm_provider()
            markdown_content = llm.generate(
                prompt=prompt,
                system_prompt="You write comprehensive, deeply structured executive study guides in clean GitHub-flavored Markdown."
            )

            parsed: dict[str, Any] = {
                "title": guide_title,
                "overview": markdown_content,
                "markdown": markdown_content,
                "key_takeaways": [],
            }
        else:
            prompt = f"""Generate an executive learning {kind} strictly grounded in the following sources:
{content_str}

Output JSON format:
{{
  "title": "{guide_title}",
  "overview": "High level overview paragraph with citations",
  "key_takeaways": [
    "Takeaway 1 [citation]",
    "Takeaway 2 [citation]"
  ]
}}"""
            llm = get_llm_provider()
            raw = llm.generate(prompt=prompt, system_prompt="Output structured JSON summary.")
            parsed_json = self._parse_json_dict(raw)

            if parsed_json:
                parsed = parsed_json
            else:
                parsed = {
                    "title": guide_title,
                    "overview": f"Grounded overview of course materials for {project.name}.",
                    "key_takeaways": [
                        "Key principle: Core concepts synthesized from study session.",
                    ],
                }

        if chat_id:
            parsed["chat_id"] = chat_id
        if origin:
            parsed["origin"] = origin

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
        import re

        s = text.strip()
        # Look for code block ```json ... ``` anywhere in text
        code_block = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", s)
        if code_block:
            return code_block.group(1).strip()

        # Look for first [ or { to the last ] or }
        first_bracket = -1
        idx_bracket = s.find("[")
        idx_brace = s.find("{")
        if idx_bracket != -1 and idx_brace != -1:
            first_bracket = min(idx_bracket, idx_brace)
        elif idx_bracket != -1:
            first_bracket = idx_bracket
        elif idx_brace != -1:
            first_bracket = idx_brace

        if first_bracket != -1:
            last_bracket = max(s.rfind("]"), s.rfind("}"))
            if last_bracket > first_bracket:
                return s[first_bracket : last_bracket + 1].strip()

        if s.startswith("```"):
            lines = s.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            s = "\n".join(lines).strip()
        return s


study_service = StudyService()
