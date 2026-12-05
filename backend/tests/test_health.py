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
