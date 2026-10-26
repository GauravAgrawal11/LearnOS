import uuid
from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models.memory import Memory


class MemoryService:
    def add_memory(
        self,
        fact: str,
        project_id: uuid.UUID | None,
        source_query: str | None,
        db: Session,
    ) -> Memory:
        mem = Memory(
            fact=fact.strip(),
            project_id=project_id,
            source_query=source_query,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        db.add(mem)
        db.commit()
        db.refresh(mem)
        return mem

    def list_memories(
        self,
        project_id: uuid.UUID | None,
        db: Session,
        limit: int = 50,
    ) -> list[Memory]:
        stmt = select(Memory)
        if project_id:
            stmt = stmt.where(or_(Memory.project_id == project_id, Memory.project_id.is_(None)))
        stmt = stmt.order_by(Memory.updated_at.desc()).limit(limit)
        return list(db.execute(stmt).scalars().all())

    def search_memories(
        self,
        query: str,
        project_id: uuid.UUID | None,
        db: Session,
        limit: int = 10,
    ) -> list[Memory]:
        q_clean = query.strip()
        if not q_clean:
            return self.list_memories(project_id, db, limit=limit)

        stmt = select(Memory).where(Memory.fact.ilike(f"%{q_clean}%"))
        if project_id:
            stmt = stmt.where(or_(Memory.project_id == project_id, Memory.project_id.is_(None)))
        stmt = stmt.order_by(Memory.updated_at.desc()).limit(limit)
        return list(db.execute(stmt).scalars().all())

    def update_memory(self, memory_id: uuid.UUID, fact: str, db: Session) -> Memory:
        mem = db.get(Memory, memory_id)
        if not mem:
            raise NotFoundError(f"Memory with ID '{memory_id}' not found")
        mem.fact = fact.strip()
        mem.updated_at = datetime.now(UTC)
        db.commit()
        db.refresh(mem)
        return mem

    def delete_memory(self, memory_id: uuid.UUID, db: Session) -> None:
        mem = db.get(Memory, memory_id)
        if not mem:
            raise NotFoundError(f"Memory with ID '{memory_id}' not found")
        db.delete(mem)
        db.commit()


memory_service = MemoryService()
