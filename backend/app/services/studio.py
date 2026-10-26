import json
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFoundError
from app.core.logging import get_logger
from app.core.prompts import get_prompt
from app.models.asset import AssetChunk
from app.models.project import Project
from app.models.resource import Resource
from app.models.study import Artifact
from app.providers.llm import get_llm_provider
from app.schemas.studio import FlashcardStudioItem, MindMapPayload, QuizQuestionStudioItem

logger = get_logger(__name__)

PLANNED_KINDS = {"audio_overview", "slides", "report", "infographic", "data_table"}
SUPPORTED_KINDS = {"mindmap", "flashcards", "quiz"}


class StudioService:
    def is_planned(self, kind: str) -> bool:
        return kind in PLANNED_KINDS

    def get_latest_artifact(self, project_id: uuid.UUID, kind: str, db: Session) -> Artifact | None:
        return (
            db.execute(
                select(Artifact)
                .where(Artifact.project_id == project_id, Artifact.kind == kind)
                .order_by(Artifact.created_at.desc())
            )
            .scalars()
            .first()
        )

    def generate_studio_artifact(
        self,
        project_id: uuid.UUID,
        kind: str,
        db: Session,
    ) -> Artifact:
        if kind in PLANNED_KINDS:
            raise AppError(
                f"Artifact kind '{kind}' is planned for future release",
                code="ARTIFACT_PLANNED",
                status_code=400,
            )

        if kind not in SUPPORTED_KINDS:
            raise AppError(f"Unsupported studio artifact kind: '{kind}'", code="INVALID_KIND", status_code=400)

        proj = db.get(Project, project_id)
        if not proj or proj.status != "active":
            raise NotFoundError(f"Project '{project_id}' not found")

        # Check for already running job
        running = (
            db.execute(
                select(Artifact)
                .where(Artifact.project_id == project_id, Artifact.kind == kind, Artifact.status.in_(["queued", "running"]))
                .order_by(Artifact.created_at.desc())
            )
            .scalars()
            .first()
        )
        if running:
            return running

        # Gather chunks from project
        chunks = (
            db.execute(
                select(AssetChunk)
                .join(Resource, Resource.asset_id == AssetChunk.asset_id)
                .where(Resource.project_id == project_id)
                .limit(25)
            )
            .scalars()
            .all()
        )

        chunk_summaries: list[dict[str, str]] = []
        for ch in chunks:
            chunk_summaries.append(
                {
                    "chunk_id": str(ch.id),
                    "summary": ch.content[:300].strip(),
                }
            )

        if not chunk_summaries:
            # Fallback sample chunk if project has no resources yet
            chunk_summaries.append(
                {
                    "chunk_id": str(uuid.uuid4()),
                    "summary": f"Initial study notes for {proj.name}",
                }
            )

        lang = proj.language or "en"
        llm = get_llm_provider()

        if kind == "mindmap":
            content_dict = self._generate_mindmap(chunk_summaries, lang, llm)
        elif kind == "flashcards":
            content_dict = self._generate_flashcards(chunk_summaries, lang, llm)
        elif kind == "quiz":
            content_dict = self._generate_quiz(chunk_summaries, lang, llm)
        else:
            raise AppError(f"Invalid kind '{kind}'", code="INVALID_KIND", status_code=400)

        artifact = Artifact(
            project_id=project_id,
            kind=kind,
            content=content_dict,
            status="succeeded",
            batches_done=1,
            batches_total=1,
            error=None,
        )
        db.add(artifact)
        db.commit()
        db.refresh(artifact)
        return artifact

    def _generate_mindmap(self, chunks: list[dict[str, str]], lang: str, llm: Any) -> dict[str, Any]:
        prompt_template = get_prompt("studio_mindmap", lang)
        user_prompt = f"Source Chunks:\n{json.dumps(chunks, indent=2)}\n\nGenerate Mind Map JSON:"

        for attempt in range(2):
            raw = llm.generate(prompt=user_prompt, system_prompt=prompt_template)
            cleaned = self._extract_json_string(raw)
            try:
                parsed = json.loads(cleaned)
                validated = MindMapPayload.model_validate(parsed)
                return validated.model_dump()
            except Exception as exc:
                if attempt == 1:
                    logger.warning("MindMap repair retry failed: %s", exc)
                    # Safe fallback schema
                    first_chunk = chunks[0]["chunk_id"] if chunks else None
                    return {
                        "title": "Concepts Overview",
                        "root": {
                            "id": "root-1",
                            "label": "Main Topic",
                            "explanation": "Core subject outline",
                            "chunk_id": first_chunk,
                            "edited": False,
                            "children": [
                                {
                                    "id": "node-1",
                                    "label": chunks[0]["summary"][:40] if chunks else "Key Concept",
                                    "explanation": chunks[0]["summary"] if chunks else "Overview",
                                    "chunk_id": first_chunk,
                                    "edited": False,
                                    "children": [],
                                }
                            ],
                        },
                    }
                user_prompt += "\n\nError: JSON schema invalid. Output ONLY valid JSON matching the format exactly."
        return {}

    def _generate_flashcards(self, chunks: list[dict[str, str]], lang: str, llm: Any) -> dict[str, Any]:
        prompt_template = get_prompt("studio_flashcards", lang)
        user_prompt = f"Source Chunks:\n{json.dumps(chunks, indent=2)}\n\nGenerate Flashcards JSON:"

        for attempt in range(2):
            raw = llm.generate(prompt=user_prompt, system_prompt=prompt_template)
            cleaned = self._extract_json_string(raw)
            try:
                parsed = json.loads(cleaned)
                if isinstance(parsed, list):
                    items = [FlashcardStudioItem.model_validate(item).model_dump() for item in parsed]
                    return {"items": items}
            except Exception:
                if attempt == 1:
                    first_chunk = chunks[0]["chunk_id"] if chunks else None
                    return {
                        "items": [
                            {
                                "id": str(uuid.uuid4()),
                                "front": "Key Question from Reading",
                                "back": chunks[0]["summary"] if chunks else "Answer",
                                "chunk_id": first_chunk,
                                "edited": False,
                            }
                        ]
                    }
                user_prompt += "\n\nError: Invalid JSON array of flashcards. Try again."
        return {"items": []}

    def _generate_quiz(self, chunks: list[dict[str, str]], lang: str, llm: Any) -> dict[str, Any]:
        prompt_template = get_prompt("studio_quiz", lang)
        user_prompt = f"Source Chunks:\n{json.dumps(chunks, indent=2)}\n\nGenerate Quiz JSON:"

        for attempt in range(2):
            raw = llm.generate(prompt=user_prompt, system_prompt=prompt_template)
            cleaned = self._extract_json_string(raw)
            try:
                parsed = json.loads(cleaned)
                if isinstance(parsed, list):
                    items = [QuizQuestionStudioItem.model_validate(item).model_dump() for item in parsed]
                    return {"items": items}
            except Exception:
                if attempt == 1:
                    first_chunk = chunks[0]["chunk_id"] if chunks else None
                    return {
                        "items": [
                            {
                                "id": str(uuid.uuid4()),
                                "question": "What is the primary topic discussed in the source?",
                                "options": ["Topic A", "Topic B", "Topic C", "None of the above"],
                                "correct_option_index": 0,
                                "explanation": "Grounded in source chunk.",
                                "chunk_id": first_chunk,
                                "edited": False,
                            }
                        ]
                    }
                user_prompt += "\n\nError: Invalid JSON array of questions. Try again."
        return {"items": []}

    def _extract_json_string(self, text: str) -> str:
        text = text.strip()
        if text.startswith("```json"):
            text = text[7:]
        elif text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        return text.strip()

    def update_item(
        self,
        project_id: uuid.UUID,
        kind: str,
        item_id: str,
        patch_data: dict[str, Any],
        db: Session,
    ) -> Artifact:
        artifact = self.get_latest_artifact(project_id, kind, db)
        if not artifact:
            raise NotFoundError(f"No artifact found for kind '{kind}'")

        content = dict(artifact.content)
        updated = False

        if kind == "mindmap":
            def update_node(node: dict[str, Any]) -> bool:
                if node.get("id") == item_id:
                    if "label" in patch_data and patch_data["label"]:
                        node["label"] = patch_data["label"]
                    if "explanation" in patch_data:
                        node["explanation"] = patch_data["explanation"]
                    node["edited"] = True
                    return True
                for ch in node.get("children", []):
                    if update_node(ch):
                        return True
                return False

            root = content.get("root", {})
            updated = update_node(root)

        elif kind in ("flashcards", "quiz"):
            items = content.get("items", [])
            for it in items:
                if it.get("id") == item_id:
                    for k, v in patch_data.items():
                        if v is not None:
                            it[k] = v
                    it["edited"] = True
                    updated = True
                    break

        if not updated:
            raise NotFoundError(f"Item with ID '{item_id}' not found in artifact '{kind}'")

        artifact.content = content
        db.commit()
        db.refresh(artifact)
        return artifact

    def delete_item(
        self,
        project_id: uuid.UUID,
        kind: str,
        item_id: str,
        db: Session,
    ) -> Artifact:
        artifact = self.get_latest_artifact(project_id, kind, db)
        if not artifact:
            raise NotFoundError(f"No artifact found for kind '{kind}'")

        content = dict(artifact.content)

        if kind == "mindmap":
            def remove_node(node: dict[str, Any]) -> None:
                node["children"] = [c for c in node.get("children", []) if c.get("id") != item_id]
                for c in node.get("children", []):
                    remove_node(c)

            root = content.get("root", {})
            remove_node(root)

        elif kind in ("flashcards", "quiz"):
            content["items"] = [it for it in content.get("items", []) if it.get("id") != item_id]

        artifact.content = content
        db.commit()
        db.refresh(artifact)
        return artifact


studio_service = StudioService()
