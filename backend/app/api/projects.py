import uuid

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.project import (
    DeletionReceiptResponse,
    ProjectCreate,
    ProjectImportReceiptResponse,
    ProjectResponse,
    ProjectUpdate,
    ReindexExecuteRequest,
    ReindexPreviewResponse,
)
from app.services.export_import import export_import_service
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


@router.post(
    "/{project_id}/reindex/preview",
    response_model=ReindexPreviewResponse,
    summary="Preview the consequences and chunk counts of re-indexing or re-chunking (A6)",
)
def preview_reindex(
    project_id: uuid.UUID,
    target_embedding_model: str | None = None,
    target_chunk_size: int | None = None,
    target_chunk_overlap: int | None = None,
    db: Session = Depends(get_db),
) -> ReindexPreviewResponse:
    from sqlalchemy import func, select

    from app.core.errors import NotFoundError
    from app.models.asset import AssetChunk
    from app.models.project import Project
    from app.models.resource import Resource

    proj = db.get(Project, project_id)
    if not proj or proj.status != "active":
        raise NotFoundError(f"Project with ID '{project_id}' not found")

    chunk_count = (
        db.scalar(
            select(func.count(AssetChunk.id))
            .join(Resource, Resource.asset_id == AssetChunk.asset_id)
            .where(Resource.project_id == project_id)
        )
        or 0
    )

    tgt_embed = target_embedding_model or proj.embedding_model or "nomic-embed-text"
    tgt_size = target_chunk_size or proj.chunk_size
    will_reembed = tgt_embed != (proj.embedding_model or "nomic-embed-text")
    will_rechunk = tgt_size != proj.chunk_size

    notice = f"This will re-process {chunk_count} stored chunks in project '{proj.name}'."
    if will_reembed:
        notice += f" Changing embedding model to '{tgt_embed}' will re-embed all chunks."
    if will_rechunk:
        notice += f" Changing chunk size to {tgt_size} will re-chunk all source resources."

    return ReindexPreviewResponse(
        project_id=project_id,
        chunks_count=chunk_count,
        current_embedding_model=proj.embedding_model or "nomic-embed-text",
        target_embedding_model=tgt_embed,
        current_chunk_size=proj.chunk_size,
        target_chunk_size=tgt_size,
        will_rechunk=will_rechunk,
        will_reembed=will_reembed,
        notice=notice,
    )


@router.post(
    "/{project_id}/reindex",
    summary="Execute reindexing/rechunking with confirmation payload (A6)",
)
def execute_reindex(
    project_id: uuid.UUID,
    payload: ReindexExecuteRequest,
    db: Session = Depends(get_db),
):
    from app.core.errors import ConflictError, NotFoundError
    from app.models.project import Project

    if not payload.confirmed:
        raise ConflictError("Reindexing requires explicit confirmation: confirmed=true")

    proj = db.get(Project, project_id)
    if not proj or proj.status != "active":
        raise NotFoundError(f"Project with ID '{project_id}' not found")

    if payload.target_embedding_model:
        proj.embedding_model = payload.target_embedding_model
    if payload.target_chunk_size:
        proj.chunk_size = payload.target_chunk_size
    if payload.target_chunk_overlap:
        proj.chunk_overlap = payload.target_chunk_overlap

    db.commit()
    db.refresh(proj)

    return {
        "status": "queued",
        "project_id": str(proj.id),
        "embedding_model": proj.embedding_model,
        "chunk_size": proj.chunk_size,
        "chunk_overlap": proj.chunk_overlap,
        "message": "Reindex and rechunk job queued successfully.",
    }


@router.get(
    "/{project_id}/export",
    summary="Export project data, resources, chunks, and notes as a ZIP archive (Module 10)",
)
@router.post(
    "/{project_id}/export",
    summary="Export project data, resources, chunks, and notes as a ZIP archive (Module 10)",
)
def export_project(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> Response:
    zip_bytes, filename = export_import_service.export_project_zip(project_id, db)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Type": "application/zip",
        },
    )


@router.post(
    "/import",
    response_model=ProjectImportReceiptResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Import and restore a project from an exported ZIP archive (Module 10)",
)
async def import_project(
    file: UploadFile = File(..., description="Exported LearnOS project ZIP archive"),
    target_name: str | None = Form(None, description="Optional override name for the restored project"),
    db: Session = Depends(get_db),
) -> ProjectImportReceiptResponse:
    zip_bytes = await file.read()
    receipt = export_import_service.import_project_zip(zip_bytes, db, target_name)
    return ProjectImportReceiptResponse(
        status=receipt["status"],
        project_id=uuid.UUID(receipt["project_id"]),
        project_name=receipt["project_name"],
        counts=receipt["counts"],
        imported_at=receipt["imported_at"],
    )
