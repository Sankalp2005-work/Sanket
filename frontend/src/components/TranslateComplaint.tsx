import { useState } from "react";
import { ApiError, translateGrievance, type TranslationResponse } from "@/lib/api";

const PROVIDER_LABEL: Record<string, string> = {
  bhashini: "Bhashini (MeitY)",
  sarvam: "Sarvam AI",
  none: "already in this language",
};

/**
 * Officer aid: read a complaint written in Hindi, Urdu, Bengali or another Indian language in
 * English (or Hindi). Translates the stored redacted text through Bhashini or Sarvam; the
 * translation is shown here only, never stored over the citizen's own words.
 */
export default function TranslateComplaint({ grievanceId }: { grievanceId: number }) {
  const [result, setResult] = useState<TranslationResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async (target: "en" | "hi") => {
    setBusy(true);
    setError(null);
    try {
      setResult(await translateGrievance(grievanceId, target));
    } catch (e) {
      setError(
        e instanceof ApiError && e.statusCode === 503
          ? "Translation is not set up: add a Bhashini or Sarvam key (docs/INDIA_STACK.md)."
          : e instanceof ApiError
            ? e.message
            : "Translation failed"
      );
    } finally {
      setBusy(false);
    }
  };

  const linkButton = {
    background: "none",
    border: "none",
    padding: 0,
    color: "var(--accent-primary)",
    cursor: busy ? "wait" : "pointer",
    fontSize: "0.8125rem",
  } as const;

  return (
    <div style={{ display: "grid", gap: 6 }} data-testid="translate-complaint">
      <div style={{ display: "flex", gap: 14, flexWrap: "wrap", fontSize: "0.8125rem" }}>
        <button type="button" style={linkButton} disabled={busy} onClick={() => void run("en")} data-testid="translate-en">
          🌐 Translate to English
        </button>
        <button type="button" style={linkButton} disabled={busy} onClick={() => void run("hi")}>
          हिंदी में पढ़ें
        </button>
        {busy && <span style={{ color: "var(--text-muted)" }}>Translating…</span>}
      </div>
      {result && (
        <div
          style={{
            padding: 12,
            borderRadius: "var(--radius-sm)",
            border: "1px dashed var(--border-strong)",
            fontSize: "0.875rem",
            lineHeight: 1.55,
          }}
        >
          {result.text}
          <div style={{ marginTop: 6, fontSize: "0.6875rem", color: "var(--text-muted)" }}>
            {result.source} → {result.target} · {PROVIDER_LABEL[result.provider] ?? result.provider} · machine
            translation, check the original before acting
          </div>
        </div>
      )}
      {error && (
        <span role="alert" style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
          {error}
        </span>
      )}
    </div>
  );
}
