"use client";

import { useCallback, useEffect, useRef, useState, type CSSProperties, type FormEvent } from "react";
import {
  ApiError,
  sahayakTurn,
  startSahayak,
  type SahayakHistoryTurn,
  type SahayakStartResponse,
} from "@/lib/api";
import {
  getRecognizerCtor,
  RECOGNITION_ERROR_TEXT,
  speak,
  stopSpeaking,
  type Recognizer,
} from "@/lib/speech";
import { Button } from "./Button";

export interface SahayakAgentProps {
  ticketId: string;
  /** Start the call as soon as the component mounts (after a click elsewhere, so audio may play). */
  autoStart?: boolean;
}

type Phase = "idle" | "connecting" | "speaking" | "listening" | "thinking" | "waiting" | "ended";
type Lang = "hi" | "en";

interface Bubble {
  role: "user" | "assistant";
  content: string;
  noteAdded?: boolean;
}

const PHASE_TEXT: Record<Phase, string> = {
  idle: "कॉल शुरू करें · Start a call",
  connecting: "जुड़ रहे हैं… · Connecting…",
  speaking: "सहायक बोल रहा है · Sahayak is speaking",
  listening: "सुन रहे हैं, बोलिए… · Listening, please speak…",
  thinking: "सोच रहे हैं… · Thinking…",
  waiting: "माइक दबाकर बोलें या लिखें · Tap the mic or type",
  ended: "कॉल समाप्त · Call ended",
};

const card: CSSProperties = {
  backgroundColor: "var(--bg-surface)",
  border: "1px solid var(--accent-primary-border)",
  borderRadius: "var(--radius-md)",
  padding: 20,
  display: "grid",
  gap: 14,
  boxShadow: "var(--shadow-soft)",
};

function fmtTimer(s: number): string {
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

/**
 * SANKET Sahayak 24x7: a voice call with an AI assistant about one complaint.
 *
 * Half-duplex: the assistant speaks, then listens for one utterance, then answers. Tapping
 * the mic while it speaks interrupts it (barge-in). Typing works everywhere, including
 * browsers without speech recognition.
 */
export function SahayakAgent({ ticketId, autoStart = false }: SahayakAgentProps) {
  const [phase, setPhase] = useState<Phase>("idle");
  const [info, setInfo] = useState<SahayakStartResponse | null>(null);
  const [bubbles, setBubbles] = useState<Bubble[]>([]);
  const [interim, setInterim] = useState("");
  const [lang, setLang] = useState<Lang>("hi");
  const [voiceOn, setVoiceOn] = useState(true);
  const [handsFree, setHandsFree] = useState(true);
  const [typed, setTyped] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [seconds, setSeconds] = useState(0);
  const [canListen, setCanListen] = useState(true);

  // Refs so async callbacks see the live call, not the render they were created in.
  const callRef = useRef(0);
  const phaseRef = useRef<Phase>("idle");
  const historyRef = useRef<SahayakHistoryTurn[]>([]);
  const recRef = useRef<Recognizer | null>(null);
  const settingsRef = useRef({ lang, voiceOn, handsFree });
  settingsRef.current = { lang, voiceOn, handsFree };
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const autoStarted = useRef(false);

  const setPhaseBoth = (p: Phase) => {
    phaseRef.current = p;
    setPhase(p);
  };
  const live = () => phaseRef.current !== "idle" && phaseRef.current !== "ended";

  useEffect(() => {
    setCanListen(getRecognizerCtor() !== null);
    // Voices load asynchronously in Chrome/Edge; touching the list starts loading.
    if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.getVoices();
    return () => {
      callRef.current += 1;
      // A remount (React StrictMode in development) must be able to auto-start again.
      autoStarted.current = false;
      phaseRef.current = "idle";
      recRef.current?.abort();
      stopSpeaking();
    };
  }, []);

  useEffect(() => {
    if (phase === "idle" || phase === "ended" || phase === "connecting") return;
    const t = window.setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => window.clearInterval(t);
  }, [phase]);

  useEffect(() => {
    if (!voiceOn) stopSpeaking();
  }, [voiceOn]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [bubbles, interim]);

  const push = (b: Bubble) => {
    setBubbles((prev) => [...prev, b]);
    historyRef.current = [...historyRef.current, { role: b.role, content: b.content }].slice(-20);
  };

  const stopListening = () => {
    recRef.current?.abort();
    recRef.current = null;
    setInterim("");
  };

  // Declared below; referenced through a ref to keep the speak → listen → answer loop simple.
  const sendRef = useRef<(text: string) => Promise<void>>(async () => undefined);

  const listen = useCallback(() => {
    const call = callRef.current;
    const Ctor = getRecognizerCtor();
    if (!Ctor || !live()) {
      if (live()) setPhaseBoth("waiting");
      return;
    }
    stopSpeaking();
    stopListening();
    const rec = new Ctor();
    rec.lang = settingsRef.current.lang === "hi" ? "hi-IN" : "en-IN";
    rec.continuous = false;
    rec.interimResults = true;
    let heard = "";
    rec.onresult = (ev) => {
      let pending = "";
      for (let i = ev.resultIndex; i < ev.results.length; i += 1) {
        const r = ev.results[i];
        if (r.isFinal) heard = `${heard} ${r[0].transcript}`.trim();
        else pending += r[0].transcript;
      }
      setInterim(pending || heard);
    };
    rec.onerror = (ev) => {
      if (ev.error === "not-allowed" || ev.error === "service-not-allowed" || ev.error === "audio-capture") {
        setCanListen(false); // no microphone: continue the call by typing
      }
      if (ev.error !== "no-speech" && ev.error !== "aborted") {
        setError(RECOGNITION_ERROR_TEXT[ev.error] ?? `Speech recognition stopped (${ev.error}).`);
      }
    };
    rec.onend = () => {
      if (recRef.current === rec) recRef.current = null;
      setInterim("");
      if (call !== callRef.current || phaseRef.current !== "listening") return;
      if (heard) void sendRef.current(heard);
      else setPhaseBoth("waiting");
    };
    try {
      rec.start();
      recRef.current = rec;
      setError(null);
      setPhaseBoth("listening");
    } catch {
      setPhaseBoth("waiting");
    }
  }, []);

  const say = useCallback(
    async (text: string, replyLang: Lang, then: "listen" | "end" | "wait") => {
      const call = callRef.current;
      const spoke = settingsRef.current.voiceOn;
      if (spoke) {
        setPhaseBoth("speaking");
        await speak(text, replyLang);
      }
      if (call !== callRef.current || phaseRef.current === "ended") return;
      // While speaking, the citizen may have tapped the mic or typed: they now lead.
      if (spoke && phaseRef.current !== "speaking") return;
      if (then === "end") {
        setPhaseBoth("ended");
        return;
      }
      if (then === "listen" && settingsRef.current.handsFree && canListen) listen();
      else setPhaseBoth("waiting");
    },
    [canListen, listen]
  );

  const send = useCallback(
    async (text: string) => {
      const message = text.trim().slice(0, 500);
      if (!message || !live()) return;
      const call = callRef.current;
      stopListening();
      stopSpeaking();
      const history = historyRef.current;
      push({ role: "user", content: message });
      setPhaseBoth("thinking");
      try {
        const turn = await sahayakTurn(ticketId, message, history);
        if (call !== callRef.current) return;
        setError(null);
        push({ role: "assistant", content: turn.reply, noteAdded: turn.note_added });
        const replyLang: Lang = turn.language === "en" ? "en" : "hi";
        await say(turn.reply, replyLang, turn.intent === "bye" ? "end" : "listen");
      } catch (err) {
        if (call !== callRef.current) return;
        setError(err instanceof ApiError ? err.message : "Sahayak is unreachable. Please try again.");
        setPhaseBoth("waiting");
      }
    },
    [say, ticketId]
  );
  sendRef.current = send;

  const startCall = useCallback(async () => {
    callRef.current += 1;
    const call = callRef.current;
    historyRef.current = [];
    setBubbles([]);
    setSeconds(0);
    setError(null);
    setPhaseBoth("connecting");
    try {
      const data = await startSahayak(ticketId);
      if (call !== callRef.current) return;
      setInfo(data);
      push({ role: "assistant", content: data.greeting });
      await say(data.greeting, "hi", "listen");
    } catch (err) {
      if (call !== callRef.current) return;
      setPhaseBoth("idle");
      setError(
        err instanceof ApiError && err.statusCode === 404
          ? "इस नंबर की कोई शिकायत नहीं मिली · No complaint with this ticket number."
          : "Sahayak is unreachable. Please try again."
      );
    }
  }, [say, ticketId]);

  const endCall = () => {
    callRef.current += 1;
    stopListening();
    stopSpeaking();
    setPhaseBoth("ended");
  };

  const onMic = () => {
    if (phase === "listening") {
      recRef.current?.stop(); // finish this utterance now
      return;
    }
    listen(); // also interrupts the assistant if it is speaking
  };

  const onTyped = (e: FormEvent) => {
    e.preventDefault();
    const t = typed;
    setTyped("");
    void send(t);
  };

  useEffect(() => {
    if (autoStart && !autoStarted.current) {
      autoStarted.current = true;
      void startCall();
    }
  }, [autoStart, startCall]);

  const inCall = phase !== "idle" && phase !== "ended";
  const notes = bubbles.filter((b) => b.noteAdded).length;
  const engineLabel = info ? (info.engine === "offline" ? "Offline engine" : `AI · ${info.engine}`) : null;
  const suggestions = info?.suggestions[lang] ?? [];

  return (
    <section style={card} aria-label="SANKET Sahayak call">
      <div style={{ display: "flex", alignItems: "center", gap: 14, flexWrap: "wrap" }}>
        <VoiceOrb phase={phase} />
        <div style={{ display: "grid", gap: 2, flex: "1 1 200px" }}>
          <strong style={{ fontSize: "1.0625rem" }}>SANKET सहायक · 24×7 AI helpline</strong>
          <span role="status" style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
            {PHASE_TEXT[phase]}
            {inCall || phase === "ended" ? ` · ${fmtTimer(seconds)}` : ""}
          </span>
        </div>
        {engineLabel && (
          <span
            title="Which engine answers: the configured AI model, or the built-in offline engine"
            style={{
              padding: "3px 10px",
              borderRadius: "var(--radius-pill)",
              backgroundColor: "var(--accent-primary-soft)",
              color: "var(--accent-primary)",
              fontSize: "0.75rem",
              fontWeight: 600,
            }}
          >
            {engineLabel}
          </span>
        )}
      </div>

      {info && (
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", fontSize: "0.75rem", color: "var(--text-muted)" }}>
          <span>{info.ticket_id}</span>
          {info.department_name && <span>· {info.department_name}</span>}
          {info.district && <span>· {info.district}</span>}
          {info.due_on_hi && <span>· समय-सीमा {info.due_on_hi}</span>}
          {info.overdue && <span style={{ color: "var(--status-reopened)", fontWeight: 700 }}>· समय-सीमा पार</span>}
        </div>
      )}

      {bubbles.length > 0 && (
        <div
          ref={scrollRef}
          aria-label="Call transcript"
          aria-live="polite"
          style={{ display: "grid", gap: 8, maxHeight: 340, overflowY: "auto", paddingRight: 4 }}
        >
          {bubbles.map((b, i) => (
            <div
              key={i}
              data-role={b.role}
              style={{
                justifySelf: b.role === "user" ? "end" : "start",
                maxWidth: "85%",
                padding: "8px 12px",
                borderRadius: 12,
                fontSize: "0.9375rem",
                lineHeight: 1.5,
                backgroundColor: b.role === "user" ? "var(--accent-primary-soft)" : "var(--bg-canvas)",
                border: "1px solid var(--border-subtle)",
              }}
            >
              {b.content}
              {b.noteAdded && (
                <div style={{ marginTop: 4, fontSize: "0.75rem", color: "var(--status-resolved)", fontWeight: 600 }}>
                  ✓ अधिकारी के लिए जोड़ा गया · Added for the officer
                </div>
              )}
            </div>
          ))}
          {interim && (
            <div style={{ justifySelf: "end", fontSize: "0.875rem", color: "var(--text-muted)", fontStyle: "italic" }}>
              {interim}…
            </div>
          )}
        </div>
      )}

      {error && (
        <p role="alert" style={{ margin: 0, fontSize: "0.8125rem", color: "var(--status-reopened)" }}>
          {error}
        </p>
      )}

      {!inCall ? (
        <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
          <Button onClick={() => void startCall()} size="lg">
            📞 {phase === "ended" ? "फिर से कॉल करें · Call again" : "सहायक से बात करें · Talk to Sahayak"}
          </Button>
          {phase === "ended" && (
            <span style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
              {fmtTimer(seconds)} · {notes > 0 ? `${notes} जानकारी अधिकारी तक पहुँची · ${notes} detail(s) sent to the officer` : "धन्यवाद · Thank you"}
            </span>
          )}
        </div>
      ) : (
        <>
          <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
            {canListen && (
              <Button
                variant={phase === "listening" ? "destructive" : "primary"}
                onClick={onMic}
                disabled={phase === "connecting" || phase === "thinking"}
                aria-label={phase === "listening" ? "Stop listening" : "Speak"}
              >
                {phase === "listening" ? "■ बस · Done" : phase === "speaking" ? "✋ बीच में बोलें · Interrupt" : "🎙 बोलें · Speak"}
              </Button>
            )}
            <Button variant="destructive" onClick={endCall}>
              कॉल समाप्त · End call
            </Button>
            <div role="group" aria-label="Language" style={{ display: "inline-flex", gap: 4 }}>
              {(["hi", "en"] as const).map((l) => (
                <button
                  key={l}
                  type="button"
                  onClick={() => setLang(l)}
                  aria-pressed={lang === l}
                  style={chip(lang === l)}
                >
                  {l === "hi" ? "हिंदी" : "English"}
                </button>
              ))}
            </div>
            <button type="button" onClick={() => setVoiceOn((v) => !v)} aria-pressed={voiceOn} style={chip(voiceOn)}>
              {voiceOn ? "🔊 आवाज़ · Voice on" : "🔇 Voice off"}
            </button>
            {canListen && (
              <button type="button" onClick={() => setHandsFree((v) => !v)} aria-pressed={handsFree} style={chip(handsFree)}>
                Hands-free
              </button>
            )}
          </div>

          {suggestions.length > 0 && (
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              {suggestions.map((s) => (
                <button
                  key={s}
                  type="button"
                  disabled={phase === "thinking"}
                  onClick={() => void send(s)}
                  style={{ ...chip(false), fontSize: "0.8125rem" }}
                >
                  {s}
                </button>
              ))}
            </div>
          )}

          <form onSubmit={onTyped} style={{ display: "flex", gap: 8 }}>
            <input
              aria-label="Message to Sahayak"
              value={typed}
              maxLength={500}
              onChange={(e) => setTyped(e.target.value)}
              placeholder={lang === "hi" ? "यहाँ लिखें, जैसे: कब तक हल होगी?" : "Type, e.g. When will it be fixed?"}
              style={{
                flex: 1,
                minWidth: 0,
                backgroundColor: "var(--bg-canvas)",
                color: "var(--text-primary)",
                border: "1px solid var(--border-strong)",
                borderRadius: "var(--radius-sm)",
                padding: "9px 12px",
                fontSize: "0.9375rem",
                fontFamily: "inherit",
              }}
            />
            <Button type="submit" variant="secondary" disabled={!typed.trim() || phase === "thinking"}>
              भेजें · Send
            </Button>
          </form>
        </>
      )}

      <p style={{ margin: 0, fontSize: "0.75rem", color: "var(--text-muted)", lineHeight: 1.5 }}>
        यह एक AI सहायक है। आधार, फ़ोन नंबर या OTP न बताएँ। · This is an AI assistant that knows only your
        complaint's public status. Do not share Aadhaar, phone numbers or OTPs. Speech is recognised by your
        browser's speech service; anything you add is redacted before an officer sees it.
        {!canListen && " Voice input is unavailable here (it needs Edge or Chrome and microphone permission); you can type instead."}
      </p>
    </section>
  );
}

function chip(active: boolean): CSSProperties {
  return {
    padding: "5px 12px",
    borderRadius: "var(--radius-pill)",
    border: `1px solid ${active ? "var(--accent-primary-border)" : "var(--border-subtle)"}`,
    backgroundColor: active ? "var(--accent-primary-soft)" : "var(--bg-canvas)",
    color: active ? "var(--accent-primary)" : "var(--text-secondary)",
    fontSize: "0.8125rem",
    fontWeight: 600,
    cursor: "pointer",
    fontFamily: "inherit",
  };
}

/** Animated call indicator: bars move while someone is speaking. */
function VoiceOrb({ phase }: { phase: Phase }) {
  const active = phase === "speaking" || phase === "listening";
  const color =
    phase === "listening" ? "var(--status-resolved)" : phase === "ended" || phase === "idle" ? "var(--text-muted)" : "var(--accent-primary)";
  return (
    <div
      aria-hidden
      style={{
        width: 52,
        height: 52,
        borderRadius: "50%",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        gap: 3,
        border: `2px solid ${color}`,
        animation: phase === "thinking" || phase === "connecting" ? "sanket-pulse 1.2s ease-in-out infinite" : undefined,
      }}
    >
      {[0, 1, 2, 3].map((i) => (
        <span
          key={i}
          style={{
            width: 4,
            height: 22,
            borderRadius: 2,
            backgroundColor: color,
            transformOrigin: "center",
            transform: active ? undefined : "scaleY(0.28)",
            animation: active ? `sanket-wave-bar 0.9s ease-in-out ${i * 0.12}s infinite` : undefined,
          }}
        />
      ))}
    </div>
  );
}
