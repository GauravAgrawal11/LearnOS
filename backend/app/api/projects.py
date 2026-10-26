import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.project import (
    DeletionReceiptResponse,
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
)
from app.services.project import project_service

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.get("", response_model=list[ProjectResponse], summary="List all active projects")
def list_projects(db: Session = Depends(get_db)) -> list[ProjectResponse]:
    return project_service.list_projects(db)


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED, summary="Create a new project")
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> ProjectResponse:
    return project_service.create_project(payload, db)


@router.get("/{project_id}", response_model=ProjectResponse, summary="Get project details")
def get_project(project_id: uuid.UUID, db: Session = Depends(get_db)) -> ProjectResponse:
    return project_service.get_project(project_id, db)


@router.patch("/{project_id}", response_model=ProjectResponse, summary="Update or rename project")
def update_project(
    project_id: uuid.UUID,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return project_service.update_project(project_id, payload, db)


@router.delete("/{project_id}", response_model=DeletionReceiptResponse, summary="Delete project and unreferenced assets")
def delete_project(project_id: uuid.UUID, db: Session = Depends(get_db)) -> DeletionReceiptResponse:
    receipt = project_service.delete_project(project_id, db)
    return DeletionReceiptResponse(
        id=receipt.id,
        entity_type=receipt.entity_type,
        entity_id=receipt.entity_id,
        counts=receipt.counts,
        created_at=receipt.created_at,
    )
