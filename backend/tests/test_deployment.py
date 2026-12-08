"""Deployment safety: officer access key, filing receipt token, production start-up check."""

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.deploy_check import check, enforce_or_raise
from app.main import app

client = TestClient(app)
KEY = "officer-key-for-tests-0123456789"


@pytest.fixture
def officer_key(monkeypatch):
    monkeypatch.setenv("OFFICER_ACCESS_KEY", KEY)
    get_settings.cache_clear()
    yield KEY
    monkeypatch.delenv("OFFICER_ACCESS_KEY", raising=False)
    get_settings.cache_clear()


def test_officer_routes_need_the_key_once_it_is_set(officer_key):
    assert client.get("/grievances").status_code == 401
    assert client.get("/grievances").json()["code"] == "officer_key_required"
    assert client.get("/grievances", headers={"X-Officer-Key": "wrong"}).status_code == 401
    assert client.get("/grievances", headers={"X-Officer-Key": officer_key}).status_code == 200
    assert client.get("/grievances", headers={"Authorization": f"Bearer {officer_key}"}).status_code == 200
    assert client.post("/ops/loop-sweep").status_code == 401
    assert client.get("/admin/domain-configs").status_code == 401


def test_citizen_routes_and_webhooks_stay_public(officer_key):
    assert client.get("/health").status_code == 200
    assert client.get("/privacy/notice").status_code == 200
    filed = client.post(
        "/grievances/text",
        json={"text": "Lucknow ward 12 mein handpump teen din se kharab hai, paani nahi aa raha"},
    )
    assert filed.status_code == 201
    ticket = filed.json()["ticket_id"]
    assert client.get(f"/track/{ticket}").status_code == 200
    # The webhook itself answers (no 401 from the officer gate).
    assert client.post("/voice/twilio/incoming", data={"From": "+919876543210"}).status_code != 401


def test_receipt_token_reads_back_only_the_complaint_it_was_issued_for(officer_key):
    first = client.post("/grievances/text", json={"text": "Gorakhpur ward 3 mein sadak toot gayi hai, gaddhe bahut hain"}).json()
    second = client.post("/grievances/text", json={"text": "Agra ward 7 mein bijli teen din se nahi hai, transformer jal gaya"}).json()
    token = first["receipt_token"]
    assert token and token != second["receipt_token"]
    ok = client.get(f"/grievances/{first['grievance_id']}", headers={"X-Receipt-Token": token})
    assert ok.status_code == 200 and ok.json()["ticket_id"] == first["ticket_id"]
    assert client.get(f"/grievances/{second['grievance_id']}", headers={"X-Receipt-Token": token}).status_code == 401
    assert client.get(f"/grievances/{first['grievance_id']}/audit", headers={"X-Receipt-Token": token}).status_code == 401
    assert client.patch(
        f"/grievances/{first['grievance_id']}/override", headers={"X-Receipt-Token": token}, json={}
    ).status_code == 401


def test_no_key_means_open_routes_for_local_development():
    assert not get_settings().officer_access_key
    assert client.get("/grievances").status_code == 200


def _prod(**overrides) -> Settings:
    base = dict(
        app_env="production",
        database_url="postgresql+psycopg://sanket:s3cret@db:5432/sanket_db",
        contact_encryption_key=Fernet.generate_key().decode(),
        officer_access_key="x" * 32,
        demo_outbox=False,
        citizen_otp_required=True,
        frontend_origin="https://sanket.example.in",
        public_web_url="https://sanket.example.in",
    )
    base.update(overrides)
    return Settings(_env_file=None, **base)


def test_production_check_passes_a_safe_configuration():
    assert check(_prod()).errors == []
    enforce_or_raise(_prod())  # does not raise


@pytest.mark.parametrize(
    ("overrides", "fragment"),
    [
        ({"contact_encryption_key": ""}, "CONTACT_ENCRYPTION_KEY is empty"),
        ({"contact_encryption_key": "not-a-key"}, "not a valid Fernet key"),
        ({"officer_access_key": ""}, "OFFICER_ACCESS_KEY is empty"),
        ({"officer_access_key": "short"}, "shorter than 24"),
        ({"demo_outbox": True}, "DEMO_OUTBOX=true"),
        ({"citizen_otp_required": False}, "CITIZEN_OTP_REQUIRED=false"),
        ({"database_url": "postgresql+psycopg://sanket:sanket_dev_password@db/x"}, "development password"),
        ({"public_web_url": "http://localhost:3000"}, "PUBLIC_WEB_URL"),
        ({"twilio_auth_token": "a" * 32, "twilio_validate_signature": False}, "TWILIO_VALIDATE_SIGNATURE"),
        ({"whatsapp_token": "EAAG" + "a" * 40, "whatsapp_app_secret": ""}, "WHATSAPP_APP_SECRET"),
    ],
)
def test_production_check_blocks_unsafe_settings(overrides, fragment):
    s = _prod(**overrides)
    assert any(fragment in e for e in check(s).errors)
    with pytest.raises(RuntimeError, match="Refusing to start"):
        enforce_or_raise(s)


def test_development_never_blocks_start_up():
    enforce_or_raise(_prod(app_env="development", demo_outbox=True, contact_encryption_key=""))


def test_demo_server_allows_demo_switches_but_keeps_the_hardening():
    demo = _prod(app_env="demo", demo_outbox=True, citizen_otp_required=False, officer_access_key="")
    report = check(demo)
    assert report.errors == []
    assert any("APP_ENV=demo" in w for w in report.warnings)
    assert any("DEMO_OUTBOX=true" in w for w in report.warnings)
    enforce_or_raise(demo)  # starts
    # Security that matters even with synthetic data still blocks start-up.
    for overrides in ({"contact_encryption_key": ""}, {"public_web_url": "http://localhost:3000"},
                      {"database_url": "postgresql+psycopg://sanket:sanket_dev_password@db/x"}):
        with pytest.raises(RuntimeError, match="APP_ENV=demo"):
            enforce_or_raise(_prod(app_env="demo", demo_outbox=True, **overrides))


def test_otp_warning_depends_on_whatsapp_or_sms():
    none = check(_prod())
    assert any("Neither WhatsApp nor an SMS OTP" in w for w in none.warnings)
    sms_ready = check(_prod(sms_provider="msg91", msg91_auth_key="k" * 32, sms_sender_id="UPSNKT",
                            sms_template_otp="tmpl-otp"))
    assert not any("OTP" in w for w in sms_ready.warnings)


def test_health_reports_the_app_env_for_the_demo_banner():
    assert client.get("/health").json()["app_env"] == "development"


# ----------------------------------------------------------------------------- named officer keys
NAMED = "sdm_chinhat:" + "a" * 30 + ", je_jal_lko:" + "b" * 30


@pytest.fixture
def named_keys(monkeypatch):
    monkeypatch.setenv("OFFICER_ACCESS_KEYS", NAMED)
    get_settings.cache_clear()
    yield
    monkeypatch.delenv("OFFICER_ACCESS_KEYS", raising=False)
    get_settings.cache_clear()


def test_named_officer_key_is_verified_and_audited_under_that_name(named_keys):
    assert client.get("/grievances").status_code == 401
    me = client.get("/ops/whoami", headers={"X-Officer-Key": "a" * 30}).json()
    assert me == {"officer": "sdm_chinhat", "verified": True, "keys_required": True}
    assert client.get("/ops/whoami", headers={"X-Officer-Key": "wrong"}).status_code == 401

    filed = client.post("/grievances/text", json={"text": "Lucknow Chinhat ward 4 mein handpump kharab hai, paani nahi"}).json()
    gid = filed["grievance_id"]
    from app.core.db import get_session_factory
    from app.models import Department

    with get_session_factory()() as db:
        dept = db.query(Department).filter(Department.code == "JAL_NIGAM").one()
    r = client.patch(
        f"/grievances/{gid}/override",
        headers={"X-Officer-Key": "b" * 30},
        # The typed ID is ignored: the key proves who acted.
        json={"new_department_id": dept.id, "reason": "Handpump is Jal Nigam work", "officer_id": "someone_else"},
    )
    assert r.status_code == 200, r.text
    res = client.post(
        f"/grievances/{gid}/resolve",
        headers={"X-Officer-Key": "b" * 30},
        json={
            "note": "Date 08 Dec JE Verma inspected Chinhat ward 4 handpump, fitted cylinder and restored water flow. Ref JN/404.",
            "officer_id": "someone_else",
            "acknowledge_flags": True,
        },
    )
    assert res.status_code == 200, res.text
    res_hist = client.get(f"/grievances/{gid}/resolutions", headers={"X-Officer-Key": "a" * 30}).json()
    assert res_hist[-1]["officer_id"] == "je_jal_lko"
    audit = client.get(f"/grievances/{gid}/audit", headers={"X-Officer-Key": "a" * 30}).json()
    assert any(a["action"] == "overridden" and a["actor"] == "je_jal_lko" for a in audit)
    assert any(a["action"] == "resolved" and a["actor"] == "je_jal_lko" for a in audit)


def test_shared_officer_key_whoami_reports_unverified(officer_key):
    me = client.get("/ops/whoami", headers={"X-Officer-Key": officer_key}).json()
    assert me == {"officer": None, "verified": False, "keys_required": True}


def test_named_keys_are_checked_at_start_up():
    assert check(_prod(officer_access_key="", officer_access_keys="sdm:" + "k" * 30)).errors == []
    assert any("shorter than 24" in e for e in check(_prod(officer_access_key="", officer_access_keys="sdm:short")).errors)
    assert any("same officer name twice" in e for e in check(
        _prod(officer_access_key="", officer_access_keys=f"sdm:{'k' * 30}, sdm:{'m' * 30}")).errors)


# ----------------------------------------------------------------------------- rate limits
def test_public_routes_are_rate_limited_per_client(monkeypatch):
    from app.core import rate_limit

    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    get_settings.cache_clear()
    rate_limit.reset()
    try:
        statuses = [client.post("/track/SANKET-2026-NOPE/otp", json={"phone": "9876543210", "consent": True}).status_code
                    for _ in range(12)]
        assert statuses[-1] == 429 and statuses.count(429) == 2
        r = client.post("/track/SANKET-2026-NOPE/otp", json={"phone": "9876543210", "consent": True})
        assert int(r.headers["Retry-After"]) >= 1 and r.json()["code"] == "rate_limited"
        # Other groups have their own budget; officer routes and valid officer keys are not limited.
        assert client.get("/track/SANKET-2026-NOPE").status_code == 404
        assert client.get("/health").status_code == 200
        monkeypatch.setenv("OFFICER_ACCESS_KEY", KEY)
        get_settings.cache_clear()
        bypass = client.post(
            "/track/SANKET-2026-NOPE/otp",
            headers={"X-Officer-Key": KEY},
            json={"phone": "9876543210", "consent": True},
        )
        assert bypass.status_code == 404
    finally:
        rate_limit.reset()
        monkeypatch.delenv("OFFICER_ACCESS_KEY", raising=False)
        monkeypatch.delenv("RATE_LIMIT_ENABLED", raising=False)
        get_settings.cache_clear()


def test_rate_limit_window_slides():
    from app.core import rate_limit

    rate_limit.reset()
    assert all(rate_limit.check("1.2.3.4", "t", 3, now=100.0 + i) == 0 for i in range(3))
    assert rate_limit.check("1.2.3.4", "t", 3, now=103.0) > 0
    assert rate_limit.check("5.6.7.8", "t", 3, now=103.0) == 0
    assert rate_limit.check("1.2.3.4", "t", 3, now=161.0) == 0
    rate_limit.reset()
