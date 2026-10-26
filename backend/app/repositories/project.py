import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.resource import Resource


class ProjectRepository:
    def list_active(self, db: Session) -> list[tuple[Project, int]]:
        stmt = (
            select(Project, func.count(Resource.id).label("resource_count"))
            .outerjoin(Resource, Resource.project_id == Project.id)
            .where(Project.status == "active")
            .group_by(Project.id)
            .order_by(Project.last_activity_at.desc())
        )
        results = db.execute(stmt).all()
        return [(row[0], row[1]) for row in results]

    def get_by_id(self, project_id: uuid.UUID, db: Session) -> tuple[Project, int] | None:
        stmt = (
            select(Project, func.count(Resource.id).label("resource_count"))
            .outerjoin(Resource, Resource.project_id == Project.id)
            .where(Project.id == project_id, Project.status == "active")
            .group_by(Project.id)
        )
        row = db.execute(stmt).first()
        if row:
            return row[0], row[1]
        return None

    def get_any_status_by_id(self, project_id: uuid.UUID, db: Session) -> Project | None:
        return db.get(Project, project_id)

    def create(self, name: str, description: str | None, db: Session) -> Project:
        now = datetime.now(UTC)
        project = Project(
            name=name,
            description=description,
            status="active",
            created_at=now,
            updated_at=now,
            last_activity_at=now,
        )
        db.add(project)
        db.commit()
        db.refresh(project)
        return project

    def update(
        self,
        project: Project,
        name: str | None,
        description: str | None,
        db: Session,
    ) -> Project:
        now = datetime.now(UTC)
        if name is not None:
            project.name = name
        if description is not None:
            project.description = description
        project.updated_at = now
        project.last_activity_at = now
        db.commit()
        db.refresh(project)
        return project

    def mark_deleting(self, project: Project, db: Session) -> Project:
        project.status = "deleting"
        project.updated_at = datetime.now(UTC)
        db.commit()
        db.refresh(project)
        return project
