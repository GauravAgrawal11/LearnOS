import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.job import Job

logger = get_logger(__name__)


class JobQueueService:
    def enqueue_job(
        self,
        asset_id: uuid.UUID,
        stage: str,
        resource_id: uuid.UUID | None,
        db: Session,
        max_attempts: int = 3,
    ) -> Job:
        """
        Idempotently enqueues a job for an asset and stage.
        If an active job (queued or running) already exists, attaches to it instead of starting another.
        """
        existing = db.execute(
            select(Job).where(
                Job.asset_id == asset_id,
                Job.stage == stage,
                Job.status.in_(["queued", "running"]),
            )
        ).scalar_one_or_none()

        if existing:
            logger.info("Job already exists for asset %s stage %s (status=%s). Reusing job %s.", asset_id, stage, existing.status, existing.id)
            return existing

        job = Job(
            asset_id=asset_id,
            resource_id=resource_id,
            stage=stage,
            status="queued",
            attempts=0,
            max_attempts=max_attempts,
            run_after=datetime.now(UTC),
            created_at=datetime.now(UTC),
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        logger.info("Enqueued new job %s for asset %s (stage=%s)", job.id, asset_id, stage)
        return job

    def recover_stale_jobs(self, db: Session, lock_timeout_seconds: float = 300.0) -> int:
        """
        Crash recovery: Re-queues jobs whose lock is stale (locked_at > timeout ago).
        """
        stale_cutoff = datetime.now(UTC) - timedelta(seconds=lock_timeout_seconds)
        stale_jobs = db.execute(
            select(Job).where(
                Job.status == "running",
                Job.locked_at <= stale_cutoff,
            )
        ).scalars().all()

        recovered_count = 0
        for job in stale_jobs:
            if job.attempts < job.max_attempts:
                job.status = "queued"
                job.run_after = datetime.now(UTC)
                job.locked_at = None
                job.error = f"Recovered from stale lock (last locked at {job.locked_at})"
                recovered_count += 1
            else:
                job.status = "failed"
                job.error = "Job timed out and exceeded maximum retry attempts"
        if recovered_count:
            db.commit()
            logger.warning("Recovered %d stale jobs", recovered_count)
        return recovered_count

    def claim_next_job(self, db: Session, lock_timeout_seconds: float = 300.0) -> Job | None:
        """
        Claims the next pending job using SKIP LOCKED.
        """
        # Run crash recovery first
        self.recover_stale_jobs(db, lock_timeout_seconds)

        now = datetime.now(UTC)
        is_sqlite = db.bind is not None and db.bind.dialect.name == "sqlite"

        query = (
            select(Job)
            .where(
                Job.status == "queued",
                Job.run_after <= now,
            )
            .order_by(Job.run_after.asc())
            .limit(1)
        )

        if not is_sqlite:
            # PostgreSQL FOR UPDATE SKIP LOCKED
            query = query.with_for_update(skip_locked=True)

        job = db.execute(query).scalar_one_or_none()
        if not job:
            return None

        job.status = "running"
        job.attempts += 1
        job.locked_at = now
        db.commit()
        db.refresh(job)
        logger.debug("Claimed job %s (asset: %s, stage: %s, attempt: %d/%d)", job.id, job.asset_id, job.stage, job.attempts, job.max_attempts)
        return job

    def complete_job(self, job_id: uuid.UUID, db: Session) -> None:
        """Marks a job as succeeded."""
        job = db.get(Job, job_id)
        if job:
            job.status = "succeeded"
            job.locked_at = None
            db.commit()
            logger.info("Job %s succeeded", job_id)

    def fail_job(self, job_id: uuid.UUID, error_message: str, db: Session, backoff_base: float = 5.0) -> None:
        """Fails a job or schedules a retry with exponential backoff."""
        job = db.get(Job, job_id)
        if not job:
            return

        job.error = error_message
        job.locked_at = None

        if job.attempts >= job.max_attempts:
            job.status = "failed"
            logger.error("Job %s permanently failed after %d attempts: %s", job_id, job.attempts, error_message)
        else:
            job.status = "queued"
            delay = backoff_base * (2 ** (job.attempts - 1))
            job.run_after = datetime.now(UTC) + timedelta(seconds=delay)
            logger.warning("Job %s failed attempt %d/%d. Retrying in %.1fs: %s", job_id, job.attempts, job.max_attempts, delay, error_message)

        db.commit()

    def retry_job(self, job_id: uuid.UUID, db: Session) -> Job:
        """Resets a job to queued state for manual retry."""
        job = db.get(Job, job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")

        job.status = "queued"
        job.attempts = 0
        job.error = None
        job.run_after = datetime.now(UTC)
        job.locked_at = None
        db.commit()
        db.refresh(job)
        logger.info("Job %s manually reset to queued", job_id)
        return job


job_queue = JobQueueService()
