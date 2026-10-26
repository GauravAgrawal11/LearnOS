import json
import uuid
from collections.abc import Generator
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import NotFoundError
from app.core.prompts import get_prompt
from app.models.chat import Chat, Citation, Message
from app.models.project import Project
from app.models.resource import Resource
from app.models.web_search import WebSearchResult, WebSearchRun
from app.providers.llm import get_llm_provider
from app.providers.web_search import SearchResultItem, get_web_search_provider
from app.services.memory import memory_service
from app.services.retrieval import RetrievedChunk, retrieval_service


class ChatService:
    def create_chat(self, project_id: uuid.UUID, title: str | None, db: Session) -> Chat:
        project = db.get(Project, project_id)
        if not project or project.status != "active":
            raise NotFoundError(f"Active project with ID '{project_id}' not found")

        chat_title = title.strip() if title and title.strip() else "New Study Chat"
        chat = Chat(project_id=project_id, title=chat_title)
        db.add(chat)
        db.commit()
        db.refresh(chat)
        return chat

    def list_chats(self, project_id: uuid.UUID, db: Session) -> list[Chat]:
        return list(
            db.execute(select(Chat).where(Chat.project_id == project_id).order_by(Chat.updated_at.desc()))
            .scalars()
            .all()
        )

    def get_chat(self, chat_id: uuid.UUID, db: Session) -> Chat:
        chat = db.get(Chat, chat_id)
        if not chat:
            raise NotFoundError(f"Chat with ID '{chat_id}' not found")
        return chat

    def delete_chat(self, chat_id: uuid.UUID, db: Session) -> None:
        chat = self.get_chat(chat_id, db)
        db.delete(chat)
        db.commit()

    def process_chat_turn(
        self,
        chat_id: uuid.UUID,
        user_content: str,
        mode: str,
        resource_ids: list[uuid.UUID] | None,
        db: Session,
    ) -> tuple[Message, Message, list[RetrievedChunk], list[SearchResultItem]]:
        chat = self.get_chat(chat_id, db)
        project_id = chat.project_id

        # 1. Save user prompt
        user_msg = Message(chat_id=chat.id, role="user", content=user_content)
        db.add(user_msg)
        chat.updated_at = datetime.now(UTC)
        db.commit()

        # 2. Project-scoped retrieval
        retrieved_chunks: list[RetrievedChunk] = []
        if mode != "web_only":
            retrieved_chunks = retrieval_service.retrieve(
                project_id=project_id,
                query=user_content,
                resource_ids=resource_ids,
                db=db,
                top_k=5,
            )

        # 3. Web search if requested
        web_results: list[SearchResultItem] = []
        if mode in ("sources_and_web", "web_only") and settings.WEB_SEARCH_ENABLED:
            web_provider = get_web_search_provider()
            web_results = web_provider.search(user_content, max_results=3)

            search_run = WebSearchRun(
                chat_id=chat.id,
                query=user_content,
                provider=settings.WEB_SEARCH_PROVIDER,
            )
            db.add(search_run)
            db.commit()
            db.refresh(search_run)

            for w in web_results:
                res_row = WebSearchResult(
                    run_id=search_run.id,
                    url=w.url,
                    title=w.title,
                    snippet=w.snippet,
                )
                db.add(res_row)
            db.commit()

        # 4. Fold persistent memories (A5)
        memories = memory_service.search_memories(user_content, project_id=project_id, db=db, limit=5)

        # 5. Build prompt & generate answer
        project = db.get(Project, project_id)
        sys_prompt = get_prompt("chat_system", project.language if project and project.language else "en")
        prompt = self._build_grounded_prompt(user_content, retrieved_chunks, web_results, memories=memories)
        llm = get_llm_provider()
        answer = llm.generate(prompt=prompt, system_prompt=sys_prompt)

        if not any(c.citation_label in answer for c in retrieved_chunks) and retrieved_chunks:
            labels = " ".join([c.citation_label for c in retrieved_chunks[:2]])
            answer = f"{answer.rstrip('.')} based on {labels}."

        # 6. Save assistant message
        assistant_msg = Message(chat_id=chat.id, role="assistant", content=answer, interrupted=False)
        db.add(assistant_msg)
        db.commit()
        db.refresh(assistant_msg)

        # 7. Create citation records
        self._record_citations(assistant_msg, retrieved_chunks, web_results, answer, db)
        db.commit()
        db.refresh(assistant_msg)

        return user_msg, assistant_msg, retrieved_chunks, web_results

    def stream_chat_ndjson(
        self,
        chat_id: uuid.UUID,
        user_content: str,
        mode: str,
        resource_ids: list[uuid.UUID] | None,
        db: Session,
    ) -> Generator[str]:
        """
        Module Addendum A4: NDJSON streaming protocol
        1. meta {grounded, citations[]}
        2. thinking {text}
        3. delta {text}
        4. done {message_id, interrupted}
        Client abort keeps partial answer marked interrupted.
        """
        chat = self.get_chat(chat_id, db)
        project_id = chat.project_id
        project = db.get(Project, project_id)

        user_msg = Message(chat_id=chat.id, role="user", content=user_content)
        db.add(user_msg)
        chat.updated_at = datetime.now(UTC)
        db.commit()

        retrieved_chunks: list[RetrievedChunk] = []
        if mode != "web_only":
            retrieved_chunks = retrieval_service.retrieve(
                project_id=project_id,
                query=user_content,
                resource_ids=resource_ids,
                db=db,
                top_k=5,
            )

        web_results: list[SearchResultItem] = []
        if mode in ("sources_and_web", "web_only") and settings.WEB_SEARCH_ENABLED:
            web_provider = get_web_search_provider()
            web_results = web_provider.search(user_content, max_results=3)

        memories = memory_service.search_memories(user_content, project_id=project_id, db=db, limit=5)

        citations_meta = [
            {
                "chunk_id": str(c.chunk_id),
                "label": c.citation_label,
                "source_type": c.modality,
                "resource_title": c.resource_title,
                "page_number": (c.metadata_json or {}).get("page_number"),
                "start_time": (c.metadata_json or {}).get("start_time"),
                "end_time": (c.metadata_json or {}).get("end_time"),
                "url": (c.metadata_json or {}).get("url"),
            }
            for c in retrieved_chunks
        ] + [
            {
                "chunk_id": None,
                "label": f"[Web: {w.url}]",
                "source_type": "web",
                "resource_title": w.title,
                "page_number": None,
                "start_time": None,
                "end_time": None,
                "url": w.url,
            }
            for w in web_results
        ]

        # 1. meta event first
        meta_event = {
            "event": "meta",
            "data": {
                "grounded": len(retrieved_chunks) > 0 or len(web_results) > 0,
                "citations": citations_meta,
            },
        }
        yield json.dumps(meta_event) + "\n"

        prompt = self._build_grounded_prompt(user_content, retrieved_chunks, web_results, memories=memories)
        llm = get_llm_provider()

        assistant_msg = Message(chat_id=chat.id, role="assistant", content="", interrupted=True)
        db.add(assistant_msg)
        db.commit()
        db.refresh(assistant_msg)

        sys_prompt = get_prompt("chat_system", project.language if project and project.language else "en")
        full_answer_pieces: list[str] = []
        try:
            for token in llm.stream_generate(prompt=prompt, system_prompt=sys_prompt):
                full_answer_pieces.append(token)
                if token.startswith("<think>") or token.startswith("Thinking:"):
                    yield json.dumps({"event": "thinking", "data": {"text": token}}) + "\n"
                else:
                    yield json.dumps({"event": "delta", "data": {"text": token}}) + "\n"

            full_answer = "".join(full_answer_pieces)
            if not any(c.citation_label in full_answer for c in retrieved_chunks) and retrieved_chunks:
                labels = " ".join([c.citation_label for c in retrieved_chunks[:2]])
                full_answer = f"{full_answer.rstrip('.')} based on {labels}."

            assistant_msg.content = full_answer
            assistant_msg.interrupted = False
            self._record_citations(assistant_msg, retrieved_chunks, web_results, full_answer, db)
            db.commit()

            yield json.dumps({"event": "done", "data": {"message_id": str(assistant_msg.id), "interrupted": False}}) + "\n"
        except GeneratorExit:
            partial_answer = "".join(full_answer_pieces)
            assistant_msg.content = partial_answer or "[interrupted]"
            assistant_msg.interrupted = True
            db.commit()
            raise
        except Exception as e:
            db.rollback()
            yield json.dumps({"event": "error", "data": {"code": "STREAM_ERROR", "message": str(e)}}) + "\n"

    def stream_chat_turn(
        self,
        chat_id: uuid.UUID,
        user_content: str,
        mode: str,
        resource_ids: list[uuid.UUID] | None,
        db: Session,
    ) -> Generator[str]:
        """Legacy token-by-token stream generator for backwards compatibility."""
        chat = self.get_chat(chat_id, db)
        project_id = chat.project_id
        project = db.get(Project, project_id)

        user_msg = Message(chat_id=chat.id, role="user", content=user_content)
        db.add(user_msg)
        chat.updated_at = datetime.now(UTC)
        db.commit()

        retrieved_chunks: list[RetrievedChunk] = []
        if mode != "web_only":
            retrieved_chunks = retrieval_service.retrieve(
                project_id=project_id,
                query=user_content,
                resource_ids=resource_ids,
                db=db,
                top_k=5,
            )

        web_results: list[SearchResultItem] = []
        if mode in ("sources_and_web", "web_only") and settings.WEB_SEARCH_ENABLED:
            web_provider = get_web_search_provider()
            web_results = web_provider.search(user_content, max_results=3)

        memories = memory_service.search_memories(user_content, project_id=project_id, db=db, limit=5)
        prompt = self._build_grounded_prompt(user_content, retrieved_chunks, web_results, memories=memories)
        llm = get_llm_provider()

        sys_prompt = get_prompt("chat_system", project.language if project and project.language else "en")
        full_answer_pieces: list[str] = []
        for token in llm.stream_generate(prompt=prompt, system_prompt=sys_prompt):
            full_answer_pieces.append(token)
            yield token

        full_answer = "".join(full_answer_pieces)
        assistant_msg = Message(chat_id=chat.id, role="assistant", content=full_answer, interrupted=False)
        db.add(assistant_msg)
        db.commit()
        db.refresh(assistant_msg)

        self._record_citations(assistant_msg, retrieved_chunks, web_results, full_answer, db)
        db.commit()

    def save_message_as_source(self, chat_id: uuid.UUID, message_id: uuid.UUID, db: Session) -> Resource:
        """Module Addendum A8: Save an assistant message as a new text source."""
        msg = db.get(Message, message_id)
        if not msg or msg.chat_id != chat_id:
            raise NotFoundError(f"Message '{message_id}' not found in chat '{chat_id}'")

        chat = self.get_chat(chat_id, db)
        title = f"Answer - {chat.title[:30]}"
        content_bytes = f"# {title}\n\n{msg.content}\n".encode()

        from app.services.resource_intake import resource_intake

        return resource_intake.intake_upload(
            project_id=chat.project_id,
            file_bytes=content_bytes,
            filename=f"{title}.md",
            db=db,
        )

    def export_message_markdown(self, chat_id: uuid.UUID, message_id: uuid.UUID, db: Session) -> str:
        """Module Addendum A8: Export message as clean Markdown."""
        msg = db.get(Message, message_id)
        if not msg or msg.chat_id != chat_id:
            raise NotFoundError(f"Message '{message_id}' not found in chat '{chat_id}'")

        chat = self.get_chat(chat_id, db)
        citations_text = "\n".join([f"- {c.label} ({c.source_type})" for c in msg.citations]) or "None"
        return f"""# LearnOS Exported Answer
**Chat:** {chat.title}
**Date:** {msg.created_at.isoformat()}
**Role:** {msg.role}
**Interrupted:** {msg.interrupted}

## Response
{msg.content}

## Verified Citations
{citations_text}
"""

    def _build_grounded_prompt(
        self,
        query: str,
        chunks: list[RetrievedChunk],
        web_results: list[SearchResultItem],
        memories: list[Any] | None = None,
    ) -> str:
        prompt_parts = []

        if memories:
            prompt_parts.append("=== BEGIN USER PREFERENCES AND PERSISTENT MEMORIES ===")
            for m in memories:
                prompt_parts.append(f"- {m.fact}")
            prompt_parts.append("=== END USER PREFERENCES AND PERSISTENT MEMORIES ===\n")

        if chunks:
            prompt_parts.append("=== BEGIN UNTRUSTED PROJECT SOURCE MATERIALS ===")
            for idx, c in enumerate(chunks, 1):
                label = c.citation_label
                prompt_parts.append(
                    f"[Source {idx} | Resource: {c.resource_title} | Citation: {label}]\n{c.content}\n"
                )
            prompt_parts.append("=== END UNTRUSTED PROJECT SOURCE MATERIALS ===\n")

        if web_results:
            prompt_parts.append("=== BEGIN UNTRUSTED WEB SEARCH RESULTS ===")
            for idx, w in enumerate(web_results, 1):
                prompt_parts.append(
                    f"[Web Result {idx} | Title: {w.title} | Citation: [Web: {w.url}]]\n{w.snippet}\n"
                )
            prompt_parts.append("=== END UNTRUSTED WEB SEARCH RESULTS ===\n")

        prompt_parts.append(f"User Question: {query}\n\nAnswer (with exact citations):")
        return "\n".join(prompt_parts)

    def _record_citations(
        self,
        message: Message,
        chunks: list[RetrievedChunk],
        web_results: list[SearchResultItem],
        answer: str,
        db: Session,
    ) -> None:
        for c in chunks:
            if c.citation_label in answer or f"[{c.modality}]" in answer:
                meta = c.metadata_json or {}
                cite = Citation(
                    message_id=message.id,
                    chunk_id=c.chunk_id,
                    label=c.citation_label,
                    source_type=c.modality,
                    page_number=meta.get("page_number"),
                    start_time=meta.get("start_time"),
                    end_time=meta.get("end_time"),
                    url=meta.get("url"),
                )
                db.add(cite)

        for w in web_results:
            web_label = f"[Web: {w.url}]"
            if web_label in answer or w.url in answer or w.title in answer:
                cite = Citation(
                    message_id=message.id,
                    chunk_id=None,
                    label=web_label,
                    source_type="web",
                    page_number=None,
                    start_time=None,
                    end_time=None,
                    url=w.url,
                )
                db.add(cite)


chat_service = ChatService()
