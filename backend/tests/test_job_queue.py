from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.asset import ContentAsset
from app.models.job import Job
from app.services.job_queue import job_queue


def test_enqueue_job_idempotent(db: Session):
    asset = ContentAsset(kind="youtube", external_key="vid123", title="Video")
    db.add(asset)
    db.commit()

    # Enqueue same asset and stage twice
    job1 = job_queue.enqueue_job(asset_id=asset.id, stage="metadata", resource_id=None, db=db)
    job2 = job_queue.enqueue_job(asset_id=asset.id, stage="metadata", resource_id=None, db=db)

    assert job1.id == job2.id
    all_jobs = db.execute(select(Job).where(Job.asset_id == asset.id)).scalars().all()
    assert len(all_jobs) == 1


def test_claim_and_complete_job(db: Session):
    asset = ContentAsset(kind="file", external_key="hash_abc", title="Document")
    db.add(asset)
    db.commit()

    job = job_queue.enqueue_job(asset_id=asset.id, stage="text", resource_id=None, db=db)

    # Claim next job
    claimed = job_queue.claim_next_job(db)
    assert claimed is not None
    assert claimed.id == job.id
    assert claimed.status == "running"
    assert claimed.attempts == 1
    assert claimed.locked_at is not None

    # Complete job
    job_queue.complete_job(claimed.id, db)
    db_job = db.get(Job, claimed.id)
    assert db_job is not None
    assert db_job.status == "succeeded"


def test_fail_job_retry_and_max_attempts(db: Session):
    asset = ContentAsset(kind="web", external_key="http_abc", title="Page")
    db.add(asset)
    db.commit()

    job_queue.enqueue_job(asset_id=asset.id, stage="text", resource_id=None, db=db, max_attempts=2)

    # Attempt 1 fails
    claimed = job_queue.claim_next_job(db)
    assert claimed is not None
    job_queue.fail_job(claimed.id, "Network glitch", db, backoff_base=1.0)

    db_job = db.get(Job, claimed.id)
    assert db_job is not None
    assert db_job.status == "queued"
    assert db_job.error == "Network glitch"

    # Fast forward run_after so it is eligible immediately
    db_job.run_after = datetime.now(UTC) - timedelta(seconds=1)
    db.commit()

    # Attempt 2 fails (reaches max_attempts=2)
    claimed2 = job_queue.claim_next_job(db)
    assert claimed2 is not None
    assert claimed2.attempts == 2
    job_queue.fail_job(claimed2.id, "Permanent error", db)

    db_job2 = db.get(Job, claimed2.id)
    assert db_job2 is not None
    assert db_job2.status == "failed"
    assert db_job2.error == "Permanent error"


def test_recover_stale_jobs(db: Session):
    asset = ContentAsset(kind="file", external_key="hash_crash", title="Crash Test")
    db.add(asset)
    db.commit()

    job = Job(
        asset_id=asset.id,
        stage="ocr",
        status="running",
        attempts=1,
        max_attempts=3,
        locked_at=datetime.now(UTC) - timedelta(minutes=10),  # Stale lock!
        run_after=datetime.now(UTC),
        created_at=datetime.now(UTC),
    )
    db.add(job)
    db.commit()

    recovered = job_queue.recover_stale_jobs(db, lock_timeout_seconds=300.0)
    assert recovered == 1

    db.refresh(job)
    assert job.status == "queued"
    assert "Recovered from stale lock" in (job.error or "")
