import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.memory import MemoryCreate, MemoryResponse, MemoryUpdate
from app.services.memory import memory_service

router = APIRouter(prefix="/memory", tags=["Memory"])


@router.get("", response_model=list[MemoryResponse], summary="List or search persistent user memories")
def list_or_search_memories(
    q: str | None = Query(None, description="Search keyword for memories live preview"),
    project_id: uuid.UUID | None = Query(None, description="Optional project ID scope"),
    db: Session = Depends(get_db),
) -> list[MemoryResponse]:
    if q and q.strip():
        items = memory_service.search_memories(q.strip(), project_id, db)
    else:
        items = memory_service.list_memories(project_id, db)
    return [MemoryResponse.model_validate(m) for m in items]


@router.post("", response_model=MemoryResponse, status_code=status.HTTP_201_CREATED, summary="Save a durable user fact")
def create_memory(
    payload: MemoryCreate,
    db: Session = Depends(get_db),
) -> MemoryResponse:
    mem = memory_service.add_memory(
        fact=payload.fact,
        project_id=payload.project_id,
        source_query=payload.source_query,
        db=db,
    )
    return MemoryResponse.model_validate(mem)


@router.patch("/{memory_id}", response_model=MemoryResponse, summary="Edit a persistent memory")
def update_memory(
    memory_id: uuid.UUID,
    payload: MemoryUpdate,
    db: Session = Depends(get_db),
) -> MemoryResponse:
    fact = payload.fact or ""
    mem = memory_service.update_memory(memory_id, fact, db)
    return MemoryResponse.model_validate(mem)


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a persistent memory")
def delete_memory(
    memory_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> None:
    memory_service.delete_memory(memory_id, db)
