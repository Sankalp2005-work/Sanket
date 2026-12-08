"""Officer sign-in with email + password, session tokens and the public home-page numbers."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.deploy_check import check
from app.core.officer_auth import hash_password, issue_token, parse_accounts, verify_token
from app.main import app

client = TestClient(app)
EMAIL = "sdm.chinhat@example.gov.in"
PASSWORD = "Correct-Horse-42"


@pytest.fixture
def accounts(monkeypatch):
    monkeypatch.setenv("OFFICER_ACCOUNTS", f"{EMAIL}|SDM Chinhat|{hash_password(PASSWORD, rounds=1000)}")
    get_settings.cache_clear()
    yield
    monkeypatch.setenv("OFFICER_ACCOUNTS", "")
    get_settings.cache_clear()


def _login(email: str, password: str):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_accounts_close_officer_routes_and_login_opens_them(accounts):
    assert client.get("/grievances").status_code == 401
    assert client.get("/auth/options").json()["password_login"] is True
    assert client.get("/auth/options").json()["demo_account"] is None  # configured accounts replace the demo
    assert _login(EMAIL, "wrong-password").status_code == 401
    assert _login("nobody@example.gov.in", PASSWORD).status_code == 401
    r = _login(EMAIL.upper(), PASSWORD)  # email is case-insensitive
    assert r.status_code == 200, r.text
    token = r.json()["token"]
    assert r.json()["officer"] == "SDM Chinhat"
    assert client.get("/grievances", headers={"X-Officer-Key": token}).status_code == 200
    me = client.get("/ops/whoami", headers={"X-Officer-Key": token}).json()
    assert me == {"officer": "SDM Chinhat", "verified": True, "keys_required": True}


def test_signed_in_officer_is_named_in_the_audit_trail(accounts):
    token = _login(EMAIL, PASSWORD).json()["token"]
    gid = client.post("/grievances/text", json={"text": "Chinhat ward 4 mein handpump kharab hai, paani nahi aa raha"}).json()["grievance_id"]
    r = client.post(f"/grievances/{gid}/resolve", headers={"X-Officer-Key": token}, json={
        "note": "Date 10 Dec JE Verma inspected Chinhat ward 4 handpump, fitted a new cylinder and restored water. Ref JN/411.",
        "officer_id": "typed_name", "acknowledge_flags": True})
    assert r.status_code == 200, r.text
    audit = client.get(f"/grievances/{gid}/audit", headers={"X-Officer-Key": token}).json()
    assert any(a["action"] == "resolved" and a["actor"] == "SDM Chinhat" for a in audit)


def test_tokens_expire_and_cannot_be_forged(accounts):
    account = parse_accounts(get_settings().officer_accounts)[0][0]
    token, expires = issue_token(account, now=1_000_000)
    assert verify_token(token, now=1_000_010) == account
    assert verify_token(token, now=expires + 1) is None
    assert verify_token(token[:-2] + "00", now=1_000_010) is None
    assert verify_token("sk1.garbage", now=1_000_010) is None
    assert verify_token("", now=1_000_010) is None


def test_password_change_ends_old_sessions(accounts, monkeypatch):
    token = _login(EMAIL, PASSWORD).json()["token"]
    monkeypatch.setenv("OFFICER_ACCOUNTS", f"{EMAIL}|SDM Chinhat|{hash_password('New-Password-99', rounds=1000)}")
    get_settings.cache_clear()
    assert client.get("/grievances", headers={"X-Officer-Key": token}).status_code == 401


def test_demo_officer_exists_on_demo_servers_but_does_not_close_routes():
    options = client.get("/auth/options").json()
    demo = options["demo_account"]
    assert demo and demo["email"].endswith("@gmail.com")
    assert options["sign_in_required"] is False
    assert client.get("/grievances").status_code == 200  # development: still open
    r = _login(demo["email"], demo["password"])
    assert r.status_code == 200 and r.json()["demo"] is True
    me = client.get("/ops/whoami", headers={"X-Officer-Key": r.json()["token"]}).json()
    assert me["officer"] == demo["name"]


def test_demo_officer_never_exists_in_production(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    get_settings.cache_clear()
    try:
        from app.core.officer_auth import demo_account

        assert demo_account() is None
    finally:
        monkeypatch.setenv("APP_ENV", "development")
        get_settings.cache_clear()


def test_account_settings_are_checked_at_start_up():
    def prod(**kw):
        from cryptography.fernet import Fernet

        base = dict(app_env="production", contact_encryption_key=Fernet.generate_key().decode(),
                    officer_access_key="", demo_outbox=False, citizen_otp_required=True,
                    database_url="postgresql+psycopg://u:p@db.example:5432/sanket")
        return Settings(_env_file=None, **{**base, **kw})

    hashed = f"{EMAIL}|SDM|{hash_password(PASSWORD, rounds=1000)}"
    assert not any("OFFICER" in e for e in check(prod(officer_accounts=hashed)).errors)
    assert any("plain-text" in e for e in check(prod(officer_accounts=f"{EMAIL}|SDM|secret123")).errors)
    assert any("not an email" in e for e in check(prod(officer_accounts="sdm|SDM|x")).errors)
    assert any("same email twice" in e for e in check(prod(officer_accounts=f"{hashed};{hashed}")).errors)
    assert any("OFFICER_ACCESS_KEY is empty" in e for e in check(prod()).errors)


def test_public_stats_are_counts_only():
    from app.api.public import reset_cache

    reset_cache()
    r = client.get("/public/stats")
    assert r.status_code == 200
    body = r.json()
    assert set(body) >= {"total", "closed_with_citizen_confirmation", "districts", "routed_share", "as_of"}
    assert all(isinstance(v, (int, float, str)) for v in body.values())


def test_login_and_stats_stay_public_behind_the_gate(accounts):
    assert client.get("/public/stats").status_code == 200
    assert client.get("/auth/options").status_code == 200
