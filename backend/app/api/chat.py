import uuid

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rate_limit import rate_limit_model_calls
from app.schemas.chat import (
    ChatCreate,
    ChatDetailResponse,
    ChatResponse,
    CitationResponse,
    MessagePromptRequest,
    MessageResponse,
)
from app.schemas.resource import ResourceResponse
from app.services.chat import chat_service

router = APIRouter(tags=["Chat"])


@router.post(
    "/projects/{project_id}/chats",
    response_model=ChatResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new chat conversation for a project",
)
def create_chat(
    project_id: uuid.UUID,
    payload: ChatCreate,
    db: Session = Depends(get_db),
) -> ChatResponse:
    chat = chat_service.create_chat(project_id, payload.title, db)
    return ChatResponse(
        id=chat.id,
        project_id=chat.project_id,
        title=chat.title,
        created_at=chat.created_at,
        updated_at=chat.updated_at,
        message_count=0,
    )


@router.get(
    "/projects/{project_id}/chats",
    response_model=list[ChatResponse],
    summary="List all chats for a project",
)
def list_chats(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[ChatResponse]:
    chats = chat_service.list_chats(project_id, db)
    return [
        ChatResponse(
            id=c.id,
            project_id=c.project_id,
            title=c.title,
            created_at=c.created_at,
            updated_at=c.updated_at,
            message_count=len(c.messages),
        )
        for c in chats
    ]


@router.get(
    "/chats/{chat_id}",
    response_model=ChatDetailResponse,
    summary="Get chat details with all messages and citations",
)
def get_chat(
    chat_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ChatDetailResponse:
    chat = chat_service.get_chat(chat_id, db)
    messages = [
        MessageResponse(
            id=m.id,
            chat_id=m.chat_id,
            role=m.role,
            content=m.content,
            citations=[
                CitationResponse(
                    id=c.id,
                    chunk_id=c.chunk_id,
                    label=c.label,
                    source_type=c.source_type,
                    page_number=c.page_number,
                    start_time=c.start_time,
                    end_time=c.end_time,
                    url=c.url,
                )
                for c in m.citations
            ],
            created_at=m.created_at,
        )
        for m in chat.messages
    ]
    return ChatDetailResponse(
        id=chat.id,
        project_id=chat.project_id,
        title=chat.title,
        created_at=chat.created_at,
        updated_at=chat.updated_at,
        message_count=len(messages),
        messages=messages,
    )


@router.delete(
    "/chats/{chat_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a chat conversation",
)
def delete_chat(
    chat_id: uuid.UUID,
    keep_artifacts: bool = False,
    db: Session = Depends(get_db),
) -> None:
    chat_service.delete_chat(chat_id, db, keep_artifacts=keep_artifacts)


@router.get(
    "/chats/{chat_id}/messages",
    response_model=list[MessageResponse],
    summary="List all messages and citations in a chat conversation",
)
def list_chat_messages(
    chat_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[MessageResponse]:
    chat = chat_service.get_chat(chat_id, db)
    return [
        MessageResponse(
            id=m.id,
            chat_id=m.chat_id,
            role=m.role,
            content=m.content,
            interrupted=m.interrupted,
            citations=[
                CitationResponse(
                    id=c.id,
                    chunk_id=c.chunk_id,
                    label=c.label,
                    source_type=c.source_type,
                    page_number=c.page_number,
                    start_time=c.start_time,
                    end_time=c.end_time,
                    url=c.url,
                )
                for c in m.citations
            ],
            created_at=m.created_at,
        )
        for m in chat.messages
    ]


@router.post(
    "/chats/{chat_id}/messages",
    response_model=MessageResponse,
    summary="Send a message in a chat and generate a grounded, cited answer",
)
def send_message(
    chat_id: uuid.UUID,
    payload: MessagePromptRequest,
    db: Session = Depends(get_db),
    _rate_limit: None = Depends(rate_limit_model_calls),
):
    if payload.stream:
        return StreamingResponse(
            chat_service.stream_chat_ndjson(
                chat_id=chat_id,
                user_content=payload.content,
                mode=payload.mode,
                resource_ids=payload.resource_ids,
                db=db,
            ),
            media_type="application/x-ndjson",
        )

    # Synchronous completion
    _, assistant_msg, _, _ = chat_service.process_chat_turn(
        chat_id=chat_id,
        user_content=payload.content,
        mode=payload.mode,
        resource_ids=payload.resource_ids,
        db=db,
    )

    return MessageResponse(
        id=assistant_msg.id,
        chat_id=assistant_msg.chat_id,
        role=assistant_msg.role,
        content=assistant_msg.content,
        interrupted=assistant_msg.interrupted,
        citations=[
            CitationResponse(
                id=c.id,
                chunk_id=c.chunk_id,
                label=c.label,
                source_type=c.source_type,
                page_number=c.page_number,
                start_time=c.start_time,
                end_time=c.end_time,
                url=c.url,
            )
            for c in assistant_msg.citations
        ],
        created_at=assistant_msg.created_at,
    )


@router.post(
    "/chats/{chat_id}/messages/{message_id}/save-as-source",
    response_model=ResourceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save an assistant message as a new text source (A8)",
)
def save_message_as_source(
    chat_id: uuid.UUID,
    message_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ResourceResponse:
    from app.api.resources import _build_resource_response

    res = chat_service.save_message_as_source(chat_id=chat_id, message_id=message_id, db=db)
    return _build_resource_response(res, db)


@router.get(
    "/chats/{chat_id}/messages/{message_id}/export",
    summary="Export a chat message as Markdown (A8)",
)
def export_message(
    chat_id: uuid.UUID,
    message_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> Response:
    md_content = chat_service.export_message_markdown(chat_id=chat_id, message_id=message_id, db=db)
    return Response(content=md_content, media_type="text/markdown")


@router.post(
    "/chats/{chat_id}/clear",
    summary="Clear all messages from a conversation while keeping the chat intact",
)
def clear_chat(
    chat_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict:
    return chat_service.clear_chat_messages(chat_id=chat_id, db=db)


@router.delete(
    "/chats/{chat_id}",
    summary="Delete a chat conversation (ChatGPT-style deletion)",
)
def delete_chat(
    chat_id: uuid.UUID,
    keep_artifacts: bool = False,
    db: Session = Depends(get_db),
) -> dict:
    return chat_service.delete_chat(chat_id=chat_id, keep_artifacts=keep_artifacts, db=db)

