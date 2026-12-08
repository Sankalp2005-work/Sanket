"""Record SANKET's "how it works" videos and user-guide screenshots from the running app.

    python scripts/media/record_walkthroughs.py            # videos + manual screenshots
    python scripts/media/record_walkthroughs.py --only manual

Needs the same setup as scripts/e2e/ui_check.py: a seeded stack (API on :8001, web on
SANKET_WEB_PORT) and Microsoft Edge. Nothing else: no ffmpeg. Each step is captured from the
real pages; the video is composed on a <canvas> inside headless Edge (phone or browser frame,
bilingual captions, progress) and encoded to WebM by the browser's MediaRecorder.

Output:
    frontend/public/videos/<id>.webm and <id>.jpg (poster)
    frontend/public/manual/*.jpg (user-guide figures, 780 px wide)

Filing a complaint in the "file-complaint" video creates one real (synthetic) ticket in the
database it runs against. Run it against a demo or development stack, never production.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VIDEOS = ROOT / "frontend" / "public" / "videos"
MANUAL = ROOT / "frontend" / "public" / "manual"

# Reuse the browser driver of the UI check (CDP over a websocket; no Playwright needed).
sys.argv = [sys.argv[0], tempfile.mkdtemp(prefix="sanket-media-")] + sys.argv[1:]
_spec = importlib.util.spec_from_file_location("ui_check", ROOT / "scripts" / "e2e" / "ui_check.py")
ui = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ui)  # type: ignore[union-attr]
import websockets  # noqa: E402  (installed with the e2e requirements)

ap = argparse.ArgumentParser()
ap.add_argument("--only", choices=["videos", "manual"], default=None)
ap.add_argument("--video", choices=["file-complaint", "track-and-confirm", "sahayak", "my-complaints", "officer"], dest="video_id")
ARGS, _ = ap.parse_known_args(sys.argv[2:])

PHONE = (390, 844, 1.5)
DESKTOP = (1280, 720, 1)
MANUAL_VIEW = (820, 900, 1)


# ----------------------------------------------------------------------------- capture
class Shooter:
    def __init__(self, page):
        self.p = page

    async def viewport(self, width, height, scale):
        await self.p.send("Emulation.setDeviceMetricsOverride", width=width, height=height,
                          deviceScaleFactor=scale, mobile=width < 700)

    async def go(self, path, wait=2.2):
        await self.p.goto(path)
        await asyncio.sleep(wait)

    async def scroll_to(self, selector, offset=16):
        await self.p.js(f"""(() => {{ const el = document.querySelector({json.dumps(selector)});
            if (el) window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - {offset}); }})()""")
        await asyncio.sleep(0.6)

    async def shot(self, quality=82) -> str:
        r = await self.p.send("Page.captureScreenshot", format="jpeg", quality=quality)
        return r["data"]

    async def clip(self, selector, width, height, scale, quality=80) -> bytes:
        """Screenshot of a fixed-size window starting at the element, scaled to 780 px wide."""
        y = await self.p.js(f"""(() => {{ const el = document.querySelector({json.dumps(selector)});
            return el ? el.getBoundingClientRect().top + window.scrollY - 12 : 0; }})()""")
        r = await self.p.send("Page.captureScreenshot", format="jpeg", quality=quality, captureBeyondViewport=True,
                              clip={"x": 0, "y": max(0, y or 0), "width": width, "height": height, "scale": scale})
        return base64.b64decode(r["data"])

    async def type(self, selector, text):
        await self.p.js(f"""(() => {{ const el = document.querySelector({json.dumps(selector)});
            const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
            Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, {json.dumps(text)});
            el.dispatchEvent(new Event('input', {{ bubbles: true }})); }})()""")

    async def click_text(self, text, tag="button"):
        return await self.p.js(f"""(() => {{ const el = [...document.querySelectorAll({json.dumps(tag)})]
            .find(b => b.innerText.trim().includes({json.dumps(text)}) && !b.disabled);
            if (!el) return false; el.click(); return true; }})()""")

    async def wait_for(self, selector: str, timeout: float = 12) -> bool:
        until = time.monotonic() + timeout
        while time.monotonic() < until:
            if await self.p.js(f"Boolean(document.querySelector({json.dumps(selector)}))"):
                return True
            await asyncio.sleep(0.25)
        return False


async def wait_processed(s: "Shooter", timeout: float = 40) -> None:
    """The receipt appears at once; routing finishes a few seconds later. Wait for it."""
    end = time.time() + timeout
    while time.time() < end:
        busy = await s.p.js("/प्रक्रिया जारी|Processing/.test(document.body.innerText)")
        if not busy:
            break
        await asyncio.sleep(1)
        await s.click_text("ताज़ा करें")
    await asyncio.sleep(1.5)


def first(status: str, **extra) -> dict:
    query = "&".join([f"status={status}", "limit=1"] + [f"{k}={v}" for k, v in extra.items()])
    items = ui.api("GET", f"/grievances?{query}")["items"]
    if not items:
        raise SystemExit(f"No seeded complaint with status={status}: run `npm start -- --seed` first.")
    return items[0]


# ----------------------------------------------------------------------------- renderer
RENDERER = r"""
window.renderWalkthrough = async (spec) => {
  const phone = spec.layout === 'phone';
  const W = phone ? 480 : 1280, H = phone ? 854 : 720, FPS = 24;
  const canvas = document.createElement('canvas'); canvas.width = W; canvas.height = H;
  document.body.appendChild(canvas);
  const g = canvas.getContext('2d');
  const FONT = "'Nirmala UI', 'Noto Sans Devanagari', 'Segoe UI', sans-serif";
  const load = (src) => new Promise((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = bad; i.src = src; });
  const images = await Promise.all(spec.scenes.map(s => load('data:image/jpeg;base64,' + s.image)));

  const TITLE = 2.6, SCENE = spec.sceneSeconds, END = 2.6, FADE = 0.45;
  const total = TITLE + SCENE * spec.scenes.length + END;

  function rr(x, y, w, h, r) { g.beginPath(); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r);
    g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath(); }
  function background() {
    g.fillStyle = '#173e34'; g.fillRect(0, 0, W, H);
    let rg = g.createRadialGradient(0, H, 0, 0, H, 820); rg.addColorStop(0, 'rgba(250,248,241,.12)'); rg.addColorStop(1, 'rgba(250,248,241,0)');
    g.fillStyle = rg; g.fillRect(0, 0, W, H);
    rg = g.createRadialGradient(W, 0, 0, W, 0, 700); rg.addColorStop(0, 'rgba(173,70,31,.33)'); rg.addColorStop(1, 'rgba(173,70,31,0)');
    g.fillStyle = rg; g.fillRect(0, 0, W, H);
  }
  function logo(x, y, s) {
    g.fillStyle = '#ad461f'; rr(x, y, s, s, s * 0.24); g.fill();
    const c = s / 2; g.fillStyle = '#faf7f2'; g.beginPath();
    g.moveTo(x + c, y + s * .18); g.quadraticCurveTo(x + c, y + c, x + s * .82, y + c); g.quadraticCurveTo(x + c, y + c, x + c, y + s * .82);
    g.quadraticCurveTo(x + c, y + c, x + s * .18, y + c); g.quadraticCurveTo(x + c, y + c, x + c, y + s * .18); g.fill();
    g.font = `700 ${Math.round(s * .52)}px 'Segoe UI', sans-serif`; g.fillStyle = '#f5f2ec'; g.fillText('SANKET', x + s + 12, y + s * .7);
  }
  function card(alpha, lines) {
    g.globalAlpha = alpha; background(); logo(W / 2 - 92, 210, 56);
    if (phone) { g.globalAlpha = 1; return; }
    g.textAlign = 'center';
    g.font = `700 54px ${FONT}`; g.fillStyle = '#f5f2ec'; g.fillText(lines[0], W / 2, 360);
    g.font = `400 26px ${FONT}`; g.fillStyle = '#c2b8ba'; g.fillText(lines[1], W / 2, 410);
    if (lines[2]) { g.font = `600 20px ${FONT}`; g.fillStyle = '#e7c9d0'; g.fillText(lines[2], W / 2, 480); }
    g.textAlign = 'left'; g.globalAlpha = 1;
  }
  function scene(i, local, alpha) {
    const s = spec.scenes[i], img = images[i];
    g.globalAlpha = alpha; background();
    const zoom = 1 + 0.025 * Math.min(1, local / SCENE);
    if (phone) {
      const ph = 746, pw = Math.round(ph * img.width / img.height), px = (W - pw) / 2, py = 18;
      g.save(); g.shadowColor = 'rgba(0,0,0,.55)'; g.shadowBlur = 50; g.shadowOffsetY = 24;
      g.fillStyle = '#0b0809'; rr(px - 12, py - 12, pw + 24, ph + 24, 40); g.fill(); g.restore();
      g.save(); rr(px, py, pw, ph, 30); g.clip();
      const dw = pw * zoom, dh = ph * zoom; g.drawImage(img, px - (dw - pw) / 2, py, dw, dh); g.restore();
    } else {
      const fx = 80, fy = 22, fw = W - 160, fh = Math.round(fw * img.height / img.width * 0.80);
      g.save(); g.shadowColor = 'rgba(0,0,0,.5)'; g.shadowBlur = 40; g.shadowOffsetY = 18;
      g.fillStyle = '#2a2023'; rr(fx, fy, fw, fh + 30, 14); g.fill(); g.restore();
      g.fillStyle = '#3b2f33'; for (let d = 0; d < 3; d++) { g.beginPath(); g.arc(fx + 22 + d * 18, fy + 15, 5, 0, 7); g.fill(); }
      g.save(); rr(fx, fy + 30, fw, fh, 10); g.clip();
      const dw = fw * zoom; g.drawImage(img, 0, 0, img.width, img.height * 0.80, fx - (dw - fw) / 2, fy + 30, dw, fh * zoom); g.restore();
      const ty = fy + fh + 30 + 30;
      g.font = `600 15px ${FONT}`; g.fillStyle = '#e7c9d0'; g.fillText(`${spec.stepWord} ${i + 1} / ${spec.scenes.length}`, fx, ty);
      g.font = `700 28px ${FONT}`; g.fillStyle = '#f5f2ec'; g.fillText(s.hi, fx, ty + 36);
      g.font = `400 18px ${FONT}`; g.fillStyle = '#c2b8ba'; g.fillText(s.en, fx, ty + 64);
    }
    // progress
    const n = spec.scenes.length, bw = 50, gap = 8, bx = phone ? (W - n * (bw + gap) + gap) / 2 : W - 80 - n * (bw + gap) + gap, by = H - 12;
    for (let k = 0; k < n; k++) {
      g.fillStyle = 'rgba(245,242,236,.18)'; rr(bx + k * (bw + gap), by, bw, 4, 2); g.fill();
      const f = k < i ? 1 : k === i ? Math.min(1, local / SCENE) : 0;
      if (f > 0) { g.fillStyle = '#f5f2ec'; rr(bx + k * (bw + gap), by, bw * f, 4, 2); g.fill(); }
    }
    g.globalAlpha = 1;
  }
  function frame(t) {
    g.globalAlpha = 1; background();
    const fadeIn = (x) => Math.max(0, Math.min(1, x / FADE));
    if (t < TITLE) { card(Math.min(1, (TITLE - t) / FADE, fadeIn(t + FADE)), spec.title); return; }
    const st = t - TITLE, i = Math.floor(st / SCENE);
    if (i < spec.scenes.length) {
      const local = st - i * SCENE;
      scene(i, local, Math.min(fadeIn(local), Math.max(0, Math.min(1, (SCENE - local) / FADE)) || 1));
      return;
    }
    card(fadeIn(st - spec.scenes.length * SCENE), spec.end);
  }

  frame(phone ? TITLE + 0.6 : 0.9);
  const poster = canvas.toDataURL('image/jpeg', 0.84);
  const stream = canvas.captureStream(FPS);
  const mime = ['video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm'].find(m => MediaRecorder.isTypeSupported(m));
  const rec = new MediaRecorder(stream, { mimeType: mime, videoBitsPerSecond: 420000 });
  const chunks = []; rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
  const done = new Promise(r => rec.onstop = r);
  rec.start(1000);
  const t0 = performance.now();
  await new Promise(resolve => {
    const timer = setInterval(() => {
      const t = (performance.now() - t0) / 1000;
      if (t >= total) { clearInterval(timer); resolve(); return; }
      frame(t);
    }, 1000 / FPS);
  });
  rec.stop(); await done;
  const blob = new Blob(chunks, { type: 'video/webm' });
  const b64 = await new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result.split(',')[1]); fr.readAsDataURL(blob); });
  window.__result = { video: b64, poster: poster.split(',')[1], seconds: total, mime };
  canvas.remove();
};
"""


def _vint(data: bytes, pos: int, strip_marker: bool) -> tuple[int, int]:
    first_byte = data[pos]
    length = 1
    while length <= 8 and not first_byte & (0x80 >> (length - 1)):
        length += 1
    value = first_byte & ((0xFF >> length) if strip_marker else 0xFF)
    for b in data[pos + 1:pos + length]:
        value = (value << 8) | b
    return value, length


def with_duration(data: bytes, seconds: float) -> bytes:
    """MediaRecorder writes WebM without a Duration, so players show no length and seek badly.
    Add Segment > Info > Duration (milliseconds at the default 1 ms timecode scale)."""
    import struct
    seg = data.find(bytes.fromhex("18538067"))
    if seg < 0:
        return data
    _, size_len = _vint(data, seg + 4, True)
    pos = seg + 4 + size_len
    while pos < len(data) - 8:
        elem_id, id_len = _vint(data, pos, False)
        size, s_len = _vint(data, pos + id_len, True)
        body = pos + id_len + s_len
        if elem_id == 0x1549A966:  # Info
            info = data[body:body + size]
            if bytes.fromhex("4489") in info:
                return data
            duration = bytes.fromhex("448988") + struct.pack(">d", seconds * 1000.0)
            new_info = info + duration
            new_size = bytes.fromhex("01") + len(new_info).to_bytes(7, "big")
            return data[:pos] + data[pos:pos + id_len] + new_size + new_info + data[body + size:]
        if elem_id == 0x1F43B675:  # first Cluster: no Info found before the media
            return data
        pos = body + size
    return data


async def render(page, spec: dict, out_id: str) -> float:
    await page.js("window.__result = null")
    await page.js(f"void window.renderWalkthrough({json.dumps(spec)}).catch(error => window.__renderError = String(error))")
    deadline = time.time() + 180
    while time.time() < deadline:
        await asyncio.sleep(1.5)
        error = await page.js("window.__renderError")
        if error:
            raise RuntimeError(f"Rendering {out_id}: {error}")
        if await page.js("Boolean(window.__result)"):
            break
    else:
        raise SystemExit(f"rendering {out_id} timed out")
    meta = await page.js("({ seconds: window.__result.seconds, mime: window.__result.mime, size: window.__result.video.length })")
    video, poster = "", ""
    for key in ("video", "poster"):
        size = await page.js(f"window.__result.{key}.length")
        parts = []
        for start in range(0, size, 4_000_000):
            parts.append(await page.js(f"window.__result.{key}.slice({start}, {start + 4_000_000})"))
        if key == "video":
            video = "".join(parts)
        else:
            poster = "".join(parts)
    VIDEOS.mkdir(parents=True, exist_ok=True)
    (VIDEOS / f"{out_id}.webm").write_bytes(with_duration(base64.b64decode(video), meta["seconds"]))
    (VIDEOS / f"{out_id}.jpg").write_bytes(base64.b64decode(poster))
    if spec["layout"] == "phone":
        write_captions(spec, out_id)
    print(f"  {out_id}.webm  {len(video) * 3 // 4 // 1024} KB  {meta['seconds']:.1f}s  {meta['mime']}")
    return meta["seconds"]


def write_captions(spec: dict, video_id: str) -> None:
    def stamp(seconds: float) -> str:
        minutes, remainder = divmod(round(seconds * 1000), 60_000)
        whole_seconds, milliseconds = divmod(remainder, 1000)
        return f"00:{minutes:02d}:{whole_seconds:02d}.{milliseconds:03d}"

    for idx, lang in enumerate(("hi", "en")):
        steps = [spec["title"][idx], *(scene[lang] for scene in spec["scenes"]), spec["end"][idx]]
        bounds = [0, *(2.6 + i * spec["sceneSeconds"] for i in range(len(steps) - 1)),
                  5.2 + (len(steps) - 2) * spec["sceneSeconds"]]
        cues = [f"{stamp(bounds[i])} --> {stamp(bounds[i + 1])} line:92%\n{caption}" for i, caption in enumerate(steps)]
        (VIDEOS / f"{video_id}.{lang}.vtt").write_text("WEBVTT\n\n" + "\n\n".join(cues) + "\n", encoding="utf-8")


# ----------------------------------------------------------------------------- scenarios
FILED_TEXT = "गोमती नगर वार्ड 12, ज़िला लखनऊ में हैंडपंप/पानी की सप्लाई 5 दिन से बंद है। लगभग 40 परिवार परेशान हैं।"


async def citizen_scenes(s: Shooter) -> dict:
    await s.viewport(*PHONE)
    await s.go("/")
    await s.p.js("localStorage.setItem('sanket.locale', 'hi')")
    await s.go("/")
    home = await s.shot()
    await s.scroll_to("#services", 70)
    templates = await s.shot()
    await s.go("/intake?template=water")
    template = await s.shot()
    await s.type("#grievance-text", FILED_TEXT)
    await asyncio.sleep(3.0)
    await s.scroll_to("#grievance-text", 90)
    filled = await s.shot()
    if not await s.click_text("शिकायत भेजें"):
        raise RuntimeError("The filing form could not be submitted.")
    for _ in range(40):
        await asyncio.sleep(0.5)
        ticket = await s.p.js("document.querySelector('a[href^=\"/track/SANKET-\"]')?.getAttribute('href')?.split('/').pop()")
        if ticket:
            break
    else:
        raise RuntimeError("The filing receipt was not displayed.")
    await wait_processed(s)
    await s.p.js("window.scrollTo(0, 0)")
    receipt = await s.shot()
    if ARGS.video_id == "file-complaint":
        return locals()
    await s.click_text("इस डिवाइस पर सेव करें")
    await s.go("/my-complaints")
    account_start = await s.shot()
    await s.type("#citizen-login-ticket", ticket)
    await s.click_text("आगे बढ़ें")
    if not await s.p.wait_text("कोड भेजें"):
        raise RuntimeError("Mobile verification was not displayed.")
    account_verify = await s.shot()
    # The app under capture runs with delivery off. Requests go to its demo outbox.
    channels = ui.api("GET", f"/track/{ticket}/channels")
    if not channels["demo_outbox"] or channels["whatsapp_live"] or channels["sms_live"]:
        raise RuntimeError("Run the recorder with the demo outbox on and real delivery disabled.")
    phone = "9999900042"
    await s.type("#citizen-verification-phone", phone)
    await s.p.js("document.querySelector('#verify-mobile input[type=checkbox]').click()")
    if not await s.click_text("कोड भेजें") or not await s.wait_for('[autocomplete="one-time-code"]'):
        raise RuntimeError("The one-time code was not requested.")
    outbox = ui.api("GET", f"/dev/outbox?phone={phone}")["items"]
    code = next((match.group(1) for msg in reversed(outbox) if msg["direction"] == "out" and ticket in msg["text"]
                 and (match := re.search(r"verification code is (\d{6})", msg["text"]))), None)
    if not code:
        raise RuntimeError("No demo verification message found for this ticket.")
    await s.type('[autocomplete="one-time-code"]', code)
    await s.click_text("सत्यापित करें")
    if not await s.wait_for('[data-testid="otp-verified"]'):
        raise RuntimeError("The mobile verification did not succeed.")
    await s.p.js("document.getElementById('verify-mobile').scrollIntoView()")
    account_continue = await s.shot()
    await s.click_text("मेरी शिकायतें देखें", "a")
    if not await s.p.wait_text("सत्यापित मोबाइल"):
        raise RuntimeError("The linked complaints list was not displayed.")
    account_done = await s.shot()

    resolved, closed = first("resolved"), first("closed")
    await s.go("/track")
    await s.type("#track-ticket", resolved["ticket_id"])
    track_empty = await s.shot()
    await s.go(f"/track/{resolved['ticket_id']}")
    track = await s.shot()
    await s.p.js("window.scrollTo(0, document.body.scrollHeight * 0.32)")
    await asyncio.sleep(0.6)
    question = await s.shot()
    await s.go(f"/track/{closed['ticket_id']}")
    closed_shot = await s.shot()

    open_ticket = first("abstained")["ticket_id"]
    await s.go("/sahayak")
    sahayak_empty = await s.shot()
    await s.go(f"/sahayak/{open_ticket}")
    sahayak = await s.shot()
    await s.scroll_to(".sahayak-ideas", 220)
    ideas = await s.shot()
    return locals()


async def officer_scenes(s: Shooter) -> dict:
    await s.viewport(*DESKTOP)
    held = first("abstained")
    await s.go("/dashboard", 3)
    queue = await s.shot()
    await s.go(f"/dashboard/{held['id']}", 3)
    detail = await s.shot()
    await s.p.js("window.scrollTo(0, document.body.scrollHeight * 0.30)")
    await asyncio.sleep(0.8)
    second_key = await s.shot()
    candidates = ui.api("GET", "/grievances?status=auto_routed&limit=100")["items"]
    routed = next((g for g in candidates if g.get("department_code") == "JAL_NIGAM" and "pump" in (g.get("category") or "").lower()),
                  next((g for g in candidates if g.get("department_code") == "JAL_NIGAM"), candidates[0]))
    await s.go(f"/dashboard/{routed['id']}", 3)
    await s.scroll_to("#resolution-note", 300)
    await s.type("#resolution-note", "Handpump at the village in Chinhat block was repaired on 6 Dec by JE Verma; new washer and pipe fitted, water flow tested. Ref JN/2231.")
    await asyncio.sleep(2.0)
    reply = await s.shot()
    await s.go("/loops", 3)
    loops = await s.shot()
    return locals()


async def manual_shots(s: Shooter) -> None:
    MANUAL.mkdir(parents=True, exist_ok=True)
    w, h, _ = MANUAL_VIEW
    scale = 780 / w
    await s.viewport(w, h, 1)
    await s.go("/")
    await s.p.js("localStorage.setItem('sanket.locale', 'hi')")
    resolved, held = first("resolved"), first("abstained")
    jobs = [
        ("intake", "/intake?template=water", "#grievance-text", True),
        ("track", f"/track/{held['ticket_id']}", "section[aria-label='Complaint status']", False),
        ("confirm", f"/track/{resolved['ticket_id']}", "section[aria-label='Complaint status']", False),
        ("sahayak", f"/sahayak/{held['ticket_id']}", "main", False),
    ]
    for name, path, selector, fill in jobs:
        await s.go(path, 2.5)
        if fill:
            await s.type("#grievance-text", FILED_TEXT)
            await asyncio.sleep(3)
        (MANUAL / f"{name}.jpg").write_bytes(await s.clip(selector, w, round(520 / scale), scale))
        print(f"  manual/{name}.jpg")

    # The receipt needs a real filing (one synthetic ticket in the demo database).
    await s.go("/intake?template=water", 2.5)
    await s.type("#grievance-text", FILED_TEXT)
    await asyncio.sleep(2.5)
    await s.click_text("शिकायत भेजें")
    for _ in range(40):
        await asyncio.sleep(0.5)
        if await s.p.js("document.body.innerText.includes('SANKET-2026-')"):
            break
    await wait_processed(s)
    (MANUAL / "receipt.jpg").write_bytes(await s.clip("main", w, round(520 / scale), scale))
    print("  manual/receipt.jpg")

    dw, dh = 1280, 853
    await s.viewport(dw, 900, 1)
    for name, path in (("officer-queue", "/dashboard"), ("officer-detail", f"/dashboard/{held['id']}")):
        await s.go(path, 3)
        (MANUAL / f"{name}.jpg").write_bytes(await s.clip("main", dw, dh, 780 / dw))
        print(f"  manual/{name}.jpg")


async def main():
    proc = subprocess.Popen([ui.EDGE, "--headless=new", f"--remote-debugging-port={ui.PORT}",
                             f"--user-data-dir={ui.PROFILE}", "--no-first-run", "--disable-extensions",
                             "--hide-scrollbars", "--autoplay-policy=no-user-gesture-required", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(40):
            try:
                tabs = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{ui.PORT}/json/list").read())
                target = next(t for t in tabs if t["type"] == "page")
                break
            except Exception:
                time.sleep(0.3)
        async with websockets.connect(target["webSocketDebuggerUrl"], max_size=256 * 2**20, ping_interval=None) as ws:
            page = ui.Page(ws)
            reader = asyncio.create_task(page.reader())
            await page.send("Page.enable")
            await page.send("Runtime.enable")
            s = Shooter(page)

            if not ARGS.video_id and ARGS.only in (None, "manual"):
                print("user-guide screenshots")
                await manual_shots(s)

            if ARGS.only in (None, "videos"):
                c, o = {}, {}
                if ARGS.video_id != "officer":
                    print("capturing citizen steps")
                    c = await citizen_scenes(s)
                if ARGS.video_id in (None, "officer"):
                    print("capturing officer steps")
                    o = await officer_scenes(s)
                await page.send("Emulation.setDeviceMetricsOverride", width=1280, height=720, deviceScaleFactor=1, mobile=False)
                await page.goto("/privacy")  # any same-origin page; the renderer draws its own canvas
                await asyncio.sleep(1.5)
                await page.js(RENDERER)
                step = "क़दम · Step"
                end = ["टिकट नंबर संभालकर रखें", "Keep your ticket number · Helpline 1076", "SANKET · उत्तर प्रदेश जनसुनवाई सहायता"]
                specs = {
                    "file-complaint": lambda: dict(layout="phone", sceneSeconds=6.2, stepWord=step, end=end,
                        title=["शिकायत कैसे दर्ज करें", "How to file a complaint"],
                        scenes=[
                            dict(image=c["home"], hi="“शिकायत दर्ज करें” दबाएँ", en="Press “File a complaint”"),
                            dict(image=c["templates"], hi="या समस्या का प्रकार चुनें", en="Or pick the kind of problem"),
                            dict(image=c["template"], hi="[ ] वाली खाली जगहें भरें", en="Fill in the [ ] blanks"),
                            dict(image=c["filled"], hi="देखें शिकायत किस विभाग को जाएगी", en="See which department it goes to"),
                            dict(image=c["receipt"], hi="टिकट नंबर संभालकर रखें", en="Keep your ticket number"),
                        ]),
                    "track-and-confirm": lambda: dict(layout="phone", sceneSeconds=6.2, stepWord=step, end=end,
                        title=["स्थिति देखें और पुष्टि करें", "Track and confirm the fix"],
                        scenes=[
                            dict(image=c["track_empty"], hi="टिकट नंबर डालें", en="Enter your ticket number"),
                            dict(image=c["track"], hi="शिकायत कहाँ है, एक नज़र में", en="See where it is at a glance"),
                            dict(image=c["question"], hi="जवाब पढ़ें: हल हुई या नहीं?", en="Read the reply: fixed or not?"),
                            dict(image=c["closed_shot"], hi="आपकी पुष्टि से ही बंद", en="It closes only when you confirm"),
                        ]),
                    "sahayak": lambda: dict(layout="phone", sceneSeconds=6.2, stepWord=step, end=end,
                        title=["सहायक से बात करें", "Talk to Sahayak"],
                        scenes=[
                            dict(image=c["sahayak_empty"], hi="“सहायक” में टिकट नंबर डालें", en="Enter your ticket in “Sahayak”"),
                            dict(image=c["sahayak"], hi="“सहायक से बात करें” दबाएँ", en="Press “Talk to Sahayak”"),
                            dict(image=c["ideas"], hi="बोलकर पूछें: कब तक, आगे क्या", en="Ask by voice: when, what next"),
                        ]),
                    "my-complaints": lambda: dict(layout="phone", sceneSeconds=6.2, stepWord=step, end=end,
                        title=["मेरी शिकायतें कैसे देखें", "How to view My complaints"],
                        scenes=[
                            dict(image=c["account_start"], hi="मेरी शिकायतें खोलें और टिकट नंबर डालें", en="Open My complaints and enter a ticket"),
                            dict(image=c["account_verify"], hi="अपना मोबाइल नंबर कोड से सत्यापित करें", en="Verify your mobile number with a code"),
                            dict(image=c["account_continue"], hi="मेरी शिकायतें देखें चुनें", en="Select View my complaints"),
                            dict(image=c["account_done"], hi="टिकट की प्रगति और अगला कदम देखें", en="See the status and next steps for your tickets"),
                        ]),
                    "officer": lambda: dict(layout="browser", sceneSeconds=6.6, stepWord=step,
                        end=["हर कार्रवाई ऑडिट में दर्ज", "Every action is audited", "SANKET · अधिकारी कार्यक्षेत्र"],
                        title=["अधिकारी: सूची से समाधान तक", "Officers: from queue to resolution"],
                        scenes=[
                            dict(image=o["queue"], hi="समीक्षा वाली शिकायतें सबसे ऊपर", en="Review cases come first"),
                            dict(image=o["detail"], hi="AI ने विभाग क्यों चुना, यह देखें", en="See why the AI chose a department"),
                            dict(image=o["second_key"], hi="दूसरी कुंजी स्वतंत्र रूप से जाँचती है", en="A second key checks independently"),
                            dict(image=o["reply"], hi="ठोस जवाब लिखें: क्या, कब, किसने", en="Write a specific reply: what, when, who"),
                            dict(image=o["loops"], hi="देर वाली शिकायतें अपने आप ऊपर जाती हैं", en="Late complaints escalate automatically"),
                        ]),
                }
                print("rendering videos (real time)")
                for vid in ([ARGS.video_id] if ARGS.video_id else specs):
                    await render(page, specs[vid](), vid)
            reader.cancel()
    finally:
        proc.terminate()
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)


if __name__ == "__main__":
    asyncio.run(main())
