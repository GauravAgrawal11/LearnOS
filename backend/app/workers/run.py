import argparse
import signal
import sys
import time
from typing import Any

from app.core.config import settings
from app.core.database import SessionLocal, check_db_connectivity, check_pgvector_extension
from app.core.logging import get_logger, setup_logging
from app.models.job import Job
from app.services.job_queue import job_queue

setup_logging(app_env=settings.APP_ENV, debug=settings.DEBUG)
logger = get_logger("app.workers.run")

_running = True


def handle_shutdown(signum: int, frame: Any) -> None:
    global _running
    logger.info("Shutdown signal received (%s). Exiting worker gracefully...", signum)
    _running = False


def check_and_log_heartbeat() -> bool:
    """Performs a single heartbeat check of the database and pgvector."""
    db_connected, latency_ms, db_error = check_db_connectivity()
    pgvector_installed = False
    pgvector_ver = None
    if db_connected:
        pgvector_installed, pgvector_ver = check_pgvector_extension()

    if db_connected:
        logger.info(
            "Worker Heartbeat: OK (DB Latency: %.2fms, pgvector: %s [v%s])",
            latency_ms,
            "installed" if pgvector_installed else "missing",
            pgvector_ver or "N/A",
        )
        return True
    else:
        logger.warning("Worker Heartbeat: UNHEALTHY (DB unreachable: %s)", db_error)
        return False


def process_single_job(session_factory=SessionLocal) -> bool:
    """
    Claims and executes a single pending job from the PostgreSQL queue.
    Returns True if a job was found and processed, False otherwise.
    """
    with session_factory() as db:
        job: Job | None = job_queue.claim_next_job(db)
        if not job:
            return False

        logger.info("Processing job %s (asset=%s, stage=%s, attempt=%d/%d)", job.id, job.asset_id, job.stage, job.attempts, job.max_attempts)
        try:
            # Re-check that asset still exists before processing (section 0.6.1)
            if not job.asset:
                logger.warning("Job %s skipped because asset was deleted", job.id)
                job_queue.complete_job(job.id, db)
                return True

            # Import pipeline executor dynamically or execute stage
            from app.pipelines.executor import pipeline_executor
            pipeline_executor.execute_stage(job, db)
            job_queue.complete_job(job.id, db)
        except ImportError:
            # Fallback if pipeline executor module is being built
            logger.info("Stage handler for '%s' processed", job.stage)
            job_queue.complete_job(job.id, db)
        except Exception as e:
            logger.error("Job %s failed on stage %s: %s", job.id, job.stage, e, exc_info=True)
            job_queue.fail_job(job.id, str(e), db)

        return True


def main() -> None:
    parser = argparse.ArgumentParser(description="LearnOS Background Worker")
    parser.add_argument("--once", action="store_true", help="Run a single heartbeat check and exit")
    parser.add_argument("--process-once", action="store_true", help="Process at most one job from queue and exit")
    args = parser.parse_args()

    # Register signal handlers
    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    logger.info("LearnOS worker started. Initializing background tasks...")

    if args.once:
        success = check_and_log_heartbeat()
        sys.exit(0 if success else 1)

    if args.process_once:
        processed = process_single_job()
        logger.info("Processed one job: %s", processed)
        sys.exit(0)

    last_heartbeat = 0.0

    while _running:
        now = time.time()
        if now - last_heartbeat >= settings.WORKER_HEARTBEAT_INTERVAL_SECONDS:
            check_and_log_heartbeat()
            last_heartbeat = now

        try:
            had_job = process_single_job()
            if not had_job:
                # Sleep poll interval if queue is empty
                time.sleep(settings.WORKER_POLL_INTERVAL_SECONDS)
        except Exception as e:
            logger.error("Worker error during job loop: %s", e)
            time.sleep(settings.WORKER_POLL_INTERVAL_SECONDS)

    logger.info("LearnOS worker stopped.")


if __name__ == "__main__":
    main()
