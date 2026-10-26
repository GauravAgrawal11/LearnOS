import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import NotFoundError
from app.models.project import Project
from app.schemas.retrieval import RetrievalQuery, RetrievalResponse, RetrievedChunkResponse
from app.services.retrieval import retrieval_service

router = APIRouter(tags=["Retrieval"])


@router.post(
    "/projects/{project_id}/search",
    response_model=RetrievalResponse,
    summary="Project-scoped semantic vector search across indexed resources",
)
def search_project_resources(
    project_id: uuid.UUID,
    payload: RetrievalQuery,
    db: Session = Depends(get_db),
) -> RetrievalResponse:
    project = db.get(Project, project_id)
    if not project or project.status != "active":
        raise NotFoundError(f"Active project with ID '{project_id}' not found")

    chunks = retrieval_service.retrieve(
        project_id=project_id,
        query=payload.query,
        db=db,
        top_k=payload.top_k,
        resource_ids=payload.resource_ids,
        min_score=payload.min_score,
        hybrid=payload.hybrid,
    )

    return RetrievalResponse(
        project_id=project_id,
        query=payload.query,
        results_count=len(chunks),
        chunks=[
            RetrievedChunkResponse(
                chunk_id=c.chunk_id,
                asset_id=c.asset_id,
                resource_id=c.resource_id,
                resource_title=c.resource_title,
                modality=c.modality,
                content=c.content,
                metadata_json=c.metadata_json,
                citation_label=c.citation_label,
                score=c.score,
            )
            for c in chunks
        ],
    )
