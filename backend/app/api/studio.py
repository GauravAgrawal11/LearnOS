import uuid
from typing import Any

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import NotFoundError
from app.schemas.studio import (
    StudioItemUpdate,
    StudioJobResponse,
    StudioPlannedResponse,
)
from app.services.studio import studio_service

router = APIRouter(prefix="/projects/{project_id}/studio", tags=["Studio Artifacts"])


@router.post(
    "/{kind}",
    response_model=StudioJobResponse | StudioPlannedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Generate or trigger a Studio artifact background job (A7)",
)
def generate_studio_artifact(
    project_id: uuid.UUID,
    kind: str,
    response: Response,
    db: Session = Depends(get_db),
) -> Any:
    kind_lower = kind.lower().strip()
    if studio_service.is_planned(kind_lower):
        response.status_code = status.HTTP_200_OK
        return StudioPlannedResponse(kind=kind_lower)

    artifact = studio_service.generate_studio_artifact(project_id, kind_lower, db)
    return StudioJobResponse(
        id=str(artifact.id),
        project_id=artifact.project_id,
        kind=artifact.kind,
        status="succeeded" if artifact.status == "succeeded" else "running",
        batches_done=artifact.batches_done,
        batches_total=artifact.batches_total,
        error=artifact.error,
        data=artifact.content,
        created_at=artifact.created_at,
    )


@router.get(
    "/{kind}",
    response_model=StudioJobResponse | StudioPlannedResponse,
    summary="Get latest Studio artifact or progress for kind (A7)",
)
def get_latest_studio_artifact(
    project_id: uuid.UUID,
    kind: str,
    db: Session = Depends(get_db),
) -> Any:
    kind_lower = kind.lower().strip()
    if studio_service.is_planned(kind_lower):
        return StudioPlannedResponse(kind=kind_lower)

    artifact = studio_service.get_latest_artifact(project_id, kind_lower, db)
    if not artifact:
        raise NotFoundError(f"No artifact found for kind '{kind_lower}' in project '{project_id}'")

    return StudioJobResponse(
        id=str(artifact.id),
        project_id=artifact.project_id,
        kind=artifact.kind,
        status="succeeded" if artifact.status == "succeeded" else "running",
        batches_done=artifact.batches_done,
        batches_total=artifact.batches_total,
        error=artifact.error,
        data=artifact.content,
        created_at=artifact.created_at,
    )


@router.patch(
    "/{kind}/items/{item_id}",
    response_model=StudioJobResponse,
    summary="Edit a single node, flashcard, or question in-place (A7)",
)
def update_studio_item(
    project_id: uuid.UUID,
    kind: str,
    item_id: str,
    payload: StudioItemUpdate,
    db: Session = Depends(get_db),
) -> StudioJobResponse:
    artifact = studio_service.update_item(
        project_id=project_id,
        kind=kind.lower().strip(),
        item_id=item_id,
        patch_data=payload.model_dump(exclude_unset=True),
        db=db,
    )
    return StudioJobResponse(
        id=str(artifact.id),
        project_id=artifact.project_id,
        kind=artifact.kind,
        status="succeeded",
        batches_done=artifact.batches_done,
        batches_total=artifact.batches_total,
        error=artifact.error,
        data=artifact.content,
        created_at=artifact.created_at,
    )


@router.delete(
    "/{kind}/items/{item_id}",
    response_model=StudioJobResponse,
    summary="Delete a single node, flashcard, or question (A7)",
)
def delete_studio_item(
    project_id: uuid.UUID,
    kind: str,
    item_id: str,
    db: Session = Depends(get_db),
) -> StudioJobResponse:
    artifact = studio_service.delete_item(
        project_id=project_id,
        kind=kind.lower().strip(),
        item_id=item_id,
        db=db,
    )
    return StudioJobResponse(
        id=str(artifact.id),
        project_id=artifact.project_id,
        kind=artifact.kind,
        status="succeeded",
        batches_done=artifact.batches_done,
        batches_total=artifact.batches_total,
        error=artifact.error,
        data=artifact.content,
        created_at=artifact.created_at,
    )
