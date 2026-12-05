"use client";

import { useRef, useState } from "react";
import { Button } from "./Button";
import { ErrorBanner } from "./ErrorBanner";

export interface VoiceRecorderProps {
  disabled?: boolean;
  onSelectAudio: (file: Blob | File, filename: string) => void;
  selectedFilename?: string | null;
}

export function VoiceRecorder({
  disabled = false,
  onSelectAudio,
  selectedFilename,
}: VoiceRecorderProps) {
  const [recording, setRecording] = useState(false);
  const [micError, setMicError] = useState<string | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  const startRecording = async () => {
    setMicError(null);
    if (
      typeof navigator === "undefined" ||
      !navigator.mediaDevices ||
      !navigator.mediaDevices.getUserMedia
    ) {
      setMicError(
        "Browser microphone recording is unavailable here. Use the audio file upload below."
      );
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        onSelectAudio(blob, "recorded-voice.webm");
        stream.getTracks().forEach((t) => t.stop());
      };
      recorder.start();
      recorderRef.current = recorder;
      setRecording(true);
    } catch {
      setMicError(
        "Microphone permission denied or unavailable. Please upload an audio file (.wav, .mp3, .ogg, .webm)."
      );
    }
  };

  const stopRecording = () => {
    if (recorderRef.current && recording) {
      recorderRef.current.stop();
      setRecording(false);
    }
  };

  return (
    <div style={{ display: "grid", gap: 12 }}>
      {micError && (
        <ErrorBanner
          title="Microphone Notice"
          message={micError}
          dismissible
          onDismiss={() => setMicError(null)}
        />
      )}

      <div
        style={{
          display: "flex",
          gap: 10,
          alignItems: "center",
          flexWrap: "wrap",
        }}
      >
        {!recording ? (
          <Button
            type="button"
            variant="secondary"
            disabled={disabled}
            onClick={() => void startRecording()}
          >
            Record Voice Note (Mic)
          </Button>
        ) : (
          <Button
            type="button"
            variant="destructive"
            onClick={stopRecording}
          >
            Stop Recording
          </Button>
        )}

        <label
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 8,
            padding: "8px 12px",
            borderRadius: "var(--radius-sm)",
            backgroundColor: "var(--bg-canvas)",
            border: "1px solid var(--border-strong)",
            fontSize: "0.8125rem",
            color: "var(--text-secondary)",
            cursor: disabled ? "not-allowed" : "pointer",
          }}
        >
          <span>Or Upload Audio (.wav / .mp3 / .ogg)</span>
          <input
            type="file"
            accept=".wav,.mp3,.ogg,.webm,.m4a,audio/*"
            disabled={disabled}
            style={{ display: "none" }}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) onSelectAudio(f, f.name);
            }}
          />
        </label>
      </div>

      {selectedFilename && (
        <div
          style={{
            padding: "8px 12px",
            borderRadius: "var(--radius-sm)",
            backgroundColor: "var(--bg-canvas)",
            border: "1px solid var(--border-subtle)",
            fontSize: "0.8125rem",
            fontFamily: "var(--font-mono)",
            color: "var(--accent-primary)",
          }}
        >
          Ready audio clip: {selectedFilename}
        </div>
      )}
    </div>
  );
}
