import { useEffect, useRef, useState, type CSSProperties } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components";
import { answerRingingCall, ApiError, fetchRingingCall, simulatePhoneStep } from "@/lib/api";
import { getRecognizerCtor, pickVoice, type Recognizer } from "@/lib/speech";

const DEMO_PHONE = "9000012345";

type Line = { who: "line" | "caller" | "note"; text: string };

interface Pending {
  action: string;
  kind: string; // "dtmf" | "speech" | "dtmf speech"
  numDigits: number;
  fallback: Element[]; // verbs Twilio runs if the caller says/presses nothing
}

const keyStyle: CSSProperties = {
  height: 48,
  fontSize: "1.25rem",
  fontWeight: 700,
  borderRadius: 12,
  border: "1px solid var(--border-strong)",
  background: "var(--bg-canvas)",
  color: "var(--text-primary)",
  cursor: "pointer",
};

const input: CSSProperties = {
  backgroundColor: "var(--bg-canvas)",
  color: "var(--text-primary)",
  border: "1px solid var(--border-strong)",
  borderRadius: "var(--radius-sm)",
  padding: "9px 11px",
  fontSize: "0.9375rem",
};

function newSid(): string {
  return `CASIM${Math.random().toString(16).slice(2)}${Date.now().toString(16)}`;
}

/**
 * Phone line simulator: a basic-phone citizen calling the SANKET helpline, in the browser.
 * Every step posts to the same IVR webhooks Twilio calls (/voice/twilio/*), so the demo is
 * the real flow: register a complaint by voice, hear the phone code, ask about status, and
 * press 1 or 2 when the department says it is fixed. Prompts are read aloud in Hindi.
 */
export default function PhoneDemoPage() {
  const [phone, setPhone] = useState(DEMO_PHONE);
  const [lines, setLines] = useState<Line[]>([]);
  const [pending, setPending] = useState<Pending | null>(null);
  const [digits, setDigits] = useState("");
  const [speech, setSpeech] = useState("");
  const [inCall, setInCall] = useState(false);
  const [speak, setSpeak] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [ringing, setRinging] = useState<{ ticket: string } | null>(null);
  const [listening, setListening] = useState(false);
  const call = useRef<{ sid: string; outbound: boolean }>({ sid: "", outbound: false });
  const endRef = useRef<HTMLDivElement>(null);
  const recRef = useRef<Recognizer | null>(null);
  const micSupported = getRecognizerCtor() !== null;

  // SANKET rings this number when an officer marks its complaint resolved (verification call).
  useEffect(() => {
    const digitsOnly = phone.replace(/\D/g, "");
    if (inCall || digitsOnly.length < 10) {
      setRinging(null);
      return;
    }
    let stop = false;
    const check = () =>
      fetchRingingCall(digitsOnly)
        .then((r) => !stop && setRinging(r.ringing ? { ticket: r.ticket_id ?? "" } : null))
        .catch(() => !stop && setRinging(null));
    check();
    const timer = window.setInterval(check, 3000);
    return () => {
      stop = true;
      window.clearInterval(timer);
    };
  }, [phone, inCall]);

  useEffect(() => () => recRef.current?.abort(), []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [lines]);

  const add = (l: Line) => setLines((prev) => [...prev, l]);

  const say = (text: string) => {
    add({ who: "line", text });
    if (speak && typeof window !== "undefined" && "speechSynthesis" in window) {
      const u = new SpeechSynthesisUtterance(text);
      u.lang = "hi-IN";
      const voice = pickVoice("hi");
      if (voice) u.voice = voice;
      u.rate = 1.05;
      window.speechSynthesis.speak(u);
    }
  };

  const baseForm = (): Record<string, string> => {
    const num = `+91${phone.replace(/\D/g, "").slice(-10)}`;
    return call.current.outbound
      ? { CallSid: call.current.sid, From: "+15005550006", To: num, Direction: "outbound-api" }
      : { CallSid: call.current.sid, From: num, To: "+15005550006", Direction: "inbound" };
  };

  const end = (why: string) => {
    setPending(null);
    setInCall(false);
    add({ who: "note", text: why });
  };

  /** Run TwiML verbs in order, as Twilio does; stop at a Gather and wait for the caller. */
  const run = async (verbs: Element[]): Promise<void> => {
    for (let i = 0; i < verbs.length; i++) {
      const v = verbs[i];
      const name = v.tagName;
      if (name === "Say") {
        say(v.textContent ?? "");
      } else if (name === "Gather") {
        Array.from(v.getElementsByTagName("Say")).forEach((s) => say(s.textContent ?? ""));
        setPending({
          action: v.getAttribute("action") ?? "",
          kind: v.getAttribute("input") ?? "dtmf",
          numDigits: Number(v.getAttribute("numDigits") ?? "0"),
          fallback: verbs.slice(i + 1),
        });
        setDigits("");
        return;
      } else if (name === "Redirect") {
        await post(v.textContent ?? "", {});
        return;
      } else if (name === "Hangup") {
        end("📴 Call ended by the line");
        return;
      } else if (name === "Dial") {
        end(`☎️ Transferring to an officer (${v.textContent})`);
        return;
      }
    }
    end("📴 Call ended");
  };

  const post = async (path: string, extra: Record<string, string>) => {
    setPending(null);
    try {
      const xml = await simulatePhoneStep(path, { ...baseForm(), ...extra });
      const doc = new DOMParser().parseFromString(xml, "application/xml");
      const root = doc.getElementsByTagName("Response")[0];
      await run(root ? Array.from(root.children) : []);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not reach the SANKET API.");
      end("📴 Call dropped");
    }
  };

  const dial = async (outbound: boolean) => {
    if (phone.replace(/\D/g, "").length < 10) {
      setError("Enter a 10-digit Indian mobile number.");
      return;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.cancel();
    call.current = { sid: newSid(), outbound };
    setLines([
      {
        who: "note",
        text: outbound
          ? "📲 SANKET is calling you (the reminder / feedback call)…"
          : "📞 Calling the SANKET helpline from a basic phone…",
      },
    ]);
    setInCall(true);
    await post("/voice/twilio/incoming", {});
  };

  /** Pick up SANKET's verification call (or decline it: reminders follow on day 2 and 4). */
  const pickUp = async (decline: boolean) => {
    const num = phone.replace(/\D/g, "");
    setRinging(null);
    try {
      const r = await answerRingingCall(num, decline);
      if (decline) {
        setLines([{ who: "note", text: `📵 Declined the call about ${r.ticket_id}. SANKET will remind on day 2 and day 4.` }]);
        return;
      }
      if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.cancel();
      call.current = { sid: newSid(), outbound: true };
      setLines([{ who: "note", text: `📲 SANKET is calling about ${r.ticket_id}: is it really fixed? Answer by voice or keypad.` }]);
      setInCall(true);
      await post(r.path, {});
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not reach the SANKET API.");
    }
  };

  /** Speak instead of typing (Web Speech API, hi-IN); the words fill the box, then "Say it". */
  const listen = () => {
    const Ctor = getRecognizerCtor();
    if (!Ctor) return;
    if (listening) {
      recRef.current?.stop();
      return;
    }
    const rec = new Ctor();
    rec.lang = "hi-IN";
    rec.continuous = false;
    rec.interimResults = true;
    rec.onresult = (ev) => {
      let text = "";
      for (let i = 0; i < ev.results.length; i++) text += ev.results[i][0].transcript;
      setSpeech(text.trim());
    };
    rec.onerror = (ev) => setError(`Microphone: ${ev.error}`);
    rec.onend = () => setListening(false);
    recRef.current = rec;
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    setListening(true);
    rec.start();
  };

  const press = async (key: string) => {
    if (!pending || !pending.kind.includes("dtmf")) return;
    if (pending.numDigits === 1) {
      add({ who: "caller", text: `⌨️ ${key}` });
      await post(pending.action, { Digits: key });
      return;
    }
    if (key === "#") {
      add({ who: "caller", text: `⌨️ ${digits}#` });
      await post(pending.action, { Digits: digits });
      return;
    }
    setDigits((d) => (d + key).slice(0, 12));
  };

  const talk = async () => {
    if (!pending || !pending.kind.includes("speech") || !speech.trim()) return;
    add({ who: "caller", text: `🗣️ ${speech.trim()}` });
    const said = speech.trim();
    setSpeech("");
    await post(pending.action, { SpeechResult: said, Confidence: "0.9" });
  };

  const silent = async () => {
    if (!pending) return;
    add({ who: "caller", text: "… (says nothing)" });
    await run(pending.fallback);
  };

  const hangUp = () => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.cancel();
    end("📴 You hung up");
  };

  return (
    <div style={{ display: "grid", gap: 16, maxWidth: 980 }}>
      <header style={{ display: "grid", gap: 4 }}>
        <h1 style={{ fontSize: "1.375rem", margin: 0 }}>Phone line simulator · बेसिक फ़ोन से शिकायत</h1>
        <p style={{ margin: 0, fontSize: "0.875rem", color: "var(--text-muted)" }}>
          A citizen with only a keypad phone and no internet. Every step goes to the real IVR webhooks
          that Twilio calls; receipts land in the <Link to="/demo/whatsapp">developer outbox</Link>, never on a
          real phone. Try: call → stay silent → describe the problem → press 1 → note the phone code. When an
          officer marks it resolved, SANKET rings this phone by itself: answer and say “हाँ, ठीक हो गया” or
          “नहीं, अभी भी खराब है” (or press 1 / 2).
        </p>
      </header>

      {error && (
        <div role="alert" style={{ color: "var(--status-reopened)", fontSize: "0.875rem" }}>
          {error}
        </div>
      )}

      <div style={{ display: "grid", gridTemplateColumns: "minmax(280px, 340px) 1fr", gap: 16, alignItems: "start" }}>
        <section
          aria-label="Phone"
          style={{
            border: "1px solid var(--border-strong)",
            borderRadius: 28,
            padding: 18,
            background: "var(--bg-surface)",
            display: "grid",
            gap: 12,
          }}
        >
          <label style={{ display: "grid", gap: 4, fontSize: "0.8125rem" }}>
            Caller&apos;s number
            <input
              style={{ ...input, fontFamily: "var(--font-mono)" }}
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              disabled={inCall}
              data-testid="sim-phone"
            />
          </label>
          {ringing && !inCall && (
            <div
              role="alertdialog"
              aria-label="Incoming call from SANKET"
              data-testid="sim-incoming"
              style={{
                display: "grid",
                gap: 10,
                padding: 14,
                borderRadius: 18,
                background: "var(--ink, #173e34)",
                color: "#fffef9",
                textAlign: "center",
                animation: "sim-ring 1s ease-in-out infinite alternate",
              }}
            >
              <style>{"@keyframes sim-ring{from{box-shadow:0 0 0 0 rgba(255,177,107,.7)}to{box-shadow:0 0 0 12px rgba(255,177,107,0)}}@media (prefers-reduced-motion: reduce){[data-testid=sim-incoming]{animation:none!important}}"}</style>
              <strong style={{ fontSize: "1.0625rem" }}>📞 संकेत कॉल कर रहा है · SANKET calling</strong>
              <span style={{ fontSize: "0.8125rem", opacity: 0.85 }}>
                {ringing.ticket} · क्या समस्या सच में हल हुई? / Is it really fixed?
              </span>
              <div style={{ display: "flex", gap: 8, justifyContent: "center" }}>
                <Button variant="primary" onClick={() => pickUp(false)} data-testid="sim-answer">
                  ✅ उठाएँ · Answer
                </Button>
                <Button variant="secondary" onClick={() => pickUp(true)} data-testid="sim-decline">
                  ❌ काटें · Decline
                </Button>
              </div>
            </div>
          )}
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            {!inCall ? (
              <>
                <Button variant="primary" onClick={() => dial(false)} data-testid="sim-call">
                  📞 Call helpline
                </Button>
                <Button variant="secondary" onClick={() => dial(true)} data-testid="sim-callme">
                  📲 SANKET calls me
                </Button>
              </>
            ) : (
              <Button variant="secondary" onClick={hangUp}>
                📴 Hang up
              </Button>
            )}
          </div>
          <div
            style={{
              fontFamily: "var(--font-mono)",
              fontSize: "1.25rem",
              minHeight: 32,
              textAlign: "center",
              letterSpacing: "0.15em",
            }}
          >
            {digits || (pending?.kind.includes("dtmf") ? "_" : "")}
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 8 }}>
            {["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"].map((k) => (
              <button
                key={k}
                type="button"
                style={{ ...keyStyle, opacity: pending?.kind.includes("dtmf") ? 1 : 0.45 }}
                onClick={() => press(k)}
                disabled={!pending?.kind.includes("dtmf")}
                data-testid={`key-${k === "#" ? "hash" : k === "*" ? "star" : k}`}
              >
                {k}
              </button>
            ))}
          </div>
          <div style={{ display: "grid", gap: 6 }}>
            <textarea
              aria-label="What the caller says"
              rows={3}
              style={{ ...input, resize: "vertical" }}
              placeholder={pending?.kind.includes("speech") ? "बोलिए… (type what the caller says)" : "—"}
              value={speech}
              onChange={(e) => setSpeech(e.target.value)}
              disabled={!pending?.kind.includes("speech")}
              data-testid="sim-speech"
            />
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              <Button
                variant="primary"
                onClick={talk}
                disabled={!pending?.kind.includes("speech") || !speech.trim()}
                data-testid="sim-say"
              >
                🗣️ Say it
              </Button>
              {micSupported && (
                <Button
                  variant="secondary"
                  onClick={listen}
                  disabled={!pending?.kind.includes("speech")}
                  data-testid="sim-mic"
                >
                  {listening ? "⏹️ Stop" : "🎙️ Speak"}
                </Button>
              )}
              <Button variant="secondary" onClick={silent} disabled={!pending} data-testid="sim-silent">
                🤐 Stay silent
              </Button>
            </div>
          </div>
          <label style={{ display: "flex", gap: 6, alignItems: "center", fontSize: "0.75rem", color: "var(--text-muted)" }}>
            <input type="checkbox" checked={speak} onChange={(e) => setSpeak(e.target.checked)} />
            Read prompts aloud (hi-IN voice)
          </label>
        </section>

        <section
          aria-label="Call transcript"
          data-testid="sim-transcript"
          style={{
            border: "1px solid var(--border-subtle)",
            borderRadius: "var(--radius-md)",
            background: "var(--bg-surface)",
            padding: 14,
            display: "grid",
            gap: 8,
            maxHeight: 560,
            overflowY: "auto",
          }}
        >
          {lines.length === 0 && (
            <span style={{ fontSize: "0.875rem", color: "var(--text-muted)" }}>
              Press “Call helpline” to start.
            </span>
          )}
          {lines.map((l, i) => (
            <div
              key={i}
              style={{
                justifySelf: l.who === "caller" ? "end" : l.who === "note" ? "center" : "start",
                maxWidth: "88%",
                padding: l.who === "note" ? "2px 8px" : "8px 12px",
                borderRadius: 12,
                fontSize: l.who === "note" ? "0.75rem" : "0.875rem",
                lineHeight: 1.5,
                color: l.who === "caller" ? "#fff" : l.who === "note" ? "var(--text-muted)" : "var(--text-primary)",
                background:
                  l.who === "caller" ? "#1f6f50" : l.who === "note" ? "transparent" : "var(--bg-canvas)",
                border: l.who === "line" ? "1px solid var(--border-subtle)" : "none",
              }}
            >
              {l.who === "line" ? `🔊 ${l.text}` : l.text}
            </div>
          ))}
          <div ref={endRef} />
        </section>
      </div>
    </div>
  );
}
