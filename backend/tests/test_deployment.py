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
