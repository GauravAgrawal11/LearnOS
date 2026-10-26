from fastapi.testclient import TestClient

from app.core.errors import AppError
from app.main import app


def test_404_error_envelope(client: TestClient):
    response = client.get("/non-existent-endpoint")
    assert response.status_code == 404
    data = response.json()
    assert "error" in data
    assert data["error"]["code"] == "NOT_FOUND"
    assert "message" in data["error"]


def test_app_error_envelope(client: TestClient):
    @app.get("/test-custom-error")
    def trigger_error():
        raise AppError(message="Custom failure occurred", code="CUSTOM_CODE", status_code=400)

    response = client.get("/test-custom-error")
    assert response.status_code == 400
    data = response.json()
    assert "error" in data
    assert data["error"]["code"] == "CUSTOM_CODE"
    assert data["error"]["message"] == "Custom failure occurred"
