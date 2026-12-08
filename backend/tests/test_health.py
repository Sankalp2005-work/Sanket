from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint_structure():
    """Verify /health returns per-component status for api, database, and redis."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()

    assert "status" in data
    assert "components" in data
    components = data["components"]

    assert components["api"]["status"] == "healthy"
    assert components["database"]["status"] in {
        "healthy",
        "degraded",
        "unhealthy",
        "not_configured",
    }
    assert components["redis"]["status"] in {
        "healthy",
        "unhealthy",
        "not_configured",
    }


def test_liveness_never_touches_the_database(monkeypatch):
    """Render's health checks and keep-alive pings use /health/live; it must not wake Neon."""
    from fastapi.testclient import TestClient

    from app.api import health
    from app.main import app

    def boom():
        raise AssertionError("liveness must not query the database")

    monkeypatch.setattr(health, "check_db_health", boom)
    r = TestClient(app).get("/health/live")
    assert r.status_code == 200 and r.json()["status"] == "alive"
