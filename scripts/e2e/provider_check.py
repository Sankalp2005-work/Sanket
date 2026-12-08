"""Live check of the real AI providers configured in backend/.env (Groq by default).

Part 1 calls each provider directly: the model list, the LLM (JSON), Whisper on a real
spoken clip, and the vision model on a generated civic image.
Part 2 (when the API is running on :8001) files a text, a voice and a photo complaint
through the API and checks the LLM + dual-key pipeline decided them.

It costs a few paise on a paid tier and nothing on Groq's free tier. The key is never
printed. Restart the API after changing backend/.env so it picks up the key.

Usage:  cd backend; .venv/Scripts/python ../scripts/e2e/provider_check.py
"""

import argparse
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252

BACKEND = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND))

import httpx  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from app.core.config import first_configured_key, get_settings  # noqa: E402
from app.services.asr import get_asr_client  # noqa: E402
from app.services.llm_client import get_llm_client  # noqa: E402
from app.services.vision_tagger import get_vision_tagger_client, strip_exif_and_validate_image  # noqa: E402

API = os.environ.get("SANKET_API_URL", "http://127.0.0.1:8001").rstrip("/")
SPOKEN = ("The hand pump in Chinhat block of Lucknow district has been broken for three days. "
          "There is no drinking water for the families in our lane.")
RESULTS: list[tuple[str, bool]] = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail else ""))


def make_speech_wav() -> bytes:
    """Real speech via Windows' built-in voice (SAPI); no audio files ship with the repo."""
    out = Path(tempfile.gettempdir()) / f"sanket_provider_check_{uuid.uuid4().hex[:6]}.wav"
    ps = (
        "Add-Type -AssemblyName System.Speech;"
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        f"$s.SetOutputToWaveFile('{out}');$s.Rate=-1;$s.Speak('{SPOKEN}');$s.Dispose()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, capture_output=True)
    data = out.read_bytes()
    out.unlink(missing_ok=True)
    return data


def make_civic_jpeg() -> bytes:
    """A drawn street scene: a road with a large water-filled pothole and a ward sign."""
    img = Image.new("RGB", (640, 420), (150, 190, 225))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 210, 640, 420], fill=(95, 95, 95))  # road
    d.ellipse([200, 270, 470, 370], fill=(55, 45, 35))  # pothole
    d.ellipse([225, 285, 445, 355], fill=(90, 120, 150))  # standing water
    d.rectangle([40, 60, 330, 150], fill=(250, 250, 250), outline=(0, 0, 0), width=4)
    try:
        font = ImageFont.truetype("arial.ttf", 30)
    except OSError:
        font = ImageFont.load_default()
    d.text((58, 70), "WARD 12", fill=(0, 0, 0), font=font)
    d.text((58, 108), "ROAD DAMAGED", fill=(160, 0, 0), font=font)
    d.rectangle([90, 150, 100, 230], fill=(60, 60, 60))  # sign post
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def api(method, path, body=None, raw=None, ctype="application/json"):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(API + path, data=data, method=method, headers={"Content-Type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, {"raw": e.read()[:300].decode(errors="replace")}


def multipart(fields, files):
    bnd = uuid.uuid4().hex
    out = io.BytesIO()
    for k, v in fields.items():
        out.write(f'--{bnd}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    for k, (fname, ctype, blob) in files.items():
        out.write(f'--{bnd}\r\nContent-Disposition: form-data; name="{k}"; filename="{fname}"\r\n'
                  f"Content-Type: {ctype}\r\n\r\n".encode())
        out.write(blob + b"\r\n")
    out.write(f"--{bnd}--\r\n".encode())
    return out.getvalue(), f"multipart/form-data; boundary={bnd}"


def wait_decided(gid, timeout=90):
    end = time.time() + timeout
    while time.time() < end:
        s, d = api("GET", f"/grievances/{gid}")
        if s == 200 and d["status"] not in ("pending",):
            return d
        time.sleep(1)
    return api("GET", f"/grievances/{gid}")[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--direct-only", action="store_true",
                        help="Check providers without filing test complaints through the API.")
    args = parser.parse_args()
    settings = get_settings()
    key = first_configured_key(settings.llm_api_key)
    if not key:
        print("No real LLM_API_KEY in backend/.env (placeholder or empty). Paste your Groq key there first.")
        return 2
    print(f"Provider: {settings.llm_base_url}")
    print(f"Models:   LLM {settings.llm_model} · ASR {settings.asr_model} · vision {settings.vision_model}\n")

    # ------------------------------------------------------------ 1. providers directly
    print("== 1. Providers, called directly")
    try:
        r = httpx.get(f"{settings.llm_base_url.rstrip('/')}/models",
                      headers={"Authorization": f"Bearer {key}"}, timeout=20)
        r.raise_for_status()
        ids = {m["id"] for m in r.json().get("data", [])}
        check("key accepted, model list readable", True, f"{len(ids)} models")
        for label, model in (("LLM", settings.llm_model), ("ASR", settings.asr_model),
                             ("vision", settings.vision_model)):
            check(f"{label} model available: {model}", model in ids,
                  "" if model in ids else "available: " + ", ".join(sorted(ids)))
    except Exception as exc:  # noqa: BLE001
        check("key accepted, model list readable", False, str(exc)[:200])
        return 1

    llm = get_llm_client()
    t0 = time.perf_counter()
    try:
        out = llm.complete([
            {"role": "system", "content": "Reply with JSON only: {\"department\": string, \"district\": string}."},
            {"role": "user", "content": "Chinhat Lucknow mein handpump teen din se kharab hai. Which UP department and district?"},
        ])
        parsed = json.loads(out)
        check("LLM returns JSON", isinstance(parsed, dict), f"{(time.perf_counter() - t0) * 1000:.0f} ms · {out[:120]}")
    except Exception as exc:  # noqa: BLE001
        check("LLM returns JSON", False, str(exc)[:200])

    wav = make_speech_wav()
    t0 = time.perf_counter()
    try:
        text, conf, provider = get_asr_client().transcribe(wav, "check.wav", "auto")
        ok = "lucknow" in text.lower() and ("pump" in text.lower() or "water" in text.lower())
        check("ASR transcribes a spoken complaint", ok,
              f"{(time.perf_counter() - t0) * 1000:.0f} ms · conf {conf:.2f} · {text[:90]}")
    except Exception as exc:  # noqa: BLE001
        check("ASR transcribes a spoken complaint", False, str(exc)[:200])

    jpeg = make_civic_jpeg()
    t0 = time.perf_counter()
    try:
        res = get_vision_tagger_client().tag_image(strip_exif_and_validate_image(jpeg))
        check("vision tags a civic image", bool(res.evidence_tags or res.visible_signage),
              f"{(time.perf_counter() - t0) * 1000:.0f} ms · conf {res.confidence:.2f} · "
              f"tags {res.evidence_tags} · sign {res.visible_signage}")
    except Exception as exc:  # noqa: BLE001
        check("vision tags a civic image", False, str(exc)[:200])

    if args.direct_only:
        return _summary()

    # ------------------------------------------------------------ 2. through the API
    print("\n== 2. Full pipeline through the running API")
    try:
        api("GET", "/health")
    except Exception:  # noqa: BLE001
        print(f"API unreachable at {API}; skipped the filing checks.")
        return _summary()

    s, r = api("POST", "/grievances/text", {"text": "Gorakhpur ke Campierganj block mein bijli ka transformer "
                                                     "jal gaya hai, do din se light nahi hai"})
    if s == 201:
        d = wait_decided(r["grievance_id"])
        audit = api("GET", f"/grievances/{r['grievance_id']}/audit")[1]
        models = {e.get("model_version") for e in audit if e["action"] in ("ai_canonicalised", "routed", "abstained")}
        used_llm = settings.llm_model in models
        check("text complaint classified by the LLM", used_llm and d["status"] in ("auto_routed", "abstained"),
              f"{r['ticket_id']} · {d['status']} · models {sorted(m for m in models if m)}")
        dual = [e["action"] for e in audit if e["action"].startswith("dual_key_")]
        check("…and checked by the offline second key", dual and dual[0] != "dual_key_unverified",
              ", ".join(e["action"] for e in audit))
    else:
        check("text complaint accepted", False, f"{s} {r}")

    raw, ct = multipart({"language_hint": "auto"}, {"audio": ("complaint.wav", "audio/wav", wav)})
    s, r = api("POST", "/grievances/voice", raw=raw, ctype=ct)
    ok = s == 201 and (r.get("transcription_confidence") or 0) > 0
    check("voice complaint transcribed by the API", ok, f"{s} · {r.get('ticket_id')} · {str(r.get('redacted_text'))[:80]}")
    if ok:
        d = wait_decided(r["grievance_id"])
        check("…and decided", d["status"] in ("auto_routed", "abstained"), d["status"])

    raw, ct = multipart({"caption": "Sultanpur Kurebhar ward 12 road par bada gaddha"},
                        {"photo": ("road.jpg", "image/jpeg", jpeg)})
    s, r = api("POST", "/grievances/photo", raw=raw, ctype=ct)
    ok = s == 201 and bool(r.get("evidence_tags"))
    check("photo complaint tagged by the API", ok, f"{s} · tags {r.get('evidence_tags')} · conf {r.get('tag_confidence')}")
    return _summary()


def _summary() -> int:
    passed = sum(ok for _, ok in RESULTS)
    print(f"\n{passed}/{len(RESULTS)} provider checks passed")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
