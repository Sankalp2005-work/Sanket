"use client";
import { useLocale } from "@/lib/locale";


import { useEffect, useRef, useState } from "react";
import { getRecognizerCtor, RECOGNITION_ERROR_TEXT, type Recognizer } from "@/lib/speech";
import { Button } from "./Button";

/** What the citizen will submit: the transcript they saw, and how it was produced. */
export interface DictationValue {
  text: string;
  /** Mean recogniser confidence over final phrases, or null if the browser reports none. */
  confidence: number | null;
  /** True once the citizen has typed over the recognised text. */
  edited: boolean;
}

export interface BrowserDictationProps {
  value: DictationValue;
  onChange: (value: DictationValue) => void;
  /** BCP-47 tag for the recogniser, e.g. "hi-IN" (also used for Awadhi/Bhojpuri) or "en-IN". */
  lang?: string;
  disabled?: boolean;
}

export function BrowserDictation({
  value,
  onChange,
  lang = "hi-IN",
  disabled = false,
}: BrowserDictationProps) {
  const { t } = useLocale();
  const [supported, setSupported] = useState(true);
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const [error, setError] = useState<string | null>(null);
  const recRef = useRef<Recognizer | null>(null);
  // Text already in the box when listening started, plus confidences of this session.
  const baseRef = useRef("");
  const confRef = useRef<number[]>([]);
  const valueRef = useRef(value);
  valueRef.current = value;

  useEffect(() => {
    setSupported(getRecognizerCtor() !== null);
    return () => recRef.current?.abort();
  }, []);

  const start = () => {
    const Ctor = getRecognizerCtor();
    if (!Ctor) {
      setSupported(false);
      return;
    }
    setError(null);
    const rec = new Ctor();
    rec.lang = lang;
    rec.continuous = true;
    rec.interimResults = true;
    baseRef.current = valueRef.current.text.trim();
    confRef.current = [];
    let finalText = "";

    rec.onresult = (ev) => {
      let pending = "";
      for (let i = ev.resultIndex; i < ev.results.length; i += 1) {
        const result = ev.results[i];
        const alt = result[0];
        if (result.isFinal) {
          finalText = `${finalText} ${alt.transcript}`.trim();
          if (alt.confidence > 0) confRef.current.push(alt.confidence);
        } else {
          pending += alt.transcript;
        }
      }
      setInterim(pending);
      const confs = confRef.current;
      onChange({
        text: [baseRef.current, finalText].filter(Boolean).join(" "),
        confidence: confs.length ? confs.reduce((a, b) => a + b, 0) / confs.length : null,
        edited: valueRef.current.edited,
      });
    };
    rec.onerror = (ev) => {
      setError(RECOGNITION_ERROR_TEXT[ev.error] ?? `Speech recognition stopped (${ev.error}).`);
    };
    rec.onend = () => {
      setListening(false);
      setInterim("");
    };

    try {
      rec.start();
      recRef.current = rec;
      setListening(true);
    } catch {
      setError("Could not start speech recognition. Close other tabs using the microphone and retry.");
    }
  };

  const stop = () => {
    recRef.current?.stop();
  };

  if (!supported) {
    return (
      <p style={{ margin: 0, fontSize: "0.8125rem", color: "var(--text-muted)" }}>
        Browser dictation is not available in this browser. Use Edge or Chrome, or record / upload
        an audio file below.
      </p>
    );
  }

  return (
    <div style={{ display: "grid", gap: 10 }}>
      <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
        {!listening ? (
          <Button type="button" variant="primary" disabled={disabled} onClick={start}>
            🎙 Speak your complaint
          </Button>
        ) : (
          <Button type="button" variant="destructive" onClick={stop}>
            ■ Stop listening
          </Button>
        )}
        <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
          {listening
            ? "Listening… speak in Hindi, Awadhi or Bhojpuri"
            : "Your browser's speech service (Edge: Microsoft, Chrome: Google) turns speech into text; correct it before sending. Avoid saying Aadhaar or phone numbers aloud."}
        </span>
      </div>

      {error && (
        <p role="alert" style={{ margin: 0, fontSize: "0.8125rem", color: "var(--status-reopened)" }}>
          {error}
        </p>
      )}

      <textarea
        aria-label="Dictated complaint"
        value={value.text}
        disabled={disabled}
        placeholder={t("आप जो बोलेंगे, वह यहाँ लिखा दिखेगा", "Your words appear here as you speak")}
        onChange={(e) =>
          onChange({ text: e.target.value, confidence: value.confidence, edited: true })
        }
        rows={4}
        style={{
          width: "100%",
          resize: "vertical",
          backgroundColor: "var(--bg-canvas)",
          color: "var(--text-primary)",
          border: "1px solid var(--border-strong)",
          borderRadius: "var(--radius-sm)",
          padding: "10px 12px",
          fontSize: "0.9375rem",
          fontFamily: "inherit",
          boxSizing: "border-box",
        }}
      />
      {interim && (
        <p style={{ margin: 0, fontSize: "0.8125rem", color: "var(--text-muted)", fontStyle: "italic" }}>
          {interim}
        </p>
      )}
      {value.text && (
        <p style={{ margin: 0, fontSize: "0.75rem", color: "var(--text-muted)" }}>
          {value.edited
            ? "Corrected by you: sent as your own words."
            : value.confidence !== null
              ? `Recogniser confidence ${(value.confidence * 100).toFixed(0)}%. Low confidence sends the complaint to an officer.`
              : "The browser did not report a confidence for this transcript."}
        </p>
      )}
    </div>
  );
}
