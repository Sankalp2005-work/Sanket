"""Indian-language speech and translation: Bhashini (Government of India) or Sarvam AI.

- **Bhashini** (MeitY's National Language Translation Mission, ULCA/Dhruva): a config call
  with ``userID`` + ``ulcaApiKey`` returns the inference endpoint, its auth header and the
  ``serviceId`` per task; the compute call then runs ASR or translation. The config answer
  is cached per task and language for an hour.
- **Sarvam AI** (Bengaluru): ``POST /speech-to-text`` (saaras) and ``POST /translate``
  (mayura) with an ``api-subscription-key`` header.

``INDIC_PROVIDER=auto`` uses Bhashini when its keys are set, else Sarvam, else nothing:
callers then fall back to the existing Whisper path or simply skip translation. Only
PII-redacted text is ever sent for translation; audio goes to ASR exactly as before.
"""

import base64
import logging
import threading
import time
from dataclasses import dataclass
from typing import Optional

import httpx

from app.core.config import get_settings, is_configured_key

logger = logging.getLogger(__name__)

CONFIG_TTL_SECONDS = 3600
TIMEOUT_SECONDS = 30.0

# SANKET language label -> (Bhashini ISO-639 code, Sarvam BCP-47 code).
# Awadhi and Bhojpuri have no separate ASR model in either service yet: they are
# recognised as Hindi, then SANKET's dialect normaliser maps local words.
LANGS: dict[str, tuple[str, str]] = {
    "hi": ("hi", "hi-IN"),
    "awadhi": ("hi", "hi-IN"),
    "bhojpuri": ("hi", "hi-IN"),
    "en": ("en", "en-IN"),
    "ur": ("ur", "ur-IN"),
    "bn": ("bn", "bn-IN"),
    "pa": ("pa", "pa-IN"),
    "gu": ("gu", "gu-IN"),
    "mr": ("mr", "mr-IN"),
    "ta": ("ta", "ta-IN"),
    "te": ("te", "te-IN"),
    "kn": ("kn", "kn-IN"),
    "ml": ("ml", "ml-IN"),
    "or": ("or", "od-IN"),
    "ne": ("ne", "ne-IN"),
    "mai": ("mai", "mai-IN"),
}
LANGUAGE_NAMES = {
    "hi": "हिन्दी", "en": "English", "ur": "اردو", "bn": "বাংলা", "pa": "ਪੰਜਾਬੀ", "gu": "ગુજરાતી",
    "mr": "मराठी", "ta": "தமிழ்", "te": "తెలుగు", "kn": "ಕನ್ನಡ", "ml": "മലയാളം", "or": "ଓଡ଼ିଆ",
    "ne": "नेपाली", "mai": "मैथिली",
}


class IndicError(RuntimeError):
    pass


@dataclass
class Transcript:
    text: str
    confidence: float
    provider: str
    language: str


@dataclass
class Translation:
    text: str
    provider: str
    source: str
    target: str


def provider() -> Optional[str]:
    """The configured Indian-language provider, or None."""
    s = get_settings()
    choice = s.indic_provider.strip().lower()
    bhashini = is_configured_key(s.bhashini_user_id) and is_configured_key(s.bhashini_ulca_api_key)
    sarvam = is_configured_key(s.sarvam_api_key)
    if choice == "off":
        return None
    if choice == "bhashini":
        return "bhashini" if bhashini else None
    if choice == "sarvam":
        return "sarvam" if sarvam else None
    return "bhashini" if bhashini else ("sarvam" if sarvam else None)


def _codes(lang: str) -> tuple[str, str]:
    if lang not in LANGS:
        raise IndicError(f"Language '{lang}' is not supported")
    return LANGS[lang]


# ----------------------------------------------------------------------------- Bhashini
_config_cache: dict[tuple, tuple[float, dict]] = {}
_cache_lock = threading.Lock()


def _bhashini_config(task: str, source: str, target: Optional[str] = None) -> dict:
    """Pipeline config: inference URL, auth header and serviceId for one task (cached)."""
    key = (task, source, target)
    now = time.time()
    with _cache_lock:
        hit = _config_cache.get(key)
        if hit and now - hit[0] < CONFIG_TTL_SECONDS:
            return hit[1]
    s = get_settings()
    language = {"sourceLanguage": source, **({"targetLanguage": target} if target else {})}
    body = {
        "pipelineTasks": [{"taskType": task, "config": {"language": language}}],
        "pipelineRequestConfig": {"pipelineId": s.bhashini_pipeline_id},
    }
    try:
        resp = httpx.post(
            s.bhashini_config_url,
            json=body,
            headers={"userID": s.bhashini_user_id.strip(), "ulcaApiKey": s.bhashini_ulca_api_key.strip()},
            timeout=TIMEOUT_SECONDS,
        )
    except httpx.HTTPError as exc:
        raise IndicError(f"Bhashini config unreachable: {type(exc).__name__}") from exc
    if resp.status_code >= 400:
        raise IndicError(f"Bhashini config refused ({resp.status_code}): {resp.text[:160]}")
    data = resp.json()
    try:
        endpoint = data["pipelineInferenceAPIEndPoint"]
        service_id = data["pipelineResponseConfig"][0]["config"][0]["serviceId"]
        config = {
            "url": endpoint["callbackUrl"],
            "auth_name": endpoint["inferenceApiKey"]["name"],
            "auth_value": endpoint["inferenceApiKey"]["value"],
            "service_id": service_id,
        }
    except (KeyError, IndexError, TypeError) as exc:
        raise IndicError("Bhashini config answer was not in the expected shape") from exc
    with _cache_lock:
        _config_cache[key] = (now, config)
    return config


def _bhashini_compute(config: dict, task: dict, input_data: dict) -> dict:
    try:
        resp = httpx.post(
            config["url"],
            json={"pipelineTasks": [task], "inputData": input_data},
            headers={config["auth_name"]: config["auth_value"]},
            timeout=TIMEOUT_SECONDS,
        )
    except httpx.HTTPError as exc:
        raise IndicError(f"Bhashini inference unreachable: {type(exc).__name__}") from exc
    if resp.status_code >= 400:
        raise IndicError(f"Bhashini inference refused ({resp.status_code}): {resp.text[:160]}")
    try:
        return resp.json()["pipelineResponse"][0]["output"][0]
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise IndicError("Bhashini inference answer was not in the expected shape") from exc


def _audio_format(filename: str) -> str:
    ext = (filename.rsplit(".", 1)[-1] if "." in filename else "wav").lower()
    return ext if ext in {"wav", "mp3", "flac", "ogg", "webm"} else "wav"


def _bhashini_asr(audio: bytes, filename: str, lang: str) -> Transcript:
    src, _ = _codes(lang)
    config = _bhashini_config("asr", src)
    out = _bhashini_compute(
        config,
        {
            "taskType": "asr",
            "config": {
                "language": {"sourceLanguage": src},
                "serviceId": config["service_id"],
                "audioFormat": _audio_format(filename),
                "samplingRate": 16000,
            },
        },
        {"audio": [{"audioContent": base64.b64encode(audio).decode()}]},
    )
    text = str(out.get("source") or "").strip()
    if not text:
        raise IndicError("Bhashini returned an empty transcript")
    # Bhashini reports no confidence; 0.8 sits below the auto-route bar on purpose so the
    # dual-key gate, not the recogniser, decides.
    return Transcript(text, 0.8, f"bhashini:{config['service_id']}", lang)


def _bhashini_translate(text: str, source: str, target: str) -> Translation:
    src, _ = _codes(source)
    tgt, _ = _codes(target)
    config = _bhashini_config("translation", src, tgt)
    out = _bhashini_compute(
        config,
        {
            "taskType": "translation",
            "config": {"language": {"sourceLanguage": src, "targetLanguage": tgt}, "serviceId": config["service_id"]},
        },
        {"input": [{"source": text}]},
    )
    translated = str(out.get("target") or "").strip()
    if not translated:
        raise IndicError("Bhashini returned an empty translation")
    return Translation(translated, f"bhashini:{config['service_id']}", source, target)


# ----------------------------------------------------------------------------- Sarvam
def _sarvam_headers() -> dict[str, str]:
    return {"api-subscription-key": get_settings().sarvam_api_key.strip()}


def _sarvam_error(resp: httpx.Response) -> str:
    try:
        return resp.json().get("error", {}).get("message") or resp.text[:160]
    except ValueError:
        return resp.text[:160]


def _sarvam_asr(audio: bytes, filename: str, lang: str) -> Transcript:
    s = get_settings()
    _, code = _codes(lang) if lang in LANGS else ("", "unknown")
    try:
        resp = httpx.post(
            f"{s.sarvam_base_url.rstrip('/')}/speech-to-text",
            headers=_sarvam_headers(),
            files={"file": (filename or "voice.wav", audio, "application/octet-stream")},
            data={"model": s.sarvam_stt_model, "mode": "transcribe", "language_code": code},
            timeout=TIMEOUT_SECONDS,
        )
    except httpx.HTTPError as exc:
        raise IndicError(f"Sarvam unreachable: {type(exc).__name__}") from exc
    if resp.status_code >= 400:
        raise IndicError(f"Sarvam speech-to-text refused ({resp.status_code}): {_sarvam_error(resp)}")
    data = resp.json()
    text = str(data.get("transcript") or "").strip()
    if not text:
        raise IndicError("Sarvam returned an empty transcript")
    prob = data.get("language_probability")
    confidence = min(0.85, float(prob)) if isinstance(prob, (int, float)) else 0.8
    return Transcript(text, round(confidence, 4), f"sarvam:{s.sarvam_stt_model}", lang)


def _sarvam_translate(text: str, source: str, target: str) -> Translation:
    s = get_settings()
    _, src = _codes(source)
    _, tgt = _codes(target)
    try:
        resp = httpx.post(
            f"{s.sarvam_base_url.rstrip('/')}/translate",
            headers=_sarvam_headers(),
            json={"input": text[:1000], "source_language_code": src, "target_language_code": tgt,
                  "model": s.sarvam_translate_model},
            timeout=TIMEOUT_SECONDS,
        )
    except httpx.HTTPError as exc:
        raise IndicError(f"Sarvam unreachable: {type(exc).__name__}") from exc
    if resp.status_code >= 400:
        raise IndicError(f"Sarvam translate refused ({resp.status_code}): {_sarvam_error(resp)}")
    translated = str(resp.json().get("translated_text") or "").strip()
    if not translated:
        raise IndicError("Sarvam returned an empty translation")
    return Translation(translated, f"sarvam:{s.sarvam_translate_model}", source, target)


# ----------------------------------------------------------------------------- public API
def transcribe(audio: bytes, filename: str, lang: str = "hi") -> Transcript:
    """Speech to text with the Indian provider. Raises IndicError when none is configured."""
    lang = lang if lang in LANGS else "hi"
    which = provider()
    if which == "bhashini":
        return _bhashini_asr(audio, filename, lang)
    if which == "sarvam":
        return _sarvam_asr(audio, filename, lang)
    raise IndicError("No Indian-language provider configured (set BHASHINI_* or SARVAM_API_KEY)")


def translate(text: str, source: str, target: str) -> Translation:
    """Translate already-redacted text between Indian languages and English."""
    if source == target:
        return Translation(text, "none", source, target)
    which = provider()
    if which == "bhashini":
        return _bhashini_translate(text, source, target)
    if which == "sarvam":
        return _sarvam_translate(text, source, target)
    raise IndicError("No Indian-language provider configured (set BHASHINI_* or SARVAM_API_KEY)")


def status() -> dict:
    s = get_settings()
    return {
        "provider": provider(),
        "bhashini_configured": is_configured_key(s.bhashini_user_id) and is_configured_key(s.bhashini_ulca_api_key),
        "sarvam_configured": is_configured_key(s.sarvam_api_key),
        "languages": [{"code": k, "name": LANGUAGE_NAMES.get(k, k)} for k in LANGS if k not in {"awadhi", "bhojpuri"}],
    }


def reset_cache() -> None:
    with _cache_lock:
        _config_cache.clear()
