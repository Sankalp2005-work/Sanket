"use client";
import { useLocale } from "@/lib/locale";


import { useEffect, useRef, useState } from "react";
import { Button } from "./Button";
import { ErrorBanner } from "./ErrorBanner";

export interface VoiceRecorderProps {
  disabled?: boolean;
  onSelectAudio: (file: Blob | File, filename: string) => void;
  selectedFilename?: string | null;
}

function pickRecorderMimeType(): string | undefined {
  if (typeof MediaRecorder === "undefined" || typeof MediaRecorder.isTypeSupported !== "function") {
    return undefined;
  }
  const candidates = [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/mp4",
    "audio/ogg;codecs=opus",
  ];
  return candidates.find((mime) => MediaRecorder.isTypeSupported(mime));
}

function formatDuration(seconds: number): string {
  const mins = Math.floor(seconds / 60)
    .toString()
    .padStart(2, "0");
  const secs = (seconds % 60).toString().padStart(2, "0");
  return `${mins}:${secs}`;
}

export function VoiceRecorder({
  disabled = false,
  onSelectAudio,
  selectedFilename,
}: VoiceRecorderProps) {
  const { t } = useLocale();
  const [recording, setRecording] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [audioPreviewUrl, setAudioPreviewUrl] = useState<string | null>(null);
  const [micError, setMicError] = useState<string | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  useEffect(() => {
    if (!recording) {
      setRecordingSeconds(0);
      return;
    }
    const timer = window.setInterval(() => {
      setRecordingSeconds((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [recording]);

  useEffect(() => {
    if (!selectedFilename) {
      setAudioPreviewUrl((prev) => {
        if (prev) URL.revokeObjectURL(prev);
        return null;
      });
    }
  }, [selectedFilename]);

  useEffect(() => {
    return () => {
      if (audioPreviewUrl) URL.revokeObjectURL(audioPreviewUrl);
    };
  }, [audioPreviewUrl]);

  const setPreviewFromBlob = (blob: Blob) => {
    setAudioPreviewUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return URL.createObjectURL(blob);
    });
  };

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
      const preferredMime = pickRecorderMimeType();
      const recorder = preferredMime
        ? new MediaRecorder(stream, { mimeType: preferredMime })
        : new MediaRecorder(stream);

      chunksRef.current = [];
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      recorder.onstop = () => {
        const actualMime = recorder.mimeType || preferredMime || "audio/webm";
        const ext = actualMime.includes("mp4")
          ? "m4a"
          : actualMime.includes("ogg")
            ? "ogg"
            : "webm";
        const blob = new Blob(chunksRef.current, { type: actualMime });
        setPreviewFromBlob(blob);
        onSelectAudio(blob, `recorded-voice.${ext}`);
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
            Stop Recording ({formatDuration(recordingSeconds)})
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
          <span>{t("या ऑडियो फ़ाइल चुनें", "Or upload audio (.wav / .mp3 / .ogg)")}</span>
          <input
            type="file"
            accept=".wav,.mp3,.ogg,.webm,.m4a,audio/*"
            disabled={disabled}
            style={{ display: "none" }}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) {
                setPreviewFromBlob(f);
                onSelectAudio(f, f.name);
              }
              e.target.value = "";
            }}
          />
        </label>
      </div>

      {selectedFilename && (
        <div
          style={{
            display: "grid",
            gap: 8,
            padding: "10px 12px",
            borderRadius: "var(--radius-sm)",
            backgroundColor: "var(--bg-canvas)",
            border: "1px solid var(--border-subtle)",
          }}
        >
          <span
            style={{
              fontSize: "0.8125rem",
              fontFamily: "var(--font-mono)",
              color: "var(--accent-primary)",
            }}
          >
            Ready audio clip: {selectedFilename}
          </span>
          {audioPreviewUrl && (
            <audio
              controls
              src={audioPreviewUrl}
              style={{ width: "100%", height: 34 }}
            />
          )}
        </div>
      )}
    </div>
  );
}
