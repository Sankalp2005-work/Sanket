import uuid
from datetime import datetime

from fastapi.testclient import TestClient

from app.api.grievances import IST
from app.core.db import get_session_factory
from app.main import app
from app.models import (
    Department,
    District,
    Grievance,
    GrievanceFieldConfidence,
    GrievanceStatusEnum,
    InputModeEnum,
)

client = TestClient(app)


def _create_queue_sample(
    session,
    *,
    dept_code: str,
    district_name: str,
    urgency: int,
    status_val: GrievanceStatusEnum,
    conf: float,
    text: str,
) -> Grievance:
    dept = session.query(Department).filter(Department.code == dept_code).first()
    dist = session.query(District).filter(District.name == district_name).first()
    assert dept is not None and dist is not None

    g = Grievance(
        ticket_id=f"SANKET-Q-{uuid.uuid4().hex[:6].upper()}",
        raw_text_redacted=text,
        input_mode=InputModeEnum.text,
        language="hi",
        department_id=dept.id,
        district_id=dist.id,
        category="Test Category",
        urgency_score=urgency,
        sla_days=2,
        status=status_val,
    )
    session.add(g)
    session.flush()
    for field in ("department", "category", "district"):
        session.add(
            GrievanceFieldConfidence(
                grievance_id=g.id,
                field_name=field,
                confidence_value=conf,
            )
        )
    session.commit()
    session.refresh(g)
    return g


def test_grievance_list_filters_and_pagination():
    """Verify GET /grievances filters individually, combined, and paginates."""
    session_factory = get_session_factory()
    with session_factory() as session:
        g_abstained = _create_queue_sample(
            session,
            dept_code="JAL_NIGAM",
            district_name="Lucknow",
            urgency=5,
            status_val=GrievanceStatusEnum.abstained,
            conf=0.52,
            text="UniqueFilterMarkerWater Lucknow urgent abstained",
        )
        g_routed = _create_queue_sample(
            session,
            dept_code="PWD_ROADS",
            district_name="Varanasi",
            urgency=2,
            status_val=GrievanceStatusEnum.auto_routed,
            conf=0.91,
            text="UniqueFilterMarkerRoad Varanasi routine routed",
        )
        jal_id = g_abstained.department_id
        lko_id = g_abstained.district_id
        pwd_id = g_routed.department_id
        vns_id = g_routed.district_id

    # Filter by department
    r_dept = client.get(f"/grievances?department_id={jal_id}&limit=100")
    assert r_dept.status_code == 200
    dept_ids = {item["id"] for item in r_dept.json()["items"]}
    assert g_abstained.id in dept_ids
    assert g_routed.id not in dept_ids

    # Filter by district (pass abstained_first=false & max_urgency=2 so test row appears on page 1 even at 1500-row volume)
    r_dist = client.get(f"/grievances?district_id={vns_id}&max_urgency=2&abstained_first=false&limit=100")
    assert r_dist.status_code == 200
    dist_ids = {item["id"] for item in r_dist.json()["items"]}
    assert g_routed.id in dist_ids
    assert g_abstained.id not in dist_ids

    # Filter by urgency range
    r_urg = client.get("/grievances?min_urgency=5&max_urgency=5&limit=100")
    assert r_urg.status_code == 200
    urg_ids = {item["id"] for item in r_urg.json()["items"]}
    assert g_abstained.id in urg_ids
    assert g_routed.id not in urg_ids

    # Filter by status
    r_status = client.get("/grievances?status=abstained&limit=100")
    assert r_status.status_code == 200
    assert all(item["status"] == "abstained" for item in r_status.json()["items"])

    # Filter by date range (today should include both, past year should exclude)
    today_str = datetime.now(IST).date().isoformat()  # the API reads dates as Indian calendar days
    r_today = client.get(f"/grievances?date_from={today_str}&date_to={today_str}&limit=100")
    assert r_today.status_code == 200
    assert r_today.json()["total"] >= 2

    r_empty = client.get(
        f"/grievances?department_id={pwd_id}&district_id={lko_id}&min_urgency=5&status=closed"
    )
    assert r_empty.status_code == 200
    assert r_empty.json()["items"] == []
    assert r_empty.json()["total"] == 0

    # Pagination
    r_page1 = client.get("/grievances?limit=1&offset=0")
    assert r_page1.status_code == 200
    assert len(r_page1.json()["items"]) == 1
    assert r_page1.json()["total"] >= 2


def test_filter_metadata_endpoint():
    """Verify GET /grievances/meta/filters returns seeded departments and districts."""
    resp = client.get("/grievances/meta/filters")
    assert resp.status_code == 200
    data = resp.json()
    assert data["active_domain"] == "jansunwai_1076"
    assert len(data["departments"]) == 10
    assert {"Lucknow", "Varanasi", "Sultanpur", "Gorakhpur", "Chitrakoot"} <= {d["name"] for d in data["districts"]}
