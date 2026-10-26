import json
import uuid

from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.chat import (
    ChatCreate,
    ChatDetailResponse,
    ChatResponse,
    CitationResponse,
    MessagePromptRequest,
    MessageResponse,
)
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
    db: Session = Depends(get_db),
) -> None:
    chat_service.delete_chat(chat_id, db)


@router.post(
    "/chats/{chat_id}/messages",
    response_model=MessageResponse,
    summary="Send a message in a chat and generate a grounded, cited answer",
)
def send_message(
    chat_id: uuid.UUID,
    payload: MessagePromptRequest,
    db: Session = Depends(get_db),
):
    if payload.stream:
        # Server-Sent Events token stream
        def event_stream():
            for token in chat_service.stream_chat_turn(
                chat_id=chat_id,
                user_content=payload.content,
                mode=payload.mode,
                resource_ids=payload.resource_ids,
                db=db,
            ):
                yield f"data: {json.dumps({'token': token})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"

        return StreamingResponse(event_stream(), media_type="text/event-stream")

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
