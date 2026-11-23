from fastapi.testclient import TestClient

from app.api import health
from app.main import create_app


def test_liveness_does_not_require_dependencies() -> None:
    with TestClient(create_app(event_runtime_enabled=False)) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "restaurant-api",
        "healthy": True,
    }


def test_readiness_checks_database_and_redis(monkeypatch) -> None:
    monkeypatch.setattr(health, "_check_database", lambda: None)
    monkeypatch.setattr(health, "_check_redis", lambda: None)

    with TestClient(create_app(event_runtime_enabled=False)) as client:
        response = client.get("/api/v1/ready")

    assert response.status_code == 200
    assert response.json()["checks"] == {"database": True, "redis": True}


def test_readiness_rejects_traffic_when_a_dependency_is_unavailable(monkeypatch) -> None:
    def unavailable() -> None:
        raise ConnectionError("not reachable")

    monkeypatch.setattr(health, "_check_database", lambda: None)
    monkeypatch.setattr(health, "_check_redis", unavailable)

    with TestClient(create_app(event_runtime_enabled=False)) as client:
        response = client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "service": "restaurant-api",
        "checks": {"database": True, "redis": False},
    }


def test_production_cors_uses_only_configured_origins(monkeypatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://app.example.com")

    with TestClient(create_app(event_runtime_enabled=False)) as client:
        allowed = client.get(
            "/api/v1/health",
            headers={"Origin": "https://app.example.com"},
        )
        denied = client.get(
            "/api/v1/health",
            headers={"Origin": "https://untrusted.example"},
        )

    assert allowed.headers["access-control-allow-origin"] == "https://app.example.com"
    assert "access-control-allow-origin" not in denied.headers
