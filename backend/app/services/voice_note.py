"""WhatsApp voice notes: many citizens who cannot type send a voice message instead.

The note is downloaded from Meta (two calls: media id -> short-lived URL -> bytes), turned into
text by the same Whisper ASR + Awadhi/Bhojpuri normaliser as the web voice filing, and then
handled exactly like a typed message. The citizen always sees what SANKET heard, so a wrong
transcript can be corrected before anything is filed (filing still needs their "1").
"""

from __future__ import annotations

import logging
from typing import Optional

import httpx

from app.core.config import get_settings
from app.services.asr import ASRResult, transcribe_and_normalise_audio

logger = logging.getLogger(__name__)

MAX_BYTES = 5 * 1024 * 1024  # ~5 minutes of WhatsApp Opus audio; longer notes are refused
# Below this the transcript is shown back but not acted on (ask to resend or type).
MIN_CONFIDENCE = 0.35

_EXT = {"audio/ogg": "ogg", "audio/opus": "ogg", "audio/mpeg": "mp3", "audio/mp4": "m4a", "audio/aac": "m4a",
        "audio/amr": "amr", "audio/webm": "webm", "audio/wav": "wav", "audio/x-wav": "wav"}


class VoiceNoteError(RuntimeError):
    pass


def filename_for(mime: str) -> str:
    return f"voice-note.{_EXT.get((mime or '').split(';')[0].strip().lower(), 'ogg')}"


def fetch_whatsapp_media(media_id: str) -> tuple[bytes, str]:
    """Download a WhatsApp media object with the Cloud API token: (bytes, mime type)."""
    s = get_settings()
    token = s.whatsapp_token.strip()
    if not token or not media_id:
        raise VoiceNoteError("WhatsApp is not configured")
    headers = {"Authorization": f"Bearer {token}"}
    with httpx.Client(timeout=20.0) as client:
        meta = client.get(f"https://graph.facebook.com/{s.whatsapp_api_version}/{media_id}", headers=headers)
        if meta.status_code >= 400:
            raise VoiceNoteError(f"Media lookup returned HTTP {meta.status_code}")
        info = meta.json()
        if int(info.get("file_size") or 0) > MAX_BYTES:
            raise VoiceNoteError("Voice note too long")
        url = info.get("url") or ""
        if not url.startswith("https://"):
            raise VoiceNoteError("Media URL missing")
        audio = client.get(url, headers=headers)
        if audio.status_code >= 400:
            raise VoiceNoteError(f"Media download returned HTTP {audio.status_code}")
    if len(audio.content) > MAX_BYTES:
        raise VoiceNoteError("Voice note too long")
    return audio.content, info.get("mime_type") or audio.headers.get("content-type", "audio/ogg")


def transcribe(audio: bytes, mime: str) -> ASRResult:
    if not audio:
        raise VoiceNoteError("Empty voice note")
    if len(audio) > MAX_BYTES:
        raise VoiceNoteError("Voice note too long")
    return transcribe_and_normalise_audio(audio, filename_for(mime), language_hint="hi")


def from_whatsapp(media_id: str) -> Optional[ASRResult]:
    """Transcript of a WhatsApp voice note, or None if it could not be fetched or understood."""
    try:
        audio, mime = fetch_whatsapp_media(media_id)
        return transcribe(audio, mime)
    except Exception:  # noqa: BLE001 - the citizen still gets an answer ("please resend or type")
        logger.warning("WhatsApp voice note could not be transcribed", exc_info=True)
        return None
