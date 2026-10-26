from unittest.mock import patch

from app.workers.run import check_and_log_heartbeat


def test_worker_heartbeat_healthy():
    with (
        patch("app.workers.run.check_db_connectivity", return_value=(True, 0.95, None)),
        patch("app.workers.run.check_pgvector_extension", return_value=(True, "0.5.1")),
    ):
        result = check_and_log_heartbeat()
        assert result is True


def test_worker_heartbeat_unhealthy():
    with patch("app.workers.run.check_db_connectivity", return_value=(False, 0.0, "DB Down")):
        result = check_and_log_heartbeat()
        assert result is False


def test_worker_process_empty_queue(db):
    from contextlib import contextmanager

    from app.workers.run import process_single_job

    @contextmanager
    def session_factory():
        yield db

    processed = process_single_job(session_factory=session_factory)
    assert processed is False


def test_worker_process_single_job_success(db):
    from contextlib import contextmanager

    from app.models.asset import ContentAsset
    from app.models.job import Job
    from app.services.job_queue import job_queue
    from app.workers.run import process_single_job

    asset = ContentAsset(kind="web", external_key="http://example.com/worker-test", title="Worker Test Page")
    db.add(asset)
    db.commit()
    asset_id = asset.id

    job_queue.enqueue_job(asset_id=asset_id, stage="text", resource_id=None, db=db)

    @contextmanager
    def session_factory():
        yield db

    processed = process_single_job(session_factory=session_factory)
    assert processed is True

    # Job is now completed (succeeded)
    queued_or_running = (
        db.query(Job)
        .filter(Job.asset_id == asset_id, Job.status.in_(["queued", "running"]))
        .all()
    )
    assert len(queued_or_running) == 0
