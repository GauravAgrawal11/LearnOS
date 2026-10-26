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
