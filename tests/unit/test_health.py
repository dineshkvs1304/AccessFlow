from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app

client = TestClient(create_app())


def test_health_endpoint_returns_success() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_health_endpoint_returns_service_metadata() -> None:
    response = client.get("/api/v1/health")
    settings = get_settings()

    assert response.json() == {
        "status": "healthy",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
    }


def test_unknown_route_returns_not_found() -> None:
    response = client.get("/api/v1/unknown")

    assert response.status_code == 404
