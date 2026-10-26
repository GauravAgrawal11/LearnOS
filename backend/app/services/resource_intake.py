import re
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError, ConflictError, NotFoundError
from app.core.intake_utils import (
    compute_file_sha256,
    extract_google_sheet_id,
    extract_youtube_id,
    normalize_web_url,
    verify_file_magic,
)
from app.core.logging import get_logger
from app.core.ssrf import validate_safe_url
from app.models.asset import ContentAsset
from app.models.job import Job
from app.models.project import Project
from app.models.resource import Resource
from app.services.job_queue import job_queue

logger = get_logger(__name__)


class ResourceIntakeService:
    def intake_url(
        self,
        project_id: uuid.UUID,
        url: str,
        url_type: str,
        db: Session,
    ) -> Resource:
        """
        Deduplicating intake for YouTube and Web URLs.
        - YouTube: ("youtube", 11-char video_id)
        - Web: ("web", normalized_url)
        """
        project = db.get(Project, project_id)
        if not project or project.status != "active":
            raise NotFoundError(f"Active project with ID '{project_id}' not found")

        clean_type = url_type.lower().strip()
        file_path: str | None = None

        if clean_type == "youtube":
            video_id = extract_youtube_id(url)
            if not video_id:
                raise AppError(
                    f"Could not extract a valid 11-character YouTube video ID from '{url}'",
                    code="INVALID_YOUTUBE_URL",
                    status_code=400,
                )
            kind = "youtube"
            external_key = video_id
            default_title = f"YouTube Video ({video_id})"
        elif clean_type in ("google_sheet", "sheet") or extract_google_sheet_id(url):
            clean_url = validate_safe_url(url)
            sheet_id = extract_google_sheet_id(clean_url)
            if not sheet_id:
                raise AppError(
                    f"Could not extract a valid Google Sheet ID from '{url}'",
                    code="INVALID_GOOGLE_SHEET_URL",
                    status_code=400,
                )
            from app.core.intake_utils import get_google_sheet_csv_url
            csv_url = get_google_sheet_csv_url(sheet_id)
            validate_safe_url(csv_url)

            # Fetch public Google Sheet CSV via safe HTTP request
            import urllib.request
            req = urllib.request.Request(csv_url, headers={"User-Agent": "LearnOS/1.0 (local personal study assistant)"})
            try:
                with urllib.request.urlopen(req, timeout=15) as resp:
                    csv_bytes = resp.read()
            except Exception as e:
                raise AppError(f"Failed to fetch public Google Sheet CSV: {e}", code="FETCH_FAILED", status_code=400)

            kind = "spreadsheet"
            external_key = f"google_sheet:{sheet_id}"
            default_title = f"Google Sheet ({sheet_id[:8]})"

            sheet_dir = settings.DATA_DIR / "spreadsheets"
            sheet_dir.mkdir(parents=True, exist_ok=True)
            stored_path = sheet_dir / f"{sheet_id}.csv"
            stored_path.write_bytes(csv_bytes)
            file_path = stored_path.relative_to(settings.DATA_DIR).as_posix()

        elif clean_type == "web":
            # SSRF validation before normalizing
            clean_url = validate_safe_url(url)
            normalized = normalize_web_url(clean_url)
            kind = "web"
            external_key = normalized
            default_title = normalized
        else:
            raise AppError(
                f"Unsupported URL type '{url_type}'. Allowed types: 'youtube', 'web', 'google_sheet'",
                code="INVALID_URL_TYPE",
                status_code=400,
            )

        return self._create_or_attach_resource(
            project_id=project_id,
            kind=kind,
            external_key=external_key,
            title=default_title,
            file_path=file_path,
            db=db,
        )

    def intake_upload(
        self,
        project_id: uuid.UUID,
        file_bytes: bytes,
        filename: str,
        db: Session,
    ) -> Resource:
        """
        Deduplicating intake for uploaded PDF or lecture video files.
        - Kind: "file"
        - External Key: sha256_of_bytes
        """
        project = db.get(Project, project_id)
        if not project or project.status != "active":
            raise NotFoundError(f"Active project with ID '{project_id}' not found")

        # 1. Verify file magic bytes and format
        kind, mime_type = verify_file_magic(file_bytes, filename)

        # 2. Compute SHA-256
        sha256_hash = compute_file_sha256(file_bytes)

        # 3. Store file under data/uploads/
        safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", filename)
        upload_dir = settings.DATA_DIR / "uploads"
        upload_dir.mkdir(parents=True, exist_ok=True)
        stored_file_path = upload_dir / f"{sha256_hash}_{safe_name}"

        if not stored_file_path.exists():
            stored_file_path.write_bytes(file_bytes)

        rel_path = stored_file_path.relative_to(settings.DATA_DIR).as_posix()

        return self._create_or_attach_resource(
            project_id=project_id,
            kind=kind,
            external_key=sha256_hash,
            title=filename,
            file_path=rel_path,
            db=db,
        )

    def _create_or_attach_resource(
        self,
        project_id: uuid.UUID,
        kind: str,
        external_key: str,
        title: str,
        file_path: str | None,
        db: Session,
    ) -> Resource:
        # Find or create ContentAsset
        asset = db.execute(
            select(ContentAsset).where(
                ContentAsset.kind == kind,
                ContentAsset.external_key == external_key,
            )
        ).scalar_one_or_none()

        if not asset:
            asset = ContentAsset(
                kind=kind,
                external_key=external_key,
                title=title,
                file_path=file_path,
                metadata_json={},
                metadata_status="pending",
                text_status="pending",
                index_status="pending",
                visual_status="pending",
                created_at=datetime.now(UTC),
            )
            db.add(asset)
            db.commit()
            db.refresh(asset)
            logger.info("Created new ContentAsset %s (%s, %s)", asset.id, kind, external_key)

        # Check unique constraint (project_id, asset_id)
        existing_resource = db.execute(
            select(Resource).where(
                Resource.project_id == project_id,
                Resource.asset_id == asset.id,
            )
        ).scalar_one_or_none()

        if existing_resource:
            raise ConflictError(
                f"Resource '{title}' is already added to this project.",
                details={"resource_id": str(existing_resource.id), "asset_id": str(asset.id)},
            )

        # Determine resource status based on asset
        is_already_ready = (asset.index_status == "ready")
        initial_status = "ready" if is_already_ready else "pending"

        resource = Resource(
            project_id=project_id,
            asset_id=asset.id,
            title=title,
            status=initial_status,
            created_at=datetime.now(UTC),
        )
        db.add(resource)

        # Update project's last_activity_at
        project = db.get(Project, project_id)
        if project:
            project.last_activity_at = datetime.now(UTC)

        db.commit()
        db.refresh(resource)
        logger.info("Added Resource %s to Project %s (Asset: %s)", resource.id, project_id, asset.id)

        # Enqueue pipeline job if asset is not ready
        if not is_already_ready:
            job_queue.enqueue_job(
                asset_id=asset.id,
                stage="metadata" if kind == "youtube" else "text",
                resource_id=resource.id,
                db=db,
            )

        return resource

    def retry_resource(self, resource_id: uuid.UUID, db: Session) -> Resource:
        """Retries processing for a failed resource/asset."""
        resource = db.get(Resource, resource_id)
        if not resource:
            raise NotFoundError(f"Resource with ID '{resource_id}' not found")

        asset = resource.asset
        # Reset error statuses
        asset.error = None
        if asset.text_status == "failed":
            asset.text_status = "pending"
        if asset.index_status == "failed":
            asset.index_status = "pending"
        if asset.metadata_status == "failed":
            asset.metadata_status = "pending"

        resource.status = "pending"
        db.commit()

        # Find and retry failed jobs or enqueue new one
        failed_jobs = db.execute(
            select(Job).where(Job.asset_id == asset.id, Job.status == "failed")
        ).scalars().all()

        if failed_jobs:
            for fj in failed_jobs:
                job_queue.retry_job(fj.id, db)
        else:
            job_queue.enqueue_job(
                asset_id=asset.id,
                stage="metadata" if asset.kind == "youtube" else "text",
                resource_id=resource.id,
                db=db,
            )

        db.refresh(resource)
        return resource


resource_intake = ResourceIntakeService()
