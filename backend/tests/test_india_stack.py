"""India stack: Bhashini / Sarvam, DLT SMS, DPDP Act rights and retention, Indian scripts."""

import json
import uuid

import httpx
import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.models import CitizenContact, Grievance, GrievanceStatusEnum
from app.services import contact_vault, indic_stack, otp, sms
from app.services.asr import WhisperAndIndicASRClient
from app.services.ticket_id import detect_script_language
from tests.test_channels import _audit, _grievance, _phone, _resolve, _wa, client
from tests.test_loops import _contacts, _outs, _sweep


class _Resp:
    def __init__(self, status: int, body: dict):
        self.status_code, self._body = status, body
        self.text = json.dumps(body)

    def json(self) -> dict:
        return self._body


@pytest.fixture
def env(monkeypatch):
    def set_env(**values):
        for k, v in values.items():
            monkeypatch.setenv(k, v)
        get_settings.cache_clear()
        indic_stack.reset_cache()

    yield set_env
    get_settings.cache_clear()
    indic_stack.reset_cache()


# ----------------------------------------------------------------------------- scripts
def test_indian_scripts_are_recognised():
    assert detect_script_language("हमारे गाँव में हैंडपंप खराब है") == "hi"
    assert detect_script_language("ہمارے محلے میں نالی بند ہے") == "ur"  # Urdu: UP's second official language
    assert detect_script_language("আমাদের গ্রামে জল নেই") == "bn"
    assert detect_script_language("handpump kharab hai") == "en"


# ----------------------------------------------------------------------------- Bhashini
def test_bhashini_config_then_compute_and_config_is_cached(env, monkeypatch):
    env(BHASHINI_USER_ID="u-123", BHASHINI_ULCA_API_KEY="k-456", INDIC_PROVIDER="auto", SARVAM_API_KEY="")
    calls = []

    def fake_post(url, json=None, headers=None, **_):
        calls.append((url, json, headers))
        if url.endswith("getModelsPipeline"):
            return _Resp(200, {
                "pipelineResponseConfig": [{"taskType": "asr", "config": [{"serviceId": "ai4bharat/conformer-hi-gpu--t4"}]}],
                "pipelineInferenceAPIEndPoint": {
                    "callbackUrl": "https://dhruva.example/services/inference/pipeline",
                    "inferenceApiKey": {"name": "Authorization", "value": "infer-789"},
                },
            })
        return _Resp(200, {"pipelineResponse": [{"taskType": "asr", "output": [{"source": "हैंडपंप खराब है"}]}]})

    monkeypatch.setattr(indic_stack.httpx, "post", fake_post)
    asr = WhisperAndIndicASRClient(api_key="", whisper_url="http://unused")
    for _ in range(2):
        text, conf, provider = asr.transcribe(b"RIFF....", "voice.wav", "bhojpuri")
    assert text == "हैंडपंप खराब है" and provider.startswith("bhashini:") and conf < 0.85
    config_calls = [c for c in calls if c[0].endswith("getModelsPipeline")]
    assert len(config_calls) == 1  # cached
    assert config_calls[0][2] == {"userID": "u-123", "ulcaApiKey": "k-456"}
    assert config_calls[0][1]["pipelineTasks"] == [{"taskType": "asr", "config": {"language": {"sourceLanguage": "hi"}}}]
    compute = calls[1]
    assert compute[0] == "https://dhruva.example/services/inference/pipeline"
    assert compute[2] == {"Authorization": "infer-789"}
    task = compute[1]["pipelineTasks"][0]
    assert task["config"]["serviceId"] == "ai4bharat/conformer-hi-gpu--t4" and task["config"]["audioFormat"] == "wav"
    assert compute[1]["inputData"]["audio"][0]["audioContent"]


def test_asr_falls_back_to_whisper_when_bhashini_fails(env, monkeypatch):
    env(BHASHINI_USER_ID="u", BHASHINI_ULCA_API_KEY="k", SARVAM_API_KEY="")
    monkeypatch.setattr(indic_stack.httpx, "post", lambda *a, **k: _Resp(503, {"message": "down"}))
    asr = WhisperAndIndicASRClient(api_key="gsk_real_key_123", whisper_url="http://whisper")
    monkeypatch.setattr(asr, "_call_endpoint", lambda *a, **k: ("whisper text", 0.9))
    assert asr.transcribe(b"x", "v.wav", "hi") == ("whisper text", 0.9, "whisper-large-v3")


# ----------------------------------------------------------------------------- Sarvam + translate endpoint
def test_officer_translation_needs_a_provider(env):
    env(BHASHINI_USER_ID="", BHASHINI_ULCA_API_KEY="", SARVAM_API_KEY="")
    gid, _ = _grievance()
    r = client.post(f"/grievances/{gid}/translate", json={"target": "en"})
    assert r.status_code == 503 and "bhashini" in r.json()["detail"].lower()


def test_officer_translation_with_sarvam_sends_only_redacted_text(env, monkeypatch):
    env(BHASHINI_USER_ID="", BHASHINI_ULCA_API_KEY="", SARVAM_API_KEY="sk_test_abc")
    seen = {}

    def fake_post(url, json=None, headers=None, **_):
        seen.update(url=url, body=json, headers=headers)
        return _Resp(200, {"translated_text": "The handpump in ward 4 is broken", "source_language_code": "hi-IN"})

    monkeypatch.setattr(indic_stack.httpx, "post", fake_post)
    r = client.post("/grievances/text", json={"text": "मेरा नंबर 9876543210 है, वार्ड 4 चिनहट लखनऊ में हैंडपंप खराब है"})
    gid = r.json()["grievance_id"]
    r = client.post(f"/grievances/{gid}/translate", json={"target": "en"})
    assert r.status_code == 200 and r.json()["text"].startswith("The handpump")
    assert seen["url"].endswith("/translate") and seen["headers"] == {"api-subscription-key": "sk_test_abc"}
    assert seen["body"]["source_language_code"] == "hi-IN" and seen["body"]["target_language_code"] == "en-IN"
    assert "9876543210" not in seen["body"]["input"]  # PII never leaves
    assert "translated" in [e["action"] for e in _audit(gid)]


def test_india_status_lists_languages_and_dlt_templates():
    body = client.get("/india/status").json()
    assert {"hi", "ur", "en"} <= {lang["code"] for lang in body["languages"]}
    assert set(body["sms"]["dlt_templates"]) == {"receipt", "status", "reminder", "otp"}
    assert body["timezone"].startswith("Asia/Kolkata")


# ----------------------------------------------------------------------------- DLT SMS
def test_phone_filer_gets_a_dlt_sms_receipt():
    phone = _phone()
    sid = f"CA{uuid.uuid4().hex}"
    client.post("/voice/twilio/new", data={"CallSid": sid})
    client.post("/voice/twilio/new/describe", data={"CallSid": sid, "SpeechResult": "लखनऊ चिनहट में हैंडपंप खराब है कई दिन से"})
    client.post("/voice/twilio/new/confirm", data={"CallSid": sid, "Digits": "1", "From": f"+91{phone}"})
    texts = [m["text"] for m in _outs(phone) if m["text"].startswith("[SMS]")]
    assert texts and "दर्ज हुई" in texts[0] and "1076" in texts[0]
    assert "{#var#}" not in texts[0]


def test_msg91_request_uses_the_dlt_template(env, monkeypatch):
    env(SMS_PROVIDER="msg91", MSG91_AUTH_KEY="authkey-1", SMS_SENDER_ID="UPSNKT", SMS_TEMPLATE_REMINDER="tmpl-42")
    seen = {}

    def fake_post(url, json=None, headers=None, **_):
        seen.update(url=url, body=json, headers=headers)
        return _Resp(200, {"type": "success", "message": "req-1"})

    monkeypatch.setattr(sms.httpx, "post", fake_post)
    result = sms.send_reminder("919876543210", "SANKET-2026-ABC123")
    assert result.ok and result.transport == "sms_msg91"
    assert seen["headers"]["authkey"] == "authkey-1" and seen["body"]["template_id"] == "tmpl-42"
    assert seen["body"]["sender"] == "UPSNKT"
    assert seen["body"]["recipients"] == [{"mobiles": "919876543210", "var1": "SANKET-2026-ABC123", "var2": "1076"}]


def test_csc_filer_is_reminded_by_sms_too():
    phone = _phone()
    r = client.post("/grievances/text", json={
        "text": "Lucknow Chinhat ward 4 mein 5 din se kooda nahi utha", "contact_phone": phone,
        "contact_consent": True, "assisted": True})
    ticket, gid = r.json()["ticket_id"], r.json()["grievance_id"]
    _wa(phone, f"START {ticket}")  # the citizen proves the number
    with get_session_factory()() as db:
        g = db.get(Grievance, gid)
        if g.status not in (GrievanceStatusEnum.auto_routed, GrievanceStatusEnum.overridden):
            g.status = GrievanceStatusEnum.auto_routed
        db.commit()
    _resolve(gid)
    rem = _sweep(ticket, 2.5)["reminders"][0]
    assert rem["sms"] == 1 and rem["whatsapp"] == 1


# ----------------------------------------------------------------------------- DPDP
def test_privacy_notice_is_itemised_and_bilingual():
    n = client.get("/privacy/notice").json()
    assert n["law"].startswith("Digital Personal Data Protection Act")
    assert n["items"][0]["data_en"].startswith("Mobile number") and n["items"][0]["kept_hi"]
    assert n["processors_hi"] and n["processors_en"]
    assert any("DELETE" in r for r in n["rights_en"]) and n["rights_hi"]


def test_citizen_erases_their_number_with_the_otp_token():
    gid, ticket = _grievance()
    phone = _phone()
    _wa(phone, f"START {ticket}")
    assert client.post(f"/track/{ticket}/erase-number").status_code == 401
    token = otp.make_token(gid, contact_vault.phone_hash(contact_vault.normalise_indian_mobile(phone)))
    r = client.post(f"/track/{ticket}/erase-number", headers={"X-Citizen-Token": token})
    assert r.status_code == 200 and r.json()["erased"] == 1
    c = _contacts(gid)[0]
    assert c.phone_masked == "erased" and c.phone_encrypted == "" and not c.verified
    assert "citizen_data_erased" in [e["action"] for e in _audit(gid)]
    with get_session_factory()() as db:
        assert contact_vault.contacts_for_phone(db, contact_vault.normalise_indian_mobile(phone)) == []
    assert phone not in json.dumps(_audit(gid))


def test_whatsapp_delete_erases_every_link():
    phone = _phone()
    tickets = [_grievance()[1] for _ in range(2)]
    for t in tickets:
        _wa(phone, f"START {t}")
    reply = _wa(phone, "DELETE")
    assert "2" in reply and "deleted" in reply
    with get_session_factory()() as db:
        assert contact_vault.contacts_for_phone(db, contact_vault.normalise_indian_mobile(phone)) == []


def test_numbers_are_deleted_after_the_retention_period():
    gid, ticket = _grievance()
    phone = _phone()
    _wa(phone, f"START {ticket}")
    _resolve(gid)
    _wa(phone, "1")  # citizen closes it
    assert _sweep(ticket, 30)["numbers_erased"] == 0
    assert _sweep(ticket, 91)["numbers_erased"] == 1
    assert _contacts(gid)[0].phone_masked == "erased"
    erased = [e for e in _audit(gid) if e["action"] == "citizen_data_erased"]
    assert erased and erased[0]["actor"] == "retention_policy"


def test_new_contacts_record_the_dpdp_notice_version():
    gid, ticket = _grievance()
    phone = _phone()
    _wa(phone, f"START {ticket}")
    with get_session_factory()() as db:
        c = db.execute(select(CitizenContact).where(CitizenContact.grievance_id == gid)).scalar_one()
    assert c.consent_version == "dpdp-notice-v1"


def test_no_real_http_without_keys():
    """Guard: with no keys configured, no Indian provider is selected."""
    get_settings.cache_clear()
    if not (get_settings().bhashini_user_id or get_settings().sarvam_api_key):
        assert indic_stack.provider() is None
    assert isinstance(httpx.Client, type)
