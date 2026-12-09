"use client";

import { useCallback, useEffect, useRef, useState, type CSSProperties, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Button } from "@/components";
import {
  ApiError,
  callMe,
  clearOutbox,
  fetchLinkedPhone,
  fetchOutbox,
  simulateMissedCall,
  simulateSms,
  simulateVoiceNote,
  simulateWhatsApp,
  type LinkedPhoneStatus,
  type OutboxItem,
} from "@/lib/api";
import { fmtTimeIN } from "@/lib/india";
import { getRecognizerCtor, type Recognizer } from "@/lib/speech";

const DEMO_PHONE = "9000012345";

const input: CSSProperties = {
  backgroundColor: "var(--bg-canvas)",
  color: "var(--text-primary)",
  border: "1px solid var(--border-strong)",
  borderRadius: "var(--radius-sm)",
  padding: "9px 11px",
  fontSize: "0.9375rem",
};

function bubble(out: boolean): CSSProperties {
  return {
    justifySelf: out ? "start" : "end",
    maxWidth: "85%",
    whiteSpace: "pre-wrap",
    padding: "8px 12px",
    borderRadius: 12,
    fontSize: "0.875rem",
    lineHeight: 1.5,
    backgroundColor: out ? "var(--bg-surface)" : "#1f6f50",
    color: out ? "var(--text-primary)" : "#fff",
    border: out ? "1px solid var(--border-subtle)" : "none",
  };
}

/**
 * WhatsApp demo for developers and judges: chat with SANKET as a citizen would, with no
 * Meta account. Messages go through the same server code as the real webhook; replies,
 * one-time codes and status updates appear here instead of on a phone. With the free
 * Meta test number configured, real messages show up here too (developer outbox).
 */
export default function WhatsAppDemoPage() {
  const [search] = useSearchParams();
  const ticket = search.get("ticket") ?? "";
  const [phone, setPhone] = useState(DEMO_PHONE);
  const [text, setText] = useState(ticket ? `START ${ticket}` : "hi");
  const [items, setItems] = useState<OutboxItem[]>([]);
  const [live, setLive] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [callNote, setCallNote] = useState<string | null>(null);
  const [channel, setChannel] = useState<"whatsapp" | "sms">(search.get("channel") === "sms" ? "sms" : "whatsapp");
  const [linked, setLinked] = useState<LinkedPhoneStatus | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const [recording, setRecording] = useState(false);
  const recorder = useRef<MediaRecorder | null>(null);
  // The browser's own speech recognition runs alongside, in case the server has no ASR key.
  const recognizer = useRef<Recognizer | null>(null);
  const heardInBrowser = useRef("");
  const canRecord = typeof window !== "undefined" && "MediaRecorder" in window && !!navigator.mediaDevices;

  /** Record a WhatsApp-style voice note: tap to start, tap again to send. */
  const voiceNote = async () => {
    if (recording) {
      recorder.current?.stop();
      return;
    }
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const type = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/webm"].find((t) => MediaRecorder.isTypeSupported(t));
      const rec = new MediaRecorder(stream, type ? { mimeType: type } : undefined);
      const chunks: Blob[] = [];
      rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
      rec.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        recognizer.current?.stop();
        await new Promise((r) => window.setTimeout(r, 400)); // let the last phrase arrive
        setRecording(false);
        const blob = new Blob(chunks, { type: rec.mimeType || "audio/webm" });
        if (blob.size < 1000) {
          setError("The voice note was too short. Hold on and speak for a second or two.");
          return;
        }
        setBusy(true);
        try {
          const r = await simulateVoiceNote(phone, blob, heardInBrowser.current);
          setItems(r.items);
        } catch (err) {
          setError(err instanceof ApiError ? err.message : "Could not send the voice note.");
        } finally {
          setBusy(false);
        }
      };
      recorder.current = rec;
      heardInBrowser.current = "";
      const Ctor = getRecognizerCtor();
      if (Ctor) {
        try {
          const sr = new Ctor();
          sr.lang = "hi-IN";
          sr.continuous = true;
          sr.interimResults = false;
          sr.onresult = (ev) => {
            let text = "";
            for (let i = 0; i < ev.results.length; i++) if (ev.results[i].isFinal) text += ev.results[i][0].transcript + " ";
            heardInBrowser.current = text.trim();
          };
          sr.onerror = () => undefined;
          sr.onend = null;
          recognizer.current = sr;
          sr.start();
        } catch {
          recognizer.current = null;
        }
      }
      rec.start();
      setRecording(true);
      // WhatsApp-like cap so a forgotten recording does not run on.
      window.setTimeout(() => rec.state === "recording" && rec.stop(), 60000);
    } catch {
      setError("Microphone not available. Allow the microphone for this site and try again.");
    }
  };

  useEffect(() => {
    fetchLinkedPhone().then(setLinked).catch(() => setLinked(null));
  }, []);

  const refresh = useCallback(async () => {
    if (phone.replace(/\D/g, "").length < 10) return;
    try {
      const r = await fetchOutbox(phone);
      setItems(r.items);
      setLive(r.whatsapp_live);
      setError(null);
    } catch (err) {
      setError(
        err instanceof ApiError && err.statusCode === 404
          ? "Developer outbox is off on this server (DEMO_OUTBOX=false)."
          : err instanceof ApiError
            ? err.message
            : "API not reachable."
      );
    }
  }, [phone]);

  // Poll so one-time codes requested from the tracking page and status updates sent
  // when an officer resolves the complaint appear without reloading.
  useEffect(() => {
    void refresh();
    const id = window.setInterval(() => void refresh(), 2000);
    return () => window.clearInterval(id);
  }, [refresh]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [items.length]);

  const send = async (e?: FormEvent, preset?: string) => {
    e?.preventDefault();
    const message = (preset ?? text).trim();
    if (!message) return;
    setBusy(true);
    try {
      const r = channel === "sms" ? await simulateSms(phone, message) : await simulateWhatsApp(phone, message);
      setItems(r.items);
      if (!preset) setText("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not send.");
    } finally {
      setBusy(false);
    }
  };

  const quick = ["STATUS", "kab tak theek hoga?", "1", "2", "CODE", "STOP"];

  const missedCall = async () => {
    setBusy(true);
    setCallNote(null);
    try {
      const r = await simulateMissedCall(phone);
      setItems(r.items);
      setCallNote(
        r.outcome === "cooldown"
          ? "Missed call noted; this number was answered a few minutes ago (cooldown)."
          : r.outcome === "callback"
            ? "SANKET is calling this number back with the keypad menu."
            : "Missed call answered by SMS (see the chat)."
      );
    } catch (err) {
      setCallNote(err instanceof ApiError ? err.message : "Could not simulate the missed call.");
    } finally {
      setBusy(false);
    }
  };

  const tab = (active: boolean): CSSProperties => ({
    padding: "6px 14px",
    borderRadius: 999,
    border: "1px solid var(--border-strong)",
    background: active ? "var(--accent-primary, #7a1f2b)" : "transparent",
    color: active ? "#fff" : "var(--text-primary)",
    fontSize: "0.8125rem",
    fontWeight: 600,
    cursor: "pointer",
  });

  return (
    <div style={{ display: "grid", gap: 16, maxWidth: 720, margin: "0 auto", width: "100%" }}>
      <header style={{ display: "grid", gap: 4 }}>
        <h1 style={{ margin: 0, fontSize: "1.375rem" }}>💬 WhatsApp demo · SANKET on WhatsApp</h1>
        <p style={{ margin: 0, fontSize: "0.875rem", color: "var(--text-muted)" }}>
          Chat as a citizen, free and without any account. The same code answers Meta&apos;s real webhook. Can&apos;t
          type? Press 🎙️ and speak: the voice note is transcribed (Hindi, Awadhi, Bhojpuri) and read back before
          anything is filed.
          {live
            ? " The Meta test number is configured: real messages to and from it also appear in this outbox."
            : " No WhatsApp credentials are set, so every message SANKET sends lands here (demo mode)."}{" "}
          Setup for a real phone: docs/DEMO_SETUP_WHATSAPP_PHONE.md.
        </p>
        <p style={{ margin: 0, fontSize: "0.875rem", color: "var(--text-muted)" }}>
          <strong>SMS / missed call:</strong> the same conversation over plain SMS to SANKET&apos;s linked phone (any
          basic phone, no internet).{" "}
          {linked?.live
            ? `Linked phone is live: citizens can SMS or give a missed call to ${linked.number}.`
            : "No phone is linked yet, so SMS replies land here (docs/PHONE_SUBSTITUTES.md)."}
        </p>
      </header>

      <div role="tablist" aria-label="Channel" style={{ display: "flex", gap: 6 }}>
        <button type="button" role="tab" aria-selected={channel === "whatsapp"} style={tab(channel === "whatsapp")}
          onClick={() => setChannel("whatsapp")}>
          WhatsApp
        </button>
        <button type="button" role="tab" aria-selected={channel === "sms"} style={tab(channel === "sms")}
          onClick={() => setChannel("sms")}>
          SMS (linked phone)
        </button>
      </div>

      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
        <label style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>Citizen&apos;s number</label>
        <input
          aria-label="Citizen number"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
          style={{ ...input, width: 180, fontFamily: "var(--font-mono)" }}
        />
        <Button
          variant="secondary"
          onClick={() => {
            void clearOutbox().then(() => setItems([]));
          }}
        >
          Clear chat
        </Button>
        {ticket && (
          <Link to={`/track/${ticket}`} style={{ fontSize: "0.8125rem" }}>
            ← Back to tracking {ticket}
          </Link>
        )}
      </div>

      <section
        aria-label="Conversation"
        data-testid="wa-thread"
        style={{
          display: "grid",
          gap: 8,
          alignContent: "start",
          minHeight: 360,
          maxHeight: 520,
          overflowY: "auto",
          padding: 14,
          borderRadius: "var(--radius-md)",
          border: "1px solid var(--border-subtle)",
          backgroundColor: "var(--bg-canvas)",
        }}
      >
        {items.length === 0 && (
          <p style={{ margin: 0, color: "var(--text-muted)", fontSize: "0.875rem" }}>
            Send <code>START &lt;ticket number&gt;</code> to link a complaint, then ask anything. Codes you request on
            the tracking page for this number appear here.
          </p>
        )}
        {items.map((m) => (
          <div key={m.id} style={{ display: "grid" }}>
            <div style={bubble(m.direction === "out")}>{m.text}</div>
            <span
              style={{
                justifySelf: m.direction === "out" ? "start" : "end",
                fontSize: "0.6875rem",
                color: m.status === "failed" ? "var(--status-reopened)" : "var(--text-muted)",
                marginTop: 2,
              }}
            >
              {m.direction === "out" ? `SANKET → ${m.phone}` : m.phone} · {fmtTimeIN(m.at)} ·{" "}
              {m.transport} · {m.status}
              {m.error ? ` · ${m.error}` : ""}
            </span>
          </div>
        ))}
        <div ref={endRef} />
      </section>

      <form onSubmit={(e) => void send(e)} style={{ display: "flex", gap: 8 }}>
        <input
          aria-label="Message"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Type a message…"
          style={{ ...input, flex: 1 }}
        />
        <Button type="submit" loading={busy && !recording}>
          Send
        </Button>
        {channel === "whatsapp" && canRecord && (
          <Button
            variant={recording ? "primary" : "secondary"}
            onClick={() => void voiceNote()}
            disabled={busy && !recording}
            aria-label={recording ? "Stop and send the voice note" : "Record a voice note"}
            data-testid="wa-voice"
          >
            {recording ? "⏹️ भेजें · Send" : "🎙️ वॉइस"}
          </Button>
        )}
      </form>
      {recording && (
        <p role="status" style={{ margin: 0, fontSize: "0.8125rem", color: "var(--accent-primary)" }}>
          🔴 रिकॉर्ड हो रहा है… बोलिए, फिर “भेजें” दबाइए · Recording: speak, then press Send (max 60 s)
        </p>
      )}
      <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
        {quick.map((q) => (
          <Button key={q} variant="secondary" onClick={() => void send(undefined, q)} disabled={busy}>
            {q}
          </Button>
        ))}
      </div>
      {error && <p style={{ margin: 0, color: "var(--status-reopened)", fontSize: "0.8125rem" }}>{error}</p>}

      <section
        aria-label="Phone line"
        style={{
          display: "grid",
          gap: 8,
          padding: 14,
          borderRadius: "var(--radius-md)",
          border: "1px solid var(--border-subtle)",
          backgroundColor: "var(--bg-surface)",
        }}
      >
        <strong style={{ fontSize: "0.9375rem" }}>📵 Missed call to the linked phone</strong>
        <span style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
          A missed call is free for the citizen. SANKET rings back with the keypad menu (1 = solved, 2 = not solved)
          when Twilio can reach the number, otherwise it answers by SMS with the complaint&apos;s status.
        </span>
        <div>
          <Button variant="secondary" onClick={() => void missedCall()} disabled={busy}>
            Give a missed call
          </Button>
        </div>
        <strong style={{ fontSize: "0.9375rem", marginTop: 6 }}>📞 Phone line (Twilio trial)</strong>
        <span style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
          Twilio rings the number above and Sahayak talks in Hindi: free on trial credit, no international call.
          The number must be verified in your Twilio console; a linked number is recognised, otherwise you type the
          complaint&apos;s phone code.
        </span>
        <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          <Button
            variant="secondary"
            onClick={() => {
              setCallNote(null);
              callMe(phone)
                .then((r) => setCallNote(`Calling ${r.calling}…`))
                .catch((err) => setCallNote(err instanceof ApiError ? err.message : "Could not place the call."));
            }}
          >
            Call me
          </Button>
          {callNote && <span style={{ fontSize: "0.8125rem" }}>{callNote}</span>}
        </div>
      </section>
    </div>
  );
}
