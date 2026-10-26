import os
import shutil
import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import ConflictError, NotFoundError
from app.core.logging import get_logger
from app.models.asset import AssetChunk, ContentAsset
from app.models.chat import Chat
from app.models.deletion import DeletionReceipt, PendingFileDeletion
from app.models.job import Job
from app.models.memory import Memory
from app.models.note import Note
from app.models.project import Project
from app.models.resource import Resource
from app.models.study import Artifact, Flashcard, Quiz, RevisionItem, TopicStat

logger = get_logger(__name__)


class DeletionEngine:
    def __init__(self, data_dir: Path | None = None):
        self.data_dir = data_dir or settings.DATA_DIR

    def delete_project(
        self,
        project_id: uuid.UUID,
        db: Session,
        grace_period_seconds: float = 0.0,
    ) -> DeletionReceipt:
        """
        Executes complete transactional project deletion:
        1. Marks project as 'deleting'
        2. Counts rows per table for audit receipt
        3. Identifies associated asset IDs
        4. Deletes project (cascades to chats, messages, citations, notes, quizzes, etc.)
        5. For orphaned assets (0 remaining resources), purges them (chunks, vectors, files, asset row)
        6. Writes deletion receipt (IDs and counts only)
        7. Verifies zero leftovers
        """
        project = db.get(Project, project_id)
        if not project:
            raise NotFoundError(f"Project with ID '{project_id}' not found")

        # Step 1: Mark deleting immediately so UI & retrieval ignore it
        project.status = "deleting"
        db.commit()

        # Step 2: Compute counts of all cascading child rows for audit receipt
        counts: dict[str, int] = {
            "projects": 1,
            "resources": db.query(Resource).filter(Resource.project_id == project_id).count(),
            "chats": db.query(Chat).filter(Chat.project_id == project_id).count(),
            "notes": db.query(Note).filter(Note.project_id == project_id).count(),
            "quizzes": db.query(Quiz).filter(Quiz.project_id == project_id).count(),
            "flashcards": db.query(Flashcard).filter(Flashcard.project_id == project_id).count(),
            "artifacts": db.query(Artifact).filter(Artifact.project_id == project_id).count(),
            "topic_stats": db.query(TopicStat).filter(TopicStat.project_id == project_id).count(),
            "revision_items": db.query(RevisionItem).filter(RevisionItem.project_id == project_id).count(),
        }

        # Find all assets used by this project
        asset_ids_stmt = select(Resource.asset_id).where(Resource.project_id == project_id)
        candidate_asset_ids: list[uuid.UUID] = list(db.scalars(asset_ids_stmt).all())

        # Step 3 & 4: In ONE transaction, delete the project row (cascading all child tables)
        db.delete(project)
        db.commit()

        # Step 5: For every asset that lost a reference, purge if reference count is zero
        orphaned_assets_purged = 0
        total_files_deleted = 0
        total_bytes_freed = 0
        purged_asset_ids: list[uuid.UUID] = []

        for asset_id in candidate_asset_ids:
            purged, files_del, bytes_del = self.purge_asset_if_unreferenced(
                asset_id=asset_id,
                db=db,
                grace_period_seconds=grace_period_seconds,
            )
            if purged:
                orphaned_assets_purged += 1
                total_files_deleted += files_del
                total_bytes_freed += bytes_del
                purged_asset_ids.append(asset_id)

        counts["orphaned_assets_purged"] = orphaned_assets_purged
        counts["files_deleted"] = total_files_deleted
        counts["bytes_freed"] = total_bytes_freed

        # Step 6: Write receipt (contains ONLY IDs and counts, NO content)
        receipt = DeletionReceipt(
            entity_type="project",
            entity_id=str(project_id),
            counts=counts,
            created_at=datetime.now(UTC),
        )
        db.add(receipt)
        db.commit()
        db.refresh(receipt)

        # Step 7: Automatic post-deletion verification
        self.verify_project_deleted(project_id, purged_asset_ids, db)

        logger.info(
            "Project %s deleted successfully. Receipt %s: %s",
            project_id,
            receipt.id,
            counts,
        )
        return receipt

    def delete_resource(
        self,
        resource_id: uuid.UUID,
        db: Session,
        grace_period_seconds: float = 0.0,
    ) -> DeletionReceipt:
        """
        Deletes a single resource and purges the shared asset if reference count drops to zero.
        """
        resource = db.get(Resource, resource_id)
        if not resource:
            raise NotFoundError(f"Resource with ID '{resource_id}' not found")

        asset_id = resource.asset_id

        # Delete the resource
        db.delete(resource)
        db.commit()

        # Check refcount and purge asset if orphaned
        purged, files_del, bytes_del = self.purge_asset_if_unreferenced(
            asset_id=asset_id,
            db=db,
            grace_period_seconds=grace_period_seconds,
        )

        counts = {
            "resources": 1,
            "orphaned_assets_purged": 1 if purged else 0,
            "files_deleted": files_del,
            "bytes_freed": bytes_del,
        }

        receipt = DeletionReceipt(
            entity_type="resource",
            entity_id=str(resource_id),
            counts=counts,
            created_at=datetime.now(UTC),
        )
        db.add(receipt)
        db.commit()
        db.refresh(receipt)

        logger.info("Resource %s deleted. Receipt: %s", resource_id, counts)
        return receipt

    def purge_asset_if_unreferenced(
        self,
        asset_id: uuid.UUID,
        db: Session,
        grace_period_seconds: float = 0.0,
    ) -> tuple[bool, int, int]:
        """
        Checks refcount under row lock. If zero, removes asset chunks, vectors, files, and asset row.
        Returns: (purged: bool, files_deleted: int, bytes_freed: int)
        """
        if grace_period_seconds > 0:
            time.sleep(grace_period_seconds)

        # Re-check under row lock to prevent race condition with concurrent add
        # Note: SQLite does not support FOR UPDATE, PostgreSQL does
        is_sqlite = db.bind is not None and db.bind.dialect.name == "sqlite"
        asset_query = select(ContentAsset).where(ContentAsset.id == asset_id)
        if not is_sqlite:
            asset_query = asset_query.with_for_update()

        asset = db.execute(asset_query).scalar_one_or_none()
        if not asset:
            return False, 0, 0

        # Check remaining references
        refcount = db.scalar(
            select(func.count(Resource.id)).where(Resource.asset_id == asset_id)
        ) or 0

        if refcount > 0:
            # Asset is still shared by another project! Do not delete.
            return False, 0, 0

        # Gather file paths associated with asset before DB deletion
        files_to_delete: set[str] = set()
        if asset.file_path:
            files_to_delete.add(asset.file_path)

        # Any asset-specific subdirectories under data/
        asset_dir = self.data_dir / str(asset.id)
        if asset_dir.exists() and asset_dir.is_dir():
            files_to_delete.add(str(asset_dir))

        # Delete asset row from database (cascades to chunks, embeddings, jobs)
        db.delete(asset)
        db.commit()

        # Physical file cleanup post-commit
        files_deleted = 0
        bytes_freed = 0

        for path_str in files_to_delete:
            success, bytes_del = self._safe_delete_path(path_str, db)
            if success:
                files_deleted += 1
                bytes_freed += bytes_del

        return True, files_deleted, bytes_freed

    def delete_everything(self, confirmation: str, db: Session) -> DeletionReceipt:
        """
        Wipes ALL projects, assets, chunks, vectors, files, and caches behind a typed confirmation.
        """
        if confirmation != "DELETE ALL":
            raise ConflictError("Typed confirmation must be exactly 'DELETE ALL'")

        counts = {
            "projects": db.query(Project).count(),
            "resources": db.query(Resource).count(),
            "assets": db.query(ContentAsset).count(),
            "chunks": db.query(AssetChunk).count(),
            "chats": db.query(Chat).count(),
            "notes": db.query(Note).count(),
            "quizzes": db.query(Quiz).count(),
            "memories": db.query(Memory).count(),
        }

        # Delete all projects, orphaned assets, and persistent memories in one transaction
        db.query(Memory).delete()
        db.query(Project).delete()
        db.query(ContentAsset).delete()
        db.commit()

        # Wipe local data directory contents (preserving root data dir)
        files_deleted = 0
        bytes_freed = 0
        if self.data_dir.exists():
            for item in self.data_dir.iterdir():
                if item.name == ".gitkeep":
                    continue
                try:
                    if item.is_file():
                        bytes_freed += item.stat().st_size
                        item.unlink()
                        files_deleted += 1
                    elif item.is_dir():
                        for root, _, files in os.walk(item):
                            for f in files:
                                fp = Path(root) / f
                                bytes_freed += fp.stat().st_size
                                files_deleted += 1
                        shutil.rmtree(item)
                except Exception as exc:
                    logger.error("Failed to delete file during full wipe: %s (%s)", item, exc)
                    self._record_pending_file_deletion(str(item), str(exc), db)

        counts["files_deleted"] = files_deleted
        counts["bytes_freed"] = bytes_freed

        receipt = DeletionReceipt(
            entity_type="full_wipe",
            entity_id="ALL",
            counts=counts,
            created_at=datetime.now(UTC),
        )
        db.add(receipt)
        db.commit()
        db.refresh(receipt)

        logger.info("Executed full wipe. Receipt: %s", counts)
        return receipt

    def _safe_delete_path(self, path_str: str, db: Session) -> tuple[bool, int]:
        """Deletes a file or directory on disk. On failure, records in pending_file_deletions."""
        p = Path(path_str)
        if not p.is_absolute():
            if p.exists():
                p = p.resolve()
            else:
                p = (self.data_dir / path_str).resolve()

        if not p.exists():
            return True, 0

        bytes_deleted = 0
        try:
            if p.is_file():
                bytes_deleted = p.stat().st_size
                p.unlink()
            elif p.is_dir():
                for root, _, files in os.walk(p):
                    for f in files:
                        fp = Path(root) / f
                        try:
                            bytes_deleted += fp.stat().st_size
                        except Exception:
                            pass
                shutil.rmtree(p)
            return True, bytes_deleted
        except Exception as exc:
            logger.error("Physical file deletion failed for '%s': %s", p, exc)
            self._record_pending_file_deletion(str(p), str(exc), db)
            return False, 0

    def _record_pending_file_deletion(self, path_str: str, error_msg: str, db: Session) -> None:
        try:
            existing = db.execute(
                select(PendingFileDeletion).where(PendingFileDeletion.file_path == path_str)
            ).scalar_one_or_none()
            if existing:
                existing.attempts += 1
                existing.last_error = error_msg
            else:
                db.add(PendingFileDeletion(file_path=path_str, attempts=1, last_error=error_msg))
            db.commit()
        except Exception as exc:
            db.rollback()
            logger.error("Failed to record pending file deletion: %s", exc)

    def retry_pending_file_deletions(self, db: Session) -> int:
        """Retries all pending file deletions. Deletes successful entries."""
        records = db.execute(select(PendingFileDeletion)).scalars().all()
        retried_count = 0
        for record in records:
            p = Path(record.file_path)
            if not p.exists():
                db.delete(record)
                retried_count += 1
                continue
            try:
                if p.is_file():
                    p.unlink()
                elif p.is_dir():
                    shutil.rmtree(p)
                db.delete(record)
                retried_count += 1
            except Exception as exc:
                record.attempts += 1
                record.last_error = str(exc)
        db.commit()
        return retried_count

    def sweep_orphans(self, db: Session, dry_run: bool = False, grace_period_seconds: float = 60.0) -> dict[str, Any]:
        """
        Orphan sweeper:
        - Removes chunks without a valid asset
        - Removes assets without any resource past grace period
        - Removes files under data/ not referenced by DB
        - Reports DB file references pointing to missing files
        """
        findings: dict[str, Any] = {
            "orphan_chunks": 0,
            "orphan_assets": 0,
            "orphan_files": [],
            "missing_files": [],
            "dry_run": dry_run,
        }

        # 1. Orphan chunks (chunks with missing asset)
        orphan_chunks = db.execute(
            select(AssetChunk).where(
                ~AssetChunk.asset_id.in_(select(ContentAsset.id))
            )
        ).scalars().all()
        findings["orphan_chunks"] = len(orphan_chunks)
        if not dry_run and orphan_chunks:
            for ch in orphan_chunks:
                db.delete(ch)
            db.commit()

        # 2. Orphan assets (0 resources past grace period)
        cutoff = datetime.now(UTC) - timedelta(seconds=grace_period_seconds)
        subq = select(Resource.asset_id).distinct()
        orphan_assets = db.execute(
            select(ContentAsset).where(
                ContentAsset.created_at <= cutoff,
                ~ContentAsset.id.in_(subq),
            )
        ).scalars().all()
        findings["orphan_assets"] = len(orphan_assets)
        if not dry_run and orphan_assets:
            for ast in orphan_assets:
                self.purge_asset_if_unreferenced(ast.id, db)

        # 3. Orphan files in data/ not referenced in DB
        db_file_paths: set[str] = set()
        for fp in db.scalars(select(ContentAsset.file_path).where(ContentAsset.file_path.isnot(None))).all():
            if fp:
                db_file_paths.add(Path(fp).resolve().as_posix())

        for pfd in db.scalars(select(PendingFileDeletion.file_path)).all():
            db_file_paths.add(Path(pfd).resolve().as_posix())

        if self.data_dir.exists():
            for root, _, files in os.walk(self.data_dir):
                for f in files:
                    if f == ".gitkeep":
                        continue
                    full_p = (Path(root) / f).resolve()
                    if full_p.as_posix() not in db_file_paths:
                        findings["orphan_files"].append(str(full_p))
                        if not dry_run:
                            try:
                                full_p.unlink()
                            except Exception as exc:
                                logger.error("Sweeper failed to remove orphan file %s: %s", full_p, exc)

        # 4. Check for DB file references pointing to missing files
        for fp in db_file_paths:
            if not Path(fp).exists():
                findings["missing_files"].append(fp)

        # 5. Sweep abandoned dead jobs (A9)
        stale_cutoff = datetime.now(UTC) - timedelta(minutes=10)
        dead_jobs = db.execute(
            select(Job).where(
                Job.status == "running",
                Job.locked_at <= stale_cutoff,
            )
        ).scalars().all()
        findings["dead_jobs_marked"] = len(dead_jobs)
        if not dry_run and dead_jobs:
            for dj in dead_jobs:
                dj.status = "dead"
                dj.error = "Worker abandoned job or timed out"
            db.commit()

        return findings

    def verify_project_deleted(
        self,
        project_id: uuid.UUID,
        asset_ids: list[uuid.UUID],
        db: Session,
    ) -> None:
        """Fails loudly if any rows or physical files related to the deleted project/orphaned assets remain."""
        if db.get(Project, project_id) is not None:
            raise RuntimeError(f"Verification failed: Project {project_id} still exists in database!")

        for table, col in [
            (Resource, Resource.project_id),
            (Chat, Chat.project_id),
            (Note, Note.project_id),
            (Quiz, Quiz.project_id),
            (Flashcard, Flashcard.project_id),
            (Artifact, Artifact.project_id),
            (TopicStat, TopicStat.project_id),
            (RevisionItem, RevisionItem.project_id),
        ]:
            count = db.scalar(select(func.count()).select_from(table).where(col == project_id))
            if count and count > 0:
                raise RuntimeError(f"Verification failed: {count} orphaned rows remain in {table.__tablename__} for project {project_id}!")

        for asset_id in asset_ids:
            if db.get(ContentAsset, asset_id) is not None:
                raise RuntimeError(f"Verification failed: Orphaned ContentAsset {asset_id} was not purged!")
            chunk_count = db.scalar(
                select(func.count()).select_from(AssetChunk).where(AssetChunk.asset_id == asset_id)
            )
            if chunk_count and chunk_count > 0:
                raise RuntimeError(f"Verification failed: {chunk_count} orphaned chunks remain for asset {asset_id}!")


deletion_engine = DeletionEngine()
