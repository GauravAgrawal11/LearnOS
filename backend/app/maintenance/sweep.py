import argparse
import json
import sys

from app.core.config import settings
from app.core.database import SessionLocal, check_db_connectivity
from app.core.logging import get_logger, setup_logging
from app.services.deletion import deletion_engine

setup_logging(app_env=settings.APP_ENV, debug=settings.DEBUG)
logger = get_logger("app.maintenance.sweep")


def main() -> None:
    parser = argparse.ArgumentParser(description="LearnOS Orphan Sweeper")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Report findings without deleting anything",
    )
    args = parser.parse_args()

    is_conn, latency_ms, db_err = check_db_connectivity()
    if not is_conn:
        logger.error("Cannot run orphan sweeper: Database unreachable (%s). Run 'docker compose up -d' first.", db_err)
        sys.exit(1)

    logger.info("Running LearnOS orphan sweeper (dry_run=%s, latency=%.2fms)...", args.dry_run, latency_ms)
    db = SessionLocal()
    try:
        findings = deletion_engine.sweep_orphans(db, dry_run=args.dry_run)
        print(json.dumps(findings, indent=2))
        logger.info(
            "Sweeper completed: %d orphan chunks, %d orphan assets, %d orphan files, %d missing files",
            findings["orphan_chunks"],
            findings["orphan_assets"],
            len(findings["orphan_files"]),
            len(findings["missing_files"]),
        )
    except Exception as exc:
        logger.exception("Orphan sweeper failed: %s", exc)
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
