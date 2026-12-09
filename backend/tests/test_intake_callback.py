"""Filing, carrier webhook status, and keypad acknowledgement with no external calls."""

import base64
import hashlib
import hmac
import time
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.main import app
from app.models import AuditLog, CitizenContact, IntakeCallback
from app.services import intake_callback, messaging

ACCOUNT = "AC" + "a" * 32
TOKEN = "synthetic-carrier-token"
BASE = "https://sanket.example.org/api"
PATH = "/voice/twilio/intake-callback"
COMPLAINT = "The handpump near the school in Chinhat, Lucknow has stopped working."


@pytest.fixture
def enabled_callback(monkeypatch):
    phone = f"99{uuid.uuid4().int % 100_000_000:08d}"
    for name, value in {
        "TWILIO_ACCOUNT_SID": ACCOUNT, "TWILIO_AUTH_TOKEN": TOKEN,
        "TWILIO_FROM_NUMBER": "+15005550006", "TWILIO_VALIDATE_SIGNATURE": "true",
        "PUBLIC_BASE_URL": BASE, "INTAKE_CALLBACK_ENABLED": "true",
        "INTAKE_CALLBACK_ALLOWED_NUMBERS": phone, "LOOP_SWEEP_INTERVAL_MINUTES": "0",
    }.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    yield phone
    monkeypatch.undo()
    get_settings.cache_clear()


def _signed(client: TestClient, url: str, phone: str, call: str, **extra: str):
    fields = {"To": f"+91{phone}", "AccountSid": ACCOUNT, "CallSid": call, **extra}
    base = BASE + url + "".join(key + fields[key] for key in sorted(fields))
    signature = base64.b64encode(hmac.new(TOKEN.encode(), base.encode(), hashlib.sha1).digest()).decode()
    return client.post(url, data=fields, headers={"X-Twilio-Signature": signature})


def _file(client: TestClient, phone: str, *, consent: bool = True) -> dict:
    result = client.post("/grievances/text", json={
        "text": COMPLAINT, "contact_phone": phone, "contact_consent": True, "callback_consent": consent,
    })
    assert result.status_code == 201, result.text
    return result.json()


def test_submit_dispatches_once_and_signed_keypress_verifies(enabled_callback, monkeypatch):
    phone = enabled_callback
    call = f"CA{uuid.uuid4().hex}"
    requests = []

    def fake_post(url, *, data, auth, timeout):
        requests.append((url, data, auth))
        return httpx.Response(201, json={"sid": call})

    monkeypatch.setattr(messaging.httpx, "post", fake_post)
    with TestClient(app) as client:
        assert client.get("/india/status").json()["intake_callback_available"] is True
        assert _file(client, phone, consent=False)["callback_status"] is None
        assert _file(client, phone="9999999999")["callback_status"] == "unavailable"
        receipt = _file(client, phone)
        assert receipt["callback_status"] == "pending"
        grievance = receipt["grievance_id"]
        status_url = f"/track/{receipt['ticket_id']}/call-status"
        until = time.monotonic() + 8
        while client.get(status_url).json()["status"] != "queued" and time.monotonic() < until:
            time.sleep(.1)
        assert client.get(status_url).json()["status"] == "queued"
        assert _file(client, phone)["callback_status"] == "limited"
        assert len(requests) == 1
        _, request, auth = requests[0]
        assert auth == (ACCOUNT, TOKEN)
        assert request["Url"] == f"{BASE}{PATH}?id={grievance}"
        assert request["StatusCallback"] == f"{BASE}{PATH}/status?id={grievance}"

        verify = f"{PATH}/verify?id={grievance}"
        assert client.post(verify, data={"Digits": "1"}, headers={"x-sanket-simulator": "1"}).status_code == 403
        assert _signed(client, f"{PATH}/status?id={grievance}", phone, call, CallStatus="ringing").status_code == 204
        assert client.get(status_url).json()["status"] == "ringing"
        greeting = _signed(client, f"{PATH}?id={grievance}", phone, call, Direction="outbound-api")
        assert f'{BASE}{verify}' in greeting.text and 'input="dtmf"' in greeting.text
        assert receipt["phone_code"] not in greeting.text
        assert client.get(status_url).json()["status"] == "in-progress"
        assert "सत्यापन नहीं हुआ" in _signed(client, verify, phone, call, To="+918000000000", Digits="1").text
        assert "सत्यापन नहीं हुआ" in _signed(client, verify, phone, call, Digits="2").text
        assert _signed(client, f"{PATH}/status?id={grievance}", phone, call, CallStatus="completed").status_code == 204
        assert client.get(status_url).json()["status"] == "completed"
        assert "सत्यापित हो गया" in _signed(client, verify, phone, call, Digits="1").text
        assert "सत्यापित हो गया" in _signed(client, verify, phone, call, Digits="1").text
        _signed(client, f"{PATH}/status?id={grievance}", phone, call, CallStatus="ringing")
        assert client.get(status_url).json() == {"status": "verified"}
        with get_session_factory()() as db:
            job = db.get(IntakeCallback, grievance)
            assert job.state == "completed" and db.get(CitizenContact, job.contact_id).verified
            assert db.query(AuditLog).filter_by(grievance_id=grievance, action="filing_call_verified").count() == 1


def test_unknown_carrier_outcome_is_not_retried(enabled_callback, monkeypatch):
    attempts = []

    def fake_send(*args, **kwargs):
        attempts.append(args)
        return messaging.SendResult(False, "twilio_voice", extra={"outcome_unknown": True})

    monkeypatch.setattr(messaging, "place_call", fake_send)
    client = TestClient(app)
    receipt = _file(client, enabled_callback)
    assert receipt["callback_status"] == "pending"
    assert intake_callback.dispatch_one()
    assert not intake_callback.dispatch_one()
    assert len(attempts) == 1
    assert client.get(f"/track/{receipt['ticket_id']}/call-status").json() == {"status": "unknown"}


def test_expired_queue_entry_does_not_make_a_call(enabled_callback, monkeypatch):
    client = TestClient(app)
    receipt = _file(client, enabled_callback)
    assert receipt["callback_status"] == "pending"
    with get_session_factory()() as db:
        job = db.get(IntakeCallback, receipt["grievance_id"])
        job.requested_at = datetime.now(timezone.utc) - timedelta(minutes=10)
        db.commit()

    def unexpected(*args, **kwargs):
        pytest.fail("An expired callback must not contact a provider")

    monkeypatch.setattr(messaging, "place_call", unexpected)
    assert intake_callback.dispatch_one()
    assert client.get(f"/track/{receipt['ticket_id']}/call-status").json() == {"status": "canceled"}
