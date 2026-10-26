import argparse
import signal
import sys
import time
from typing import Any

from app.core.config import settings
from app.core.database import check_db_connectivity, check_pgvector_extension
from app.core.logging import get_logger, setup_logging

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


def main() -> None:
    parser = argparse.ArgumentParser(description="LearnOS Background Worker")
    parser.add_argument("--once", action="store_true", help="Run a single heartbeat check and exit")
    args = parser.parse_args()

    # Register signal handlers
    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    logger.info("LearnOS worker started. Initializing heartbeat checks...")

    if args.once:
        success = check_and_log_heartbeat()
        sys.exit(0 if success else 1)

    while _running:
        check_and_log_heartbeat()
        # Sleep in small increments to respond quickly to shutdown signals
        sleep_elapsed = 0.0
        interval = settings.WORKER_HEARTBEAT_INTERVAL_SECONDS
        while _running and sleep_elapsed < interval:
            time.sleep(0.5)
            sleep_elapsed += 0.5

    logger.info("LearnOS worker stopped.")


if __name__ == "__main__":
    main()
