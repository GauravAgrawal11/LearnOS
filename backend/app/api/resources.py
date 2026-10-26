import asyncio
import json
import uuid

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.errors import AppError, NotFoundError, PayloadTooLargeError
from app.models.asset import AssetChunk
from app.models.job import Job
from app.models.resource import Resource
from app.schemas.project import DeletionReceiptResponse
from app.schemas.resource import (
    AssetLayerStatuses,
    ChunkBoundingBox,
    ChunkLocateResponse,
    ResourceCreateURL,
    ResourceResponse,
    ResourceRetryResponse,
)
from app.services.deletion import deletion_engine
from app.services.resource_intake import resource_intake

router = APIRouter(tags=["Resources"])


def _build_resource_response(res: Resource, db: Session) -> ResourceResponse:
    asset = res.asset
    # Find current active job stage if any
    active_job = db.execute(
        select(Job)
        .where(Job.asset_id == asset.id, Job.status.in_(["running", "queued"]))
        .order_by(Job.run_after.asc())
    ).scalar_one_or_none()

    current_stage = active_job.stage if active_job else ("ready" if asset.index_status == "ready" else None)
    batches_done = active_job.batches_done if active_job else (1 if asset.index_status == "ready" else 0)
    batches_total = active_job.batches_total if active_job else 1

    shared_resources = db.execute(
        select(Resource).where(Resource.asset_id == asset.id)
    ).scalars().all()
    shared_count = len(shared_resources)

    return ResourceResponse(
        id=res.id,
        project_id=res.project_id,
        asset_id=res.asset_id,
        title=res.title,
        kind=asset.kind,
        status=res.status,
        layer_statuses=AssetLayerStatuses(
            metadata_status=asset.metadata_status,
            text_status=asset.text_status,
            index_status=asset.index_status,
            visual_status=asset.visual_status,
        ),
        current_stage=current_stage,
        batches_done=batches_done,
        batches_total=batches_total,
        shared_count=shared_count,
        error=asset.error,
        file_path=asset.file_path,
        created_at=res.created_at,
    )


@router.get(
    "/projects/{project_id}/resources",
    response_model=list[ResourceResponse],
    summary="List all resources in a project",
)
def list_resources(project_id: uuid.UUID, db: Session = Depends(get_db)) -> list[ResourceResponse]:
    resources = (
        db.execute(
            select(Resource).where(Resource.project_id == project_id).order_by(Resource.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [_build_resource_response(r, db) for r in resources]


@router.post(
    "/projects/{project_id}/resources",
    response_model=ResourceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add resource via URL or file upload",
)
async def create_resource(
    project_id: uuid.UUID,
    request: Request,
    url_payload: ResourceCreateURL | None = None,
    file: UploadFile | None = File(None),
    type: str | None = Form(None),
    url: str | None = Form(None),
    db: Session = Depends(get_db),
) -> ResourceResponse:
    content_type = request.headers.get("content-type", "")

    # Multipart form / file upload
    if "multipart/form-data" in content_type:
        if file is not None:
            cl = request.headers.get("content-length")
            if cl and int(cl) > settings.MAX_UPLOAD_SIZE_BYTES:
                max_mb = settings.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)
                raise PayloadTooLargeError(f"Uploaded file exceeds quota limit of {max_mb} MB")

            file_bytes = await file.read()
            if len(file_bytes) > settings.MAX_UPLOAD_SIZE_BYTES:
                max_mb = settings.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)
                raise PayloadTooLargeError(f"Uploaded file exceeds quota limit of {max_mb} MB")

            filename = file.filename or "uploaded_file"
            res = resource_intake.intake_upload(
                project_id=project_id,
                file_bytes=file_bytes,
                filename=filename,
                db=db,
            )
            return _build_resource_response(res, db)
        elif url and type:
            res = resource_intake.intake_url(
                project_id=project_id,
                url=url,
                url_type=type,
                db=db,
            )
            return _build_resource_response(res, db)
        else:
            raise AppError("Multipart request must include either a file or 'url' and 'type' form fields", code="BAD_REQUEST", status_code=400)

    # JSON request body
    if url_payload is not None:
        res = resource_intake.intake_url(
            project_id=project_id,
            url=url_payload.url,
            url_type=url_payload.type,
            db=db,
        )
        return _build_resource_response(res, db)

    # Fallback attempt to parse JSON body directly if url_payload wasn't populated automatically
    body = None
    try:
        body = await request.json()
    except Exception:
        pass

    if body and isinstance(body, dict) and "url" in body and "type" in body:
        res = resource_intake.intake_url(
            project_id=project_id,
            url=body["url"],
            url_type=body["type"],
            db=db,
        )
        return _build_resource_response(res, db)

    raise AppError("Missing resource payload. Provide JSON {url, type} or multipart file.", code="BAD_REQUEST", status_code=400)


@router.get("/resources/{resource_id}", response_model=ResourceResponse, summary="Get resource status and real stage")
def get_resource(resource_id: uuid.UUID, db: Session = Depends(get_db)) -> ResourceResponse:
    res = db.get(Resource, resource_id)
    if not res:
        raise NotFoundError(f"Resource with ID '{resource_id}' not found")
    return _build_resource_response(res, db)


@router.post("/resources/{resource_id}/retry", response_model=ResourceRetryResponse, summary="Retry failed resource processing")
def retry_resource(resource_id: uuid.UUID, db: Session = Depends(get_db)) -> ResourceRetryResponse:
    res = resource_intake.retry_resource(resource_id, db)
    return ResourceRetryResponse(message="Resource processing re-queued successfully", resource_id=res.id)


@router.delete("/resources/{resource_id}", response_model=DeletionReceiptResponse, summary="Delete resource and purge if unreferenced")
def delete_resource(resource_id: uuid.UUID, db: Session = Depends(get_db)) -> DeletionReceiptResponse:
    receipt = deletion_engine.delete_resource(resource_id, db)
    return DeletionReceiptResponse(
        id=receipt.id,
        entity_type=receipt.entity_type,
        entity_id=receipt.entity_id,
        counts=receipt.counts,
        created_at=receipt.created_at,
    )


@router.get("/resources/{resource_id}/progress", summary="Stream resource progress via Server-Sent Events (SSE)")
async def stream_resource_progress(resource_id: uuid.UUID, db: Session = Depends(get_db)):
    res = db.get(Resource, resource_id)
    if not res:
        raise NotFoundError(f"Resource '{resource_id}' not found")

    async def event_generator():
        # Yield progress until ready or failed (or client disconnects)
        for _ in range(60):  # max 60 iterations (e.g. 1 minute timeout)
            res_obj = db.get(Resource, resource_id)
            if not res_obj:
                yield f"data: {json.dumps({'error': 'Resource deleted'})}\n\n"
                break

            asset = res_obj.asset
            active_job = db.execute(
                select(Job).where(Job.asset_id == asset.id, Job.status.in_(["running", "queued"]))
            ).scalar_one_or_none()

            stage_name = active_job.stage if active_job else ("ready" if asset.index_status == "ready" else "pending")
            batches_done = active_job.batches_done if active_job else (1 if asset.index_status == "ready" else 0)
            batches_total = active_job.batches_total if active_job else 1

            progress_data = {
                "resource_id": str(resource_id),
                "status": res_obj.status,
                "stage": stage_name,
                "batches_done": batches_done,
                "batches_total": batches_total,
                "metadata_status": asset.metadata_status,
                "text_status": asset.text_status,
                "index_status": asset.index_status,
                "visual_status": asset.visual_status,
                "error": asset.error,
            }
            yield f"data: {json.dumps(progress_data)}\n\n"

            if res_obj.status in ("ready", "failed"):
                break
            await asyncio.sleep(1.0)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get(
    "/projects/{project_id}/resources/{resource_id}/chunks/{chunk_index}/locate",
    response_model=ChunkLocateResponse,
    summary="Get precise page and bounding boxes for a cited chunk",
)
def locate_chunk(
    project_id: uuid.UUID,
    resource_id: uuid.UUID,
    chunk_index: int,
    db: Session = Depends(get_db),
) -> ChunkLocateResponse:
    res = db.get(Resource, resource_id)
    if not res or res.project_id != project_id:
        raise NotFoundError(f"Resource '{resource_id}' not found in project '{project_id}'")

    chunk = db.execute(
        select(AssetChunk).where(
            AssetChunk.asset_id == res.asset_id,
            AssetChunk.chunk_index == chunk_index,
        )
    ).scalar_one_or_none()

    if not chunk:
        raise NotFoundError(f"Chunk with index {chunk_index} not found for resource '{resource_id}'")

    meta = chunk.metadata_json or {}
    raw_boxes = meta.get("layout_boxes", [])
    boxes = [
        ChunkBoundingBox(
            x0=float(b.get("x0", 72.0)),
            y0=float(b.get("y0", 72.0)),
            x1=float(b.get("x1", 300.0)),
            y1=float(b.get("y1", 90.0)),
        )
        for b in raw_boxes
        if isinstance(b, dict) and "x0" in b
    ]

    approximate = meta.get("approximate", len(boxes) == 0)
    if not boxes:
        boxes = [ChunkBoundingBox(x0=72.0, y0=140.0, x1=540.0, y1=240.0)]
        approximate = True

    return ChunkLocateResponse(
        chunk_index=chunk.chunk_index,
        page=chunk.page_number or meta.get("page_number") or 1,
        boxes=boxes,
        approximate=approximate,
        citation_label=meta.get("citation_label"),
    )
