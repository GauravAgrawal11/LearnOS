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
from app.services.query_router import is_chitchat_query
from app.services.retrieval import RetrievedChunk, retrieval_service
from app.services.text_postprocessor import clean_answer_postprocess, normalize_markdown_text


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

    def delete_chat(self, chat_id: uuid.UUID, db: Session, keep_artifacts: bool = False) -> dict[str, Any]:
        chat = self.get_chat(chat_id, db)
        msg_count = len(chat.messages)
        title = chat.title
        db.delete(chat)
        db.commit()
        return {
            "deleted_chat_id": str(chat_id),
            "title": title,
            "messages_deleted": msg_count,
            "kept_in_library": keep_artifacts,
        }

    def clear_chat_messages(self, chat_id: uuid.UUID, db: Session) -> dict[str, Any]:
        chat = self.get_chat(chat_id, db)
        msg_count = len(chat.messages)
        for msg in list(chat.messages):
            db.delete(msg)
        chat.updated_at = datetime.now(UTC)
        db.commit()
        db.refresh(chat)
        return {
            "chat_id": str(chat_id),
            "title": chat.title,
            "messages_cleared": msg_count,
            "message_count": 0,
        }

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

        # 2. Check chitchat pre-filter (A4)
        is_greeting = is_chitchat_query(user_content)
        retrieved_chunks: list[RetrievedChunk] = []
        web_results: list[SearchResultItem] = []

        if not is_greeting:
            if mode != "web_only":
                retrieved_chunks = retrieval_service.retrieve(
                    project_id=project_id,
                    query=user_content,
                    resource_ids=resource_ids,
                    db=db,
                    top_k=5,
                )

            should_search_web = False
            if mode == "web_only":
                should_search_web = True
            elif mode == "sources_and_web":
                should_search_web = True
            elif mode == "auto":
                should_search_web = len(retrieved_chunks) == 0

            if should_search_web and settings.WEB_SEARCH_ENABLED:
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
        prompt = self._build_grounded_prompt(
            user_content, retrieved_chunks, web_results, memories=memories, is_greeting=is_greeting
        )
        llm = get_llm_provider()
        raw_answer = llm.generate(prompt=prompt, system_prompt=sys_prompt)

        available_cites = [
            {"id": str(c.chunk_id), "label": f"[{idx}] {c.citation_label}", "source_type": c.modality}
            for idx, c in enumerate(retrieved_chunks, 1)
        ] + [
            {"id": str(len(retrieved_chunks) + idx), "label": f"[{len(retrieved_chunks) + idx}] {w.title}", "source_type": "web"}
            for idx, w in enumerate(web_results, 1)
        ]

        cleaned_answer, _ = clean_answer_postprocess(
            raw_answer, available_citations=available_cites, is_chitchat=is_greeting
        )

        # 6. Save assistant message
        assistant_msg = Message(chat_id=chat.id, role="assistant", content=cleaned_answer, interrupted=False)
        db.add(assistant_msg)
        db.commit()
        db.refresh(assistant_msg)

        # 7. Create citation records
        if not is_greeting:
            self._record_citations(assistant_msg, retrieved_chunks, web_results, cleaned_answer, db)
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
        1. meta {grounded, citations[], suggestions[]}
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

        # Check chitchat pre-filter (A4)
        is_greeting = is_chitchat_query(user_content)
        retrieved_chunks: list[RetrievedChunk] = []
        web_results: list[SearchResultItem] = []

        if not is_greeting:
            if mode != "web_only":
                retrieved_chunks = retrieval_service.retrieve(
                    project_id=project_id,
                    query=user_content,
                    resource_ids=resource_ids,
                    db=db,
                    top_k=5,
                )

            should_search_web = False
            if mode == "web_only":
                should_search_web = True
            elif mode == "sources_and_web":
                should_search_web = True
            elif mode == "auto":
                should_search_web = len(retrieved_chunks) == 0

            if should_search_web and settings.WEB_SEARCH_ENABLED:
                web_provider = get_web_search_provider()
                web_results = web_provider.search(user_content, max_results=3)

        memories = memory_service.search_memories(user_content, project_id=project_id, db=db, limit=5)

        citations_meta = []
        if not is_greeting:
            citations_meta = [
                {
                    "id": str(idx),
                    "marker": idx,
                    "chunk_id": str(c.chunk_id),
                    "label": f"[{idx}] {c.citation_label}",
                    "source_type": c.modality,
                    "resource_title": c.resource_title,
                    "page_number": (c.metadata_json or {}).get("page_number"),
                    "start_time": (c.metadata_json or {}).get("start_time"),
                    "end_time": (c.metadata_json or {}).get("end_time"),
                    "url": (c.metadata_json or {}).get("url"),
                    "snippet": c.content[:200] if c.content else "",
                }
                for idx, c in enumerate(retrieved_chunks, 1)
            ] + [
                {
                    "id": str(len(retrieved_chunks) + idx),
                    "marker": len(retrieved_chunks) + idx,
                    "chunk_id": None,
                    "label": f"[{len(retrieved_chunks) + idx}] {w.title}",
                    "source_type": "web",
                    "resource_title": w.title,
                    "page_number": None,
                    "start_time": None,
                    "end_time": None,
                    "url": w.url,
                    "snippet": w.snippet[:200] if w.snippet else "",
                }
                for idx, w in enumerate(web_results, 1)
            ]

        # Generate suggestions if greeting and workspace has sources
        suggestions: list[str] = []
        if is_greeting:
            resources = db.execute(select(Resource).where(Resource.project_id == project_id).limit(3)).scalars().all()
            for r in resources:
                suggestions.append(f"Summarize {r.title}")
                if len(suggestions) < 3:
                    suggestions.append(f"Quiz me on {r.title}")
            suggestions = suggestions[:3]

        # 1. meta event first
        meta_event = {
            "event": "meta",
            "data": {
                "grounded": len(citations_meta) > 0,
                "citations": citations_meta,
                "suggestions": suggestions,
            },
        }
        yield json.dumps(meta_event) + "\n"

        prompt = self._build_grounded_prompt(
            user_content, retrieved_chunks, web_results, memories=memories, is_greeting=is_greeting
        )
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
            cleaned_answer, _ = clean_answer_postprocess(
                full_answer, available_citations=citations_meta, is_chitchat=is_greeting
            )

            assistant_msg.content = cleaned_answer
            assistant_msg.interrupted = False
            if not is_greeting:
                self._record_citations(assistant_msg, retrieved_chunks, web_results, cleaned_answer, db)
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
        is_greeting: bool = False,
    ) -> str:
        if is_greeting:
            return (
                f"User Question: {query}\n\n"
                "INSTRUCTIONS:\n"
                "- This is a greeting, pleasantry, or casual chit-chat.\n"
                "- Reply warmly, directly, and helpfully in 1 or 2 friendly sentences.\n"
                "- Do NOT invent, cite, or reference any sources or search results.\n"
                "- Do NOT describe any internal retrieval or search process.\n"
                "- If the user needs assistance, warmly invite them to ask about their course materials or study topics.\n\n"
                "Response:"
            )

        prompt_parts = []

        if memories:
            prompt_parts.append("=== BEGIN USER PREFERENCES AND PERSISTENT MEMORIES ===")
            for m in memories:
                prompt_parts.append(f"- {m.fact}")
            prompt_parts.append("=== END USER PREFERENCES AND PERSISTENT MEMORIES ===\n")

        evidence_idx = 1
        if chunks:
            prompt_parts.append("=== BEGIN VERIFIED PROJECT SOURCE MATERIALS ===")
            for c in chunks:
                loc = c.citation_label
                prompt_parts.append(
                    f"[{evidence_idx}] (Source: {c.resource_title} | Location: {loc})\n{c.content}\n"
                )
                evidence_idx += 1
            prompt_parts.append("=== END VERIFIED PROJECT SOURCE MATERIALS ===\n")

        if web_results:
            prompt_parts.append("=== BEGIN LIVE WEB SEARCH RESULTS ===")
            for w in web_results:
                prompt_parts.append(
                    f"[{evidence_idx}] (Web: {w.title})\n{w.snippet}\n"
                )
                evidence_idx += 1
            prompt_parts.append("=== END LIVE WEB SEARCH RESULTS ===\n")

        prompt_parts.append(
            f"User Question: {query}\n\n"
            "STRICT ANSWER RULES:\n"
            "1. Answer the question directly first, keeping explanations clear, concise, and structured.\n"
            "2. Cite evidence using ONLY numeric bracketed markers matching the evidence numbers above, e.g. [1], [2].\n"
            "3. NEVER print raw URLs, web links, or labels like [Web: ...].\n"
            "4. NEVER mention internal retrieval details, such as 'the web search results provided', 'based on the provided context', or 'according to the documents'.\n"
            "5. If the provided sources do not contain the answer, say so plainly without guessing, and suggest what topic or search to try next.\n\n"
            "Response:"
        )
        return "\n".join(prompt_parts)

    def _record_citations(
        self,
        message: Message,
        chunks: list[RetrievedChunk],
        web_results: list[SearchResultItem],
        answer: str,
        db: Session,
    ) -> list[Citation]:
        recorded: list[Citation] = []
        if not answer:
            return recorded

        for idx, c in enumerate(chunks, 1):
            marker = f"[{idx}]"
            if marker in answer or c.citation_label in answer:
                meta = c.metadata_json or {}
                cite = Citation(
                    message_id=message.id,
                    chunk_id=c.chunk_id,
                    label=f"[{idx}] {c.citation_label}",
                    source_type=c.modality,
                    page_number=meta.get("page_number"),
                    start_time=meta.get("start_time"),
                    end_time=meta.get("end_time"),
                    url=meta.get("url"),
                )
                db.add(cite)
                recorded.append(cite)

        offset = len(chunks)
        for idx, w in enumerate(web_results, 1):
            marker = f"[{offset + idx}]"
            if marker in answer or (w.title and w.title[:20] in answer):
                cite = Citation(
                    message_id=message.id,
                    chunk_id=None,
                    label=f"[{offset + idx}] {w.title[:35]}",
                    source_type="web",
                    page_number=None,
                    start_time=None,
                    end_time=None,
                    url=w.url,
                )
                db.add(cite)
                recorded.append(cite)

        return recorded


chat_service = ChatService()
