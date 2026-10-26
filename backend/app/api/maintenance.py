from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.project import DeleteAllRequest, DeletionReceiptResponse, StorageUsageResponse
from app.services.deletion import deletion_engine
from app.services.project import project_service

router = APIRouter(prefix="/maintenance", tags=["Maintenance & Storage"])


@router.post("/delete-everything", response_model=DeletionReceiptResponse, status_code=status.HTTP_200_OK, summary="Delete all projects, assets, and local files")
def delete_everything(payload: DeleteAllRequest, db: Session = Depends(get_db)) -> DeletionReceiptResponse:
    receipt = project_service.delete_everything(payload.confirmation, db)
    return DeletionReceiptResponse(
        id=receipt.id,
        entity_type=receipt.entity_type,
        entity_id=receipt.entity_id,
        counts=receipt.counts,
        created_at=receipt.created_at,
    )


@router.post("/sweep", summary="Run orphan sweeper")
def sweep_orphans(
    dry_run: bool = Query(True, description="When true, only report orphans without deleting"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return deletion_engine.sweep_orphans(db=db, dry_run=dry_run)


@router.post("/retry-file-deletions", summary="Retry pending file deletions")
def retry_file_deletions(db: Session = Depends(get_db)) -> dict[str, Any]:
    retried = deletion_engine.retry_pending_file_deletions(db)
    return {"retried": retried}


@router.get("/storage", response_model=StorageUsageResponse, summary="Storage usage metrics")
def get_storage_usage(db: Session = Depends(get_db)) -> StorageUsageResponse:
    data = project_service.get_storage_usage(db)
    return StorageUsageResponse(
        total_projects=data["total_projects"],
        total_assets=data["total_assets"],
        total_chunks=data["total_chunks"],
        total_files=data["total_files"],
        total_disk_bytes=data["total_disk_bytes"],
        pending_file_deletions=data["pending_file_deletions"],
        projects=data["projects"],
    )
