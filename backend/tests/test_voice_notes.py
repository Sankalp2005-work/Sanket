"""WhatsApp voice notes: transcribed, read back, and handled like a typed message."""

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api import channels
from app.core.db import get_session_factory
from app.main import app
from app.models import Grievance, GrievanceStatusEnum, InputModeEnum
from app.services import voice_note, whatsapp_bot
from app.services.asr import ASRResult
from tests.test_channels import _grievance, _phone, _resolve, _wa

client = TestClient(app)


def _heard(text: str, confidence: float = 0.9) -> ASRResult:
    return ASRResult(raw_transcript=text, normalized_transcript=text, confidence=confidence, provider="stub")


def _voice(phone: str, text: str, confidence: float = 0.9) -> str:
    with get_session_factory()() as db:
        return whatsapp_bot.handle_message(db, phone, text, "voice", voice_confidence=confidence)


def test_webhook_passes_the_voice_note_media_id_for_transcription(monkeypatch):
    payload = {"entry": [{"changes": [{"value": {"messages": [
        {"id": "wamid.VOICE1", "from": "919812345678", "type": "audio", "audio": {"id": "MEDIA42", "voice": True}},
    ]}}]}]}
    messages, _ = channels._extract(payload)
    assert messages == [("919812345678", "MEDIA42", "audio")]

    seen = {}
    monkeypatch.setattr(voice_note, "from_whatsapp", lambda media_id: seen.setdefault("id", media_id) and None)
    phone = _phone()
    channels._process_inbound([(f"91{phone}", "MEDIA43", "audio")])
    assert seen["id"] == "MEDIA43"


def test_spoken_complaint_is_read_back_then_filed_as_voice_on_a_spoken_yes():
    whatsapp_bot.reset_sessions()
    phone = _phone()
    reply = _voice(phone, "चिनहट लखनऊ वार्ड चार में हैंडपंप पाँच दिन से खराब है", 0.82)
    assert "हैंडपंप" in reply and "1 = दर्ज करें" in reply
    filed = _voice(phone, "हाँ जी", 0.95)  # spoken yes = 1 when a confirmation is expected
    assert "SANKET-" in filed
    ticket = filed.split("टिकट नंबर: ", 1)[1].split()[0]
    with get_session_factory()() as db:
        g = db.execute(select(Grievance).where(Grievance.ticket_id == ticket)).scalar_one()
        assert g.input_mode == InputModeEnum.voice
        assert g.transcription_confidence == 0.82


def test_spoken_no_on_a_resolved_complaint_opens_the_reason_menu():
    whatsapp_bot.reset_sessions()
    gid, ticket = _grievance()
    phone = _phone()
    _wa(phone, f"START {ticket}")
    _resolve(gid)
    reply = _voice(phone, "नहीं, अभी भी खराब है")
    assert "आपने कहा" in reply and "1" in reply
    assert whatsapp_bot._session(f"91{phone}").get("awaiting_reason")
    with get_session_factory()() as db:
        assert db.get(Grievance, gid).status == GrievanceStatusEnum.resolved  # reopens only after a reason


def test_unclear_or_failed_voice_notes_ask_again():
    phone = _phone()
    assert _voice(phone, "हम्म", 0.2).startswith("🎙️ आपने कहा")
    assert "साफ़ सुनाई नहीं" in _voice(phone, "हम्म", 0.2)
    with get_session_factory()() as db:
        assert whatsapp_bot.handle_message(db, phone, None, "audio") == whatsapp_bot.VOICE_NOT_HEARD


def test_demo_voice_note_endpoint_transcribes_and_replies(monkeypatch):
    monkeypatch.setattr(voice_note, "transcribe", lambda data, mime: _heard("STATUS"))
    phone = _phone()
    r = client.post("/dev/whatsapp/voice", data={"phone": phone},
                    files={"audio": ("note.webm", b"\x1aE\xdf\xa3fake", "audio/webm")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["transcript"] == "STATUS" and "आपने कहा" in body["reply"]
    assert any(m["text"].startswith("🎙️") for m in body["items"] if m["direction"] == "in")

    def boom(data, mime):
        raise voice_note.VoiceNoteError("no ASR")

    monkeypatch.setattr(voice_note, "transcribe", boom)
    r = client.post("/dev/whatsapp/voice", data={"phone": phone}, files={"audio": ("n.webm", b"x", "audio/webm")})
    assert r.status_code == 200 and r.json()["reply"] == whatsapp_bot.VOICE_NOT_HEARD

    # No ASR key on the server: the browser's own recognition stands in (demo only).
    r = client.post("/dev/whatsapp/voice", data={"phone": phone, "browser_transcript": "STATUS"},
                    files={"audio": ("n.webm", b"x", "audio/webm")})
    assert r.status_code == 200 and r.json()["transcribed_by"] == "browser" and "आपने कहा" in r.json()["reply"]


def test_voice_note_size_limit_and_file_names():
    assert voice_note.filename_for("audio/ogg; codecs=opus") == "voice-note.ogg"
    assert voice_note.filename_for("audio/webm;codecs=opus") == "voice-note.webm"
    try:
        voice_note.transcribe(b"x" * (voice_note.MAX_BYTES + 1), "audio/ogg")
    except voice_note.VoiceNoteError:
        pass
    else:
        raise AssertionError("an oversized note must be refused")
