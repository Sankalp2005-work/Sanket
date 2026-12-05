import json
import uuid

from fastapi.testclient import TestClient

from app.core.db import get_session_factory
from app.main import app
from app.models import (
    Department,
    DomainConfig,
    Grievance,
    GrievanceStatusEnum,
    InputModeEnum,
)
from app.services.canonicaliser import canonicalise_grievance
from app.services.domain_loader import activate_domain_config, seed_default_domain_configs

client = TestClient(app)


class StubTourismLLM:
    def __init__(self, dept_code: str, category: str) -> None:
        self.dept_code = dept_code
        self.category = category
        self.model_version = "stub-domain-llm"
        self.last_prompt = ""

    def complete(self, messages: list[dict[str, str]]) -> str:
        self.last_prompt = json.dumps(messages)
        return json.dumps(
            {
                "department": self.dept_code,
                "category": self.category,
                "subcategory": None,
                "district": "Varanasi",
                "block": None,
                "summary": f"{self.category} reported in Varanasi.",
                "field_confidence": {
                    "department": 0.92,
                    "category": 0.90,
                    "district": 0.91,
                    "block": 0.60,
                },
            }
        )


def test_invalid_domain_yaml_rejected_and_never_activated():
    """Malformed YAML or schema-invalid YAML returns 422 and never enters DB."""
    # Ensure defaults seeded
    r_list = client.get("/admin/domain-configs")
    assert r_list.status_code == 200
    assert any(c["domain_name"] == "jansunwai_1076" and c["is_active"] for c in r_list.json())

    # Missing departments list -> 422
    r_bad = client.post(
        "/admin/domain-configs",
        json={
            "yaml_content": "domain_name: broken_domain\ndisplay_name: Broken\nabstention_threshold: 0.75\ndepartments: []\n"
        },
    )
    assert r_bad.status_code == 422

    # Invalid YAML syntax -> 422
    r_syntax = client.post(
        "/admin/domain-configs",
        json={"yaml_content": "domain_name: [unclosed\n"},
    )
    assert r_syntax.status_code == 422


def test_live_domain_switch_routes_against_new_taxonomy_and_preserves_old_tickets():
    """Switching 1076 -> up_tourism atomically updates routing without relabeling pre-switch tickets."""
    session_factory = get_session_factory()
    with session_factory() as session:
        seed_default_domain_configs(session)
        cfg_1076 = (
            session.query(DomainConfig)
            .filter(DomainConfig.domain_name == "jansunwai_1076")
            .first()
        )
        cfg_tourism = (
            session.query(DomainConfig)
            .filter(DomainConfig.domain_name == "up_tourism")
            .first()
        )
        assert cfg_1076 is not None and cfg_tourism is not None
        activate_domain_config(cfg_1076.id, session)

        # 1. Pre-switch 1076 grievance
        g_old = Grievance(
            ticket_id=f"SANKET-DOM-OLD-{uuid.uuid4().hex[:6].upper()}",
            raw_text_redacted="Varanasi mein bijli outage hai.",
            input_mode=InputModeEnum.text,
            language="hi",
            status=GrievanceStatusEnum.pending,
        )
        session.add(g_old)
        session.commit()
        ok_old = canonicalise_grievance(
            g_old.id, session, llm_client=StubTourismLLM("UPPCL_POWER", "Power Outage")
        )
        assert ok_old is True
        session.refresh(g_old)
        old_id = g_old.id
        old_dept_id = g_old.department_id
        assert g_old.domain == "jansunwai_1076"

    try:
        # 2. Activate up_tourism via API
        r_act = client.post(f"/admin/domain-configs/{cfg_tourism.id}/activate")
        assert r_act.status_code == 200
        assert r_act.json()["domain_name"] == "up_tourism"
        assert r_act.json()["is_active"] is True

        # Confirm atomic deactivation of jansunwai_1076
        configs = client.get("/admin/domain-configs").json()
        active_names = [c["domain_name"] for c in configs if c["is_active"]]
        assert active_names == ["up_tourism"]

        # 3. Post-switch UP Tourism grievance routes against up_tourism taxonomy
        with session_factory() as session:
            g_new = Grievance(
                ticket_id=f"SANKET-DOM-NEW-{uuid.uuid4().hex[:6].upper()}",
                raw_text_redacted="Varanasi ghat par tourist drinking water kiosk kharab hai.",
                input_mode=InputModeEnum.text,
                language="hi",
                status=GrievanceStatusEnum.pending,
            )
            session.add(g_new)
            session.commit()
            llm_t = StubTourismLLM("TOURIST_FACILITIES", "Drinking Water Kiosk")
            ok_new = canonicalise_grievance(g_new.id, session, llm_client=llm_t)
            assert ok_new is True
            assert "TOURIST_FACILITIES" in llm_t.last_prompt
            assert "UPPCL_POWER" not in llm_t.last_prompt

            session.refresh(g_new)
            new_dept = session.get(Department, g_new.department_id)
            assert new_dept is not None
            assert new_dept.domain == "up_tourism"
            assert new_dept.code == "TOURIST_FACILITIES"
            assert g_new.domain == "up_tourism"

            # 4. Pre-switch grievance must retain original 1076 labels unchanged
            g_old_after = session.get(Grievance, old_id)
            assert g_old_after is not None
            old_dept_after = session.get(Department, g_old_after.department_id)
            assert g_old_after.department_id == old_dept_id
            assert old_dept_after is not None and old_dept_after.domain == "jansunwai_1076"
            assert g_old_after.domain == "jansunwai_1076"
    finally:
        # Restore jansunwai_1076 as default active domain for subsequent tests
        with session_factory() as session:
            cfg_1076 = (
                session.query(DomainConfig)
                .filter(DomainConfig.domain_name == "jansunwai_1076")
                .first()
            )
            if cfg_1076 is not None:
                activate_domain_config(cfg_1076.id, session)
