import os
import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import NotFoundError
from app.models.asset import AssetChunk, ContentAsset
from app.models.deletion import DeletionReceipt, PendingFileDeletion
from app.models.project import Project
from app.models.resource import Resource
from app.repositories.project import ProjectRepository
from app.schemas.project import ProjectCreate, ProjectResponse, ProjectUpdate
from app.services.deletion import deletion_engine


class ProjectService:
    def __init__(self, repo: ProjectRepository | None = None):
        self.repo = repo or ProjectRepository()

    def list_projects(self, db: Session) -> list[ProjectResponse]:
        items = self.repo.list_active(db)
        return [
            ProjectResponse(
                id=proj.id,
                name=proj.name,
                description=proj.description,
                status=proj.status,
                resource_count=res_count,
                created_at=proj.created_at,
                updated_at=proj.updated_at,
                last_activity_at=proj.last_activity_at,
            )
            for proj, res_count in items
        ]

    def get_project(self, project_id: uuid.UUID, db: Session) -> ProjectResponse:
        result = self.repo.get_by_id(project_id, db)
        if not result:
            raise NotFoundError(f"Project with ID '{project_id}' not found")
        proj, res_count = result
        return ProjectResponse(
            id=proj.id,
            name=proj.name,
            description=proj.description,
            status=proj.status,
            resource_count=res_count,
            created_at=proj.created_at,
            updated_at=proj.updated_at,
            last_activity_at=proj.last_activity_at,
        )

    def create_project(self, data: ProjectCreate, db: Session) -> ProjectResponse:
        proj = self.repo.create(name=data.name, description=data.description, db=db)
        return ProjectResponse(
            id=proj.id,
            name=proj.name,
            description=proj.description,
            status=proj.status,
            resource_count=0,
            created_at=proj.created_at,
            updated_at=proj.updated_at,
            last_activity_at=proj.last_activity_at,
        )

    def update_project(self, project_id: uuid.UUID, data: ProjectUpdate, db: Session) -> ProjectResponse:
        proj = self.repo.get_any_status_by_id(project_id, db)
        if not proj or proj.status != "active":
            raise NotFoundError(f"Project with ID '{project_id}' not found")

        updated = self.repo.update(
            project=proj,
            name=data.name,
            description=data.description,
            db=db,
        )
        res_count = db.scalar(
            select(func.count(Resource.id)).where(Resource.project_id == project_id)
        ) or 0

        return ProjectResponse(
            id=updated.id,
            name=updated.name,
            description=updated.description,
            status=updated.status,
            resource_count=res_count,
            created_at=updated.created_at,
            updated_at=updated.updated_at,
            last_activity_at=updated.last_activity_at,
        )

    def delete_project(self, project_id: uuid.UUID, db: Session) -> DeletionReceipt:
        return deletion_engine.delete_project(project_id, db)

    def delete_everything(self, confirmation: str, db: Session) -> DeletionReceipt:
        return deletion_engine.delete_everything(confirmation, db)

    def get_storage_usage(self, db: Session) -> dict[str, Any]:
        total_projects = db.scalar(select(func.count(Project.id)).where(Project.status == "active")) or 0
        total_assets = db.scalar(select(func.count(ContentAsset.id))) or 0
        total_chunks = db.scalar(select(func.count(AssetChunk.id))) or 0
        pending_deletions = db.scalar(select(func.count(PendingFileDeletion.id))) or 0

        total_files = 0
        total_disk_bytes = 0
        if settings.DATA_DIR.exists():
            for root, _, files in os.walk(settings.DATA_DIR):
                for f in files:
                    if f == ".gitkeep":
                        continue
                    fp = os.path.join(root, f)
                    try:
                        total_disk_bytes += os.path.getsize(fp)
                        total_files += 1
                    except Exception:
                        pass

        # Per-project resource and usage counts
        projects_data = []
        for proj, res_count in self.repo.list_active(db):
            projects_data.append({
                "id": str(proj.id),
                "name": proj.name,
                "resource_count": res_count,
                "last_activity_at": proj.last_activity_at.isoformat(),
            })

        return {
            "total_projects": total_projects,
            "total_assets": total_assets,
            "total_chunks": total_chunks,
            "total_files": total_files,
            "total_disk_bytes": total_disk_bytes,
            "pending_file_deletions": pending_deletions,
            "projects": projects_data,
        }


project_service = ProjectService()
