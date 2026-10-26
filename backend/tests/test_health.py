from unittest.mock import patch

from fastapi.testclient import TestClient


def test_health_ok(client: TestClient):
    with (
        patch("app.api.health.check_db_connectivity", return_value=(True, 1.25, None)),
        patch("app.api.health.check_pgvector_extension", return_value=(True, "0.5.1")),
    ):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["database"]["connected"] is True
        assert data["database"]["pgvector_installed"] is True
        assert data["database"]["pgvector_version"] == "0.5.1"
        assert data["config"]["embedding_dimension"] == 1024


def test_health_degraded_when_pgvector_missing(client: TestClient):
    with (
        patch("app.api.health.check_db_connectivity", return_value=(True, 2.1, None)),
        patch("app.api.health.check_pgvector_extension", return_value=(False, None)),
    ):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "degraded"
        assert data["database"]["connected"] is True
        assert data["database"]["pgvector_installed"] is False


def test_health_unhealthy_when_database_down(client: TestClient):
    with patch("app.api.health.check_db_connectivity", return_value=(False, 0.0, "Connection refused")):
        response = client.get("/health")
        assert response.status_code == 503
        data = response.json()
        assert data["status"] == "unhealthy"
        assert data["database"]["connected"] is False
        assert "Connection refused" in data["database"]["error"]
