"""Demo data button on the admin page: demo servers only, near-empty database only."""

from fastapi.testclient import TestClient

from app.api import demo_data
from app.core.config import get_settings
from app.main import app

client = TestClient(app)


def test_status_reports_whether_demo_data_can_be_loaded(monkeypatch):
    demo_data.reset_state()
    monkeypatch.setattr(demo_data, "_count", lambda: 12)
    body = client.get("/admin/demo-data").json()
    assert body["complaints"] == 12 and body["state"] == "idle"
    assert body["available"] == (get_settings().app_env.lower() in {"demo", "development"})


def test_refuses_to_wipe_a_full_database(monkeypatch):
    demo_data.reset_state()
    monkeypatch.setattr(demo_data, "_demo_server", lambda: True)
    monkeypatch.setattr(demo_data, "_count", lambda: demo_data.MAX_EXISTING)
    r = client.post("/admin/demo-data/load")
    assert r.status_code == 409
    assert client.get("/admin/demo-data").json()["can_load"] is False


def test_never_on_a_production_server(monkeypatch):
    demo_data.reset_state()
    monkeypatch.setattr(demo_data, "_demo_server", lambda: False)
    monkeypatch.setattr(demo_data, "_count", lambda: 0)
    assert client.post("/admin/demo-data/load").status_code == 404


def test_loads_in_the_background_once(monkeypatch):
    demo_data.reset_state()
    calls = []
    monkeypatch.setattr(demo_data, "_demo_server", lambda: True)
    monkeypatch.setattr(demo_data, "_count", lambda: 3)
    monkeypatch.setattr(demo_data, "_run", lambda actor: calls.append(actor) or demo_data._state.update(
        state="done", summary={"grievances": 1500}))
    r = client.post("/admin/demo-data/load")
    assert r.status_code == 202 and calls
    assert client.get("/admin/demo-data").json()["summary"] == {"grievances": 1500}
    demo_data._state["state"] = "running"
    assert client.post("/admin/demo-data/load").status_code == 409
    demo_data.reset_state()
