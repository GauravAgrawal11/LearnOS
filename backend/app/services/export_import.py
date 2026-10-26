import hashlib
import io
import json
import re
import uuid
import zipfile
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFoundError
from app.core.logging import get_logger
from app.models.asset import AssetChunk, ContentAsset
from app.models.chat import Chat, Citation, Message
from app.models.memory import Memory
from app.models.note import Highlight, Note
from app.models.project import Project
from app.models.resource import Resource
from app.models.study import Artifact, Flashcard, Quiz, QuizAttempt

logger = get_logger(__name__)


def _safe_slug(text: str) -> str:
    slug = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[-\s]+", "-", slug)[:50] or "note"


class ExportImportService:
    """Service handling project ZIP export and restore/import (Module 10)."""

    def export_project_zip(self, project_id: uuid.UUID, db: Session) -> tuple[bytes, str]:
        project = db.get(Project, project_id)
        if not project or project.status != "active":
            raise NotFoundError(f"Active project with ID '{project_id}' not found")

        # 1. Gather all project data
        # Resources
        resources = db.execute(
            select(Resource).where(Resource.project_id == project_id)
        ).scalars().all()

        asset_ids = [r.asset_id for r in resources if r.asset_id]
        assets = (
            db.execute(select(ContentAsset).where(ContentAsset.id.in_(asset_ids))).scalars().all()
            if asset_ids
            else []
        )
        chunks = (
            db.execute(select(AssetChunk).where(AssetChunk.asset_id.in_(asset_ids))).scalars().all()
            if asset_ids
            else []
        )

        # Notes & Highlights
        notes = db.execute(select(Note).where(Note.project_id == project_id)).scalars().all()
        note_ids = [n.id for n in notes]
        highlights = (
            db.execute(select(Highlight).where(Highlight.note_id.in_(note_ids))).scalars().all()
            if note_ids
            else []
        )

        # Study items
        flashcards = db.execute(select(Flashcard).where(Flashcard.project_id == project_id)).scalars().all()
        quizzes = db.execute(select(Quiz).where(Quiz.project_id == project_id)).scalars().all()
        quiz_ids = [q.id for q in quizzes]
        attempts = (
            db.execute(select(QuizAttempt).where(QuizAttempt.quiz_id.in_(quiz_ids))).scalars().all()
            if quiz_ids
            else []
        )
        artifacts = db.execute(select(Artifact).where(Artifact.project_id == project_id)).scalars().all()

        # Chats & Messages
        chats = db.execute(select(Chat).where(Chat.project_id == project_id)).scalars().all()
        chat_ids = [c.id for c in chats]
        messages = (
            db.execute(select(Message).where(Message.chat_id.in_(chat_ids))).scalars().all()
            if chat_ids
            else []
        )
        msg_ids = [m.id for m in messages]
        citations = (
            db.execute(select(Citation).where(Citation.message_id.in_(msg_ids))).scalars().all()
            if msg_ids
            else []
        )

        # Memories
        memories = db.execute(select(Memory).where(Memory.project_id == project_id)).scalars().all()

        # 2. Build structured JSON bundle
        project_payload: dict[str, Any] = {
            "version": "1.0.0",
            "exported_at": datetime.now(UTC).isoformat(),
            "project": {
                "id": str(project.id),
                "name": project.name,
                "description": project.description,
                "chat_model": project.chat_model,
                "embedding_model": project.embedding_model,
                "temperature": project.temperature,
                "max_output_tokens": project.max_output_tokens,
                "chunk_size": project.chunk_size,
                "chunk_overlap": project.chunk_overlap,
                "highlight_color": project.highlight_color,
                "language": project.language,
                "created_at": project.created_at.isoformat(),
                "updated_at": project.updated_at.isoformat(),
            },
            "assets": [
                {
                    "id": str(a.id),
                    "kind": a.kind,
                    "external_key": a.external_key,
                    "title": a.title,
                    "metadata_json": a.metadata_json,
                    "file_path": a.file_path,
                }
                for a in assets
            ],
            "resources": [
                {
                    "id": str(r.id),
                    "asset_id": str(r.asset_id) if r.asset_id else None,
                    "title": r.title,
                    "status": r.status,
                    "created_at": r.created_at.isoformat(),
                }
                for r in resources
            ],
            "chunks": [
                {
                    "id": str(chk.id),
                    "asset_id": str(chk.asset_id),
                    "chunk_index": chk.chunk_index,
                    "modality": chk.modality,
                    "content": chk.content,
                    "metadata_json": chk.metadata_json,
                    "embedding": chk.embedding if isinstance(chk.embedding, list) else (list(chk.embedding) if chk.embedding is not None else None),
                }
                for chk in chunks
            ],
            "notes": [
                {
                    "id": str(n.id),
                    "title": n.title,
                    "content": n.content,
                    "created_at": n.created_at.isoformat(),
                    "updated_at": n.updated_at.isoformat(),
                }
                for n in notes
            ],
            "highlights": [
                {
                    "id": str(h.id),
                    "note_id": str(h.note_id) if h.note_id else None,
                    "resource_id": str(h.resource_id),
                    "text": h.text,
                    "anchor_data": h.anchor_data,
                }
                for h in highlights
            ],
            "flashcards": [
                {
                    "id": str(f.id),
                    "resource_id": str(f.resource_id) if f.resource_id else None,
                    "front": f.front,
                    "back": f.back,
                    "created_at": f.created_at.isoformat(),
                }
                for f in flashcards
            ],
            "quizzes": [
                {
                    "id": str(q.id),
                    "title": q.title,
                    "created_at": q.created_at.isoformat(),
                }
                for q in quizzes
            ],
            "quiz_attempts": [
                {
                    "id": str(qa.id),
                    "quiz_id": str(qa.quiz_id),
                    "score": qa.score,
                    "max_score": qa.max_score,
                    "details": qa.details,
                    "created_at": qa.created_at.isoformat(),
                }
                for qa in attempts
            ],
            "artifacts": [
                {
                    "id": str(art.id),
                    "kind": art.kind,
                    "status": art.status,
                    "batches_done": art.batches_done,
                    "batches_total": art.batches_total,
                    "error": art.error,
                    "content": art.content,
                    "created_at": art.created_at.isoformat(),
                }
                for art in artifacts
            ],
            "chats": [
                {
                    "id": str(c.id),
                    "title": c.title,
                    "created_at": c.created_at.isoformat(),
                    "updated_at": c.updated_at.isoformat(),
                }
                for c in chats
            ],
            "messages": [
                {
                    "id": str(m.id),
                    "chat_id": str(m.chat_id),
                    "role": m.role,
                    "content": m.content,
                    "created_at": m.created_at.isoformat(),
                }
                for m in messages
            ],
            "citations": [
                {
                    "id": str(cit.id),
                    "message_id": str(cit.message_id),
                    "chunk_id": str(cit.chunk_id) if cit.chunk_id else None,
                    "label": cit.label,
                    "source_type": cit.source_type,
                    "page_number": cit.page_number,
                    "start_time": cit.start_time,
                    "end_time": cit.end_time,
                    "url": cit.url,
                }
                for cit in citations
            ],
            "memories": [
                {
                    "id": str(mem.id),
                    "fact": mem.fact,
                    "source_query": mem.source_query,
                    "created_at": mem.created_at.isoformat(),
                }
                for mem in memories
            ],
        }

        # 3. Create ZIP Archive
        zip_buf = io.BytesIO()
        manifest_files = []

        with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            # Add project.json
            proj_json_bytes = json.dumps(project_payload, indent=2, ensure_ascii=False).encode("utf-8")
            zf.writestr("project.json", proj_json_bytes)
            manifest_files.append({"path": "project.json", "sha256": hashlib.sha256(proj_json_bytes).hexdigest()})

            # Add notes in Markdown format
            for n in notes:
                clean_title = _safe_slug(n.title)
                filename = f"notes/{n.id}_{clean_title}.md"
                # Markdown with YAML frontmatter
                frontmatter = (
                    f"---\n"
                    f"id: \"{n.id}\"\n"
                    f"title: \"{n.title.replace('\"', '\\\"')}\"\n"
                    f"created_at: \"{n.created_at.isoformat()}\"\n"
                    f"updated_at: \"{n.updated_at.isoformat()}\"\n"
                    f"---\n\n"
                )
                note_bytes = (frontmatter + (n.content or "")).encode("utf-8")
                zf.writestr(filename, note_bytes)
                manifest_files.append({"path": filename, "sha256": hashlib.sha256(note_bytes).hexdigest()})

            # Add manifest.json
            manifest_payload = {
                "project_name": project.name,
                "project_id": str(project.id),
                "export_date": datetime.now(UTC).isoformat(),
                "files_count": len(manifest_files) + 1,
                "files": manifest_files,
            }
            manifest_bytes = json.dumps(manifest_payload, indent=2).encode("utf-8")
            zf.writestr("manifest.json", manifest_bytes)

        zip_buf.seek(0)
        safe_proj_name = _safe_slug(project.name)
        archive_name = f"learnos_export_{safe_proj_name}_{str(project.id)[:8]}.zip"
        return zip_buf.getvalue(), archive_name

    def import_project_zip(
        self,
        zip_bytes: bytes,
        db: Session,
        target_name: str | None = None,
    ) -> dict[str, Any]:
        """
        Restores a project from a ZIP archive containing project.json and notes/*.md.
        Ensures referential integrity across assets, chunks, notes, and study tools.
        """
        try:
            zip_buf = io.BytesIO(zip_bytes)
            with zipfile.ZipFile(zip_buf, "r") as zf:
                namelist = zf.namelist()
                if "project.json" not in namelist:
                    raise AppError("Invalid backup ZIP: missing 'project.json'", code="BAD_REQUEST", status_code=400)

                raw_json = zf.read("project.json").decode("utf-8")
                data = json.loads(raw_json)

                # Extract markdown notes if present
                markdown_notes: dict[str, str] = {}
                for name in namelist:
                    if name.startswith("notes/") and name.endswith(".md"):
                        content = zf.read(name).decode("utf-8")
                        # Strip YAML frontmatter if present to get clean markdown body
                        body = re.sub(r"^---\n.*?\n---\n+", "", content, flags=re.DOTALL)
                        markdown_notes[name] = body
        except Exception as e:
            if isinstance(e, AppError):
                raise
            raise AppError(f"Corrupt or unreadable ZIP archive: {e}", code="BAD_REQUEST", status_code=400)

        p_info = data.get("project", {})
        proj_name = target_name or f"{p_info.get('name', 'Imported Project')} (Imported)"

        # 1. Create restored Project
        new_project = Project(
            name=proj_name,
            description=p_info.get("description"),
            chat_model=p_info.get("chat_model"),
            embedding_model=p_info.get("embedding_model"),
            temperature=p_info.get("temperature", 0.2),
            max_output_tokens=p_info.get("max_output_tokens", 2048),
            chunk_size=p_info.get("chunk_size", 500),
            chunk_overlap=p_info.get("chunk_overlap", 50),
            highlight_color=p_info.get("highlight_color", "#FFE066"),
            language=p_info.get("language", "en"),
            status="active",
        )
        db.add(new_project)
        db.flush()

        # ID Mapping dicts to preserve foreign keys
        old_to_new_asset: dict[str, uuid.UUID] = {}
        old_to_new_resource: dict[str, uuid.UUID] = {}
        old_to_new_chunk: dict[str, uuid.UUID] = {}
        old_to_new_note: dict[str, uuid.UUID] = {}
        old_to_new_quiz: dict[str, uuid.UUID] = {}
        old_to_new_chat: dict[str, uuid.UUID] = {}
        old_to_new_message: dict[str, uuid.UUID] = {}

        # 2. Restore ContentAssets (dedup aware)
        for a_data in data.get("assets", []):
            old_id = a_data["id"]
            existing = db.execute(
                select(ContentAsset).where(
                    ContentAsset.kind == a_data["kind"],
                    ContentAsset.external_key == a_data["external_key"],
                )
            ).scalar_one_or_none()

            if existing:
                old_to_new_asset[old_id] = existing.id
            else:
                new_asset = ContentAsset(
                    kind=a_data["kind"],
                    external_key=a_data["external_key"],
                    title=a_data.get("title", "Imported Asset"),
                    metadata_json=a_data.get("metadata_json", {}),
                    file_path=a_data.get("file_path"),
                    metadata_status="ready",
                    text_status="ready",
                    index_status="ready",
                    visual_status="ready",
                )
                db.add(new_asset)
                db.flush()
                old_to_new_asset[old_id] = new_asset.id

        # 3. Restore Resources
        for r_data in data.get("resources", []):
            old_r_id = r_data["id"]
            old_a_id = r_data.get("asset_id")
            new_a_id = old_to_new_asset.get(old_a_id) if old_a_id else None

            new_res = Resource(
                project_id=new_project.id,
                asset_id=new_a_id,
                title=r_data.get("title", "Resource"),
                status=r_data.get("status", "ready"),
            )
            db.add(new_res)
            db.flush()
            old_to_new_resource[old_r_id] = new_res.id

        # 4. Restore Chunks (if new asset or missing)
        restored_chunks = 0
        for c_data in data.get("chunks", []):
            old_c_id = c_data["id"]
            new_a_id = old_to_new_asset.get(c_data["asset_id"])
            if not new_a_id:
                continue

            # Check if chunk index exists for asset
            exists = db.execute(
                select(AssetChunk).where(
                    AssetChunk.asset_id == new_a_id,
                    AssetChunk.chunk_index == c_data["chunk_index"],
                )
            ).scalar_one_or_none()

            if exists:
                old_to_new_chunk[old_c_id] = exists.id
            else:
                new_chk = AssetChunk(
                    asset_id=new_a_id,
                    chunk_index=c_data["chunk_index"],
                    modality=c_data.get("modality", "text"),
                    content=c_data["content"],
                    metadata_json=c_data.get("metadata_json", {}),
                    embedding=c_data.get("embedding"),
                )
                db.add(new_chk)
                db.flush()
                old_to_new_chunk[old_c_id] = new_chk.id
                restored_chunks += 1

        # 5. Restore Notes
        for n_data in data.get("notes", []):
            old_n_id = n_data["id"]
            # Look up markdown body from zip if exported, else fallback to JSON content
            note_content = n_data.get("content", "")
            for path, body in markdown_notes.items():
                if old_n_id in path:
                    note_content = body
                    break

            new_note = Note(
                project_id=new_project.id,
                title=n_data.get("title", "Note"),
                content=note_content,
            )
            db.add(new_note)
            db.flush()
            old_to_new_note[old_n_id] = new_note.id

        # Restore Highlights
        for h_data in data.get("highlights", []):
            new_res_id = old_to_new_resource.get(h_data.get("resource_id"))
            if not new_res_id:
                continue
            new_hl = Highlight(
                note_id=old_to_new_note.get(h_data.get("note_id")),
                resource_id=new_res_id,
                text=h_data["text"],
                anchor_data=h_data.get("anchor_data"),
            )
            db.add(new_hl)

        # 6. Restore Flashcards
        for f_data in data.get("flashcards", []):
            new_fc = Flashcard(
                project_id=new_project.id,
                resource_id=old_to_new_resource.get(f_data.get("resource_id")),
                front=f_data["front"],
                back=f_data["back"],
            )
            db.add(new_fc)

        # 7. Restore Quizzes & Attempts
        for q_data in data.get("quizzes", []):
            old_q_id = q_data["id"]
            new_q = Quiz(
                project_id=new_project.id,
                title=q_data["title"],
            )
            db.add(new_q)
            db.flush()
            old_to_new_quiz[old_q_id] = new_q.id

        for qa_data in data.get("quiz_attempts", []):
            new_q_id = old_to_new_quiz.get(qa_data["quiz_id"])
            if not new_q_id:
                continue
            new_qa = QuizAttempt(
                quiz_id=new_q_id,
                score=qa_data.get("score", 0.0),
                max_score=qa_data.get("max_score", 0.0),
                details=qa_data.get("details"),
            )
            db.add(new_qa)

        # 8. Restore Artifacts
        for art_data in data.get("artifacts", []):
            new_art = Artifact(
                project_id=new_project.id,
                kind=art_data["kind"],
                status=art_data.get("status", "succeeded"),
                batches_done=art_data.get("batches_done", 1),
                batches_total=art_data.get("batches_total", 1),
                error=art_data.get("error"),
                content=art_data.get("content", {}),
            )
            db.add(new_art)

        # 9. Restore Chats, Messages & Citations
        for c_data in data.get("chats", []):
            old_c_id = c_data["id"]
            new_c = Chat(
                project_id=new_project.id,
                title=c_data.get("title", "Chat"),
            )
            db.add(new_c)
            db.flush()
            old_to_new_chat[old_c_id] = new_c.id

        for m_data in data.get("messages", []):
            old_m_id = m_data["id"]
            new_c_id = old_to_new_chat.get(m_data["chat_id"])
            if not new_c_id:
                continue
            new_m = Message(
                chat_id=new_c_id,
                role=m_data["role"],
                content=m_data["content"],
            )
            db.add(new_m)
            db.flush()
            old_to_new_message[old_m_id] = new_m.id

        for cit_data in data.get("citations", []):
            new_m_id = old_to_new_message.get(cit_data["message_id"])
            if not new_m_id:
                continue
            new_cit = Citation(
                message_id=new_m_id,
                chunk_id=old_to_new_chunk.get(cit_data.get("chunk_id")),
                label=cit_data["label"],
                source_type=cit_data.get("source_type", "unknown"),
                page_number=cit_data.get("page_number"),
                start_time=cit_data.get("start_time"),
                end_time=cit_data.get("end_time"),
                url=cit_data.get("url"),
            )
            db.add(new_cit)

        # 10. Restore Memories
        for mem_data in data.get("memories", []):
            new_mem = Memory(
                project_id=new_project.id,
                fact=mem_data.get("fact", mem_data.get("content", "")),
                source_query=mem_data.get("source_query"),
            )
            db.add(new_mem)

        db.commit()
        db.refresh(new_project)

        logger.info("Successfully imported project '%s' (ID: %s)", new_project.name, new_project.id)

        return {
            "status": "success",
            "project_id": str(new_project.id),
            "project_name": new_project.name,
            "counts": {
                "resources": len(old_to_new_resource),
                "chunks": restored_chunks,
                "notes": len(old_to_new_note),
                "flashcards": len(data.get("flashcards", [])),
                "quizzes": len(old_to_new_quiz),
                "artifacts": len(data.get("artifacts", [])),
                "chats": len(old_to_new_chat),
                "messages": len(old_to_new_message),
                "memories": len(data.get("memories", [])),
            },
            "imported_at": datetime.now(UTC).isoformat(),
        }


export_import_service = ExportImportService()
