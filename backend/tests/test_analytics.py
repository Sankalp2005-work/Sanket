import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.db import get_session_factory
from app.main import app
from app.models import (
    Department,
    District,
    Grievance,
    GrievanceStatusEnum,
    InputModeEnum,
)
from app.services.spike_detector import detect_spikes

client = TestClient(app)


def test_heatmap_trends_and_backlog_exclude_closed():
    """Verify heatmap counts, top-5 category ranking, and backlog exclusion of closed tickets."""
    session_factory = get_session_factory()
    with session_factory() as session:
        jal = session.query(Department).filter(Department.code == "JAL_NIGAM").first()
        lko = session.query(District).filter(District.name == "Lucknow").first()
        assert jal is not None and lko is not None

        closed_g = Grievance(
            ticket_id=f"SANKET-CLS-{uuid.uuid4().hex[:6].upper()}",
            raw_text_redacted="Closed test ticket",
            input_mode=InputModeEnum.text,
            language="hi",
            department_id=jal.id,
            district_id=lko.id,
            category="ClosedTestCategory",
            urgency_score=1,
            sla_days=5,
            status=GrievanceStatusEnum.closed,
        )
        session.add(closed_g)
        session.commit()

        open_jal_before = (
            session.query(Grievance)
            .filter(
                Grievance.department_id == jal.id,
                Grievance.status != GrievanceStatusEnum.closed,
            )
            .count()
        )

    r_map = client.get("/districts/heatmap")
    assert r_map.status_code == 200
    map_data = r_map.json()
    # The 5 MVP districts are always present; the demo seed may add all 75 UP districts.
    assert {"Lucknow", "Varanasi", "Sultanpur", "Gorakhpur", "Chitrakoot"} <= {d["district_name"] for d in map_data["districts"]}
    assert map_data["geojson"]["type"] == "FeatureCollection"
    lko_item = next(d for d in map_data["districts"] if d["district_name"] == "Lucknow")
    assert lko_item["total_count"] >= 16

    r_trends = client.get("/analytics/trends?days=7&limit=5")
    assert r_trends.status_code == 200
    trends = r_trends.json()
    assert len(trends) <= 5
    if len(trends) >= 2:
        assert trends[0]["count"] >= trends[1]["count"]

    r_backlog = client.get("/analytics/backlog")
    assert r_backlog.status_code == 200
    backlog = r_backlog.json()
    assert len(backlog) == 10
    jal_backlog = next(b for b in backlog if b["department_code"] == "JAL_NIGAM")
    assert jal_backlog["open_total"] == open_jal_before
    # Every open status is counted somewhere, so the stacked chart adds up to the total.
    parts = ("auto_routed_count", "abstained_count", "overridden_count", "pending_count",
             "resolved_count", "reopened_count")
    for row in backlog:
        assert sum(row[p] for p in parts) == row["open_total"], row["department_code"]


def test_spike_detection_fires_above_threshold_and_quiet_below(tmp_path: Path):
    """Verify spike detector fires when count >= threshold and stays silent when < threshold."""
    high_threshold_cfg = tmp_path / "high_spike.yaml"
    high_threshold_cfg.write_text(
        "spike_detection:\n  window_hours: 48\n  min_count: 9999\n",
        encoding="utf-8",
    )
    low_threshold_cfg = tmp_path / "low_spike.yaml"
    low_threshold_cfg.write_text(
        "spike_detection:\n  window_hours: 48\n  min_count: 10\n",
        encoding="utf-8",
    )

    session_factory = get_session_factory()
    with session_factory() as session:
        no_spikes = detect_spikes(session, config_path=high_threshold_cfg)
        assert no_spikes == []

        active_spikes = detect_spikes(session, config_path=low_threshold_cfg)
        assert len(active_spikes) >= 1
        lko_spike = next(
            (s for s in active_spikes if s.district_name == "Lucknow"), None
        )
        assert lko_spike is not None
        assert lko_spike.complaint_count >= 16

    # Also confirm live endpoint responds with seeded Ward 12 spike
    r_spikes = client.get("/analytics/spikes")
    assert r_spikes.status_code == 200
    assert len(r_spikes.json()) >= 1
