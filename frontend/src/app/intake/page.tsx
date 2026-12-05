"use client";

import { useState, type FormEvent } from "react";
import {
  Button,
  ErrorBanner,
  LoadingSkeleton,
  StatusChip,
} from "@/components";
import {
  ApiError,
  fetchGrievanceById,
  submitTextGrievance,
  type GrievanceCreateResponse,
  type GrievanceDetail,
  type IntakeLanguage,
} from "@/lib/api";

const MAX_CHARS = 5000;

export default function IntakePage() {
  const [text, setText] = useState("");
  const [language, setLanguage] = useState<IntakeLanguage>("auto");
  const [submitting, setSubmitting] = useState(false);
  const [errorState, setErrorState] = useState<{
    title: string;
    message: string;
  } | null>(null);
  const [receipt, setReceipt] = useState<GrievanceCreateResponse | null>(null);
  const [detail, setDetail] = useState<GrievanceDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const trimmedLength = text.trim().length;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setErrorState(null);

    if (trimmedLength === 0) {
      setErrorState({
        title: "Validation Error",
        message:
          "Please enter your grievance description before submitting (cannot be empty).",
      });
      return;
    }

    if (trimmedLength > MAX_CHARS) {
      setErrorState({
        title: "Validation Error",
        message: `Grievance text is ${trimmedLength} characters. Maximum allowed is ${MAX_CHARS} characters.`,
      });
      return;
    }

    setSubmitting(true);
    try {
      const result = await submitTextGrievance({ text, language });
      setReceipt(result);
      setDetail(null);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.statusCode >= 500) {
          setErrorState({
            title: `Server Error (${err.statusCode})`,
            message:
              "The SANKET backend encountered an internal error while saving your grievance. Please retry in a moment.",
          });
        } else {
          setErrorState({
            title: `Submission Rejected (${err.statusCode})`,
            message: err.message,
          });
        }
      } else {
        setErrorState({
          title: "Network Error",
          message:
            "Could not reach the SANKET backend server. Please verify the API is running and try again.",
        });
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleLoadDetail = async () => {
    if (!receipt) return;
    setLoadingDetail(true);
    setErrorState(null);
    try {
      const fetched = await fetchGrievanceById(receipt.grievance_id);
      setDetail(fetched);
    } catch (err) {
      setErrorState({
        title: "Unable to Fetch Stored Grievance",
        message:
          err instanceof Error ? err.message : "Failed to load ticket record.",
      });
    } finally {
      setLoadingDetail(false);
    }
  };

  const handleReset = () => {
    setText("");
    setLanguage("auto");
    setReceipt(null);
    setDetail(null);
    setErrorState(null);
  };

  return (
    <div style={{ display: "grid", gap: 20, maxWidth: 820 }}>
      <header>
        <h1 style={{ fontSize: "1.375rem", margin: 0 }}>
          Citizen Grievance Intake (Text)
        </h1>
        <p
          style={{
            margin: "6px 0 0",
            fontSize: "0.875rem",
            color: "var(--text-muted)",
          }}
        >
          Submit a complaint in Hindi, English, or Urdu. SANKET records your
          grievance and issues a tracked ticket ID immediately.
        </p>
      </header>

      {errorState && (
        <ErrorBanner
          title={errorState.title}
          message={errorState.message}
          dismissible
          onDismiss={() => setErrorState(null)}
        />
      )}

      {!receipt ? (
        <form
          onSubmit={(e) => void handleSubmit(e)}
          style={{
            backgroundColor: "var(--bg-surface)",
            border: "1px solid var(--border-subtle)",
            borderRadius: "var(--radius-md)",
            padding: 20,
            display: "grid",
            gap: 16,
          }}
        >
          <div style={{ display: "grid", gap: 6 }}>
            <label
              htmlFor="grievance-language"
              style={{
                fontSize: "0.875rem",
                fontWeight: 600,
                color: "var(--text-secondary)",
              }}
            >
              Input Language
            </label>
            <select
              id="grievance-language"
              value={language}
              onChange={(e) => setLanguage(e.target.value as IntakeLanguage)}
              disabled={submitting}
              style={{
                backgroundColor: "var(--bg-canvas)",
                color: "var(--text-primary)",
                border: "1px solid var(--border-strong)",
                borderRadius: "var(--radius-sm)",
                padding: "9px 12px",
                fontSize: "0.875rem",
                maxWidth: 280,
              }}
            >
              <option value="auto">Auto-detect (Devanagari / Latin)</option>
              <option value="hi">Hindi (हिन्दी)</option>
              <option value="en">English</option>
              <option value="ur">Urdu (اردو)</option>
            </select>
          </div>

          <div style={{ display: "grid", gap: 6 }}>
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <label
                htmlFor="grievance-text"
                style={{
                  fontSize: "0.875rem",
                  fontWeight: 600,
                  color: "var(--text-secondary)",
                }}
              >
                Grievance Description
              </label>
              <span
                style={{
                  fontSize: "0.75rem",
                  fontFamily: "var(--font-mono)",
                  color:
                    trimmedLength > MAX_CHARS
                      ? "var(--error-text)"
                      : "var(--text-muted)",
                }}
              >
                {trimmedLength} / {MAX_CHARS}
              </span>
            </div>

            <textarea
              id="grievance-text"
              rows={6}
              value={text}
              onChange={(e) => setText(e.target.value)}
              disabled={submitting}
              placeholder="अपनी शिकायत यहाँ लिखें (उदाहरण: वार्ड 12 का हैंडपंप 3 महीने से खराब है)..."
              style={{
                width: "100%",
                backgroundColor: "var(--bg-canvas)",
                color: "var(--text-primary)",
                border: "1px solid var(--border-strong)",
                borderRadius: "var(--radius-sm)",
                padding: 12,
                fontSize: "0.9375rem",
                fontFamily: "var(--font-sans)",
                resize: "vertical",
              }}
            />
          </div>

          {submitting && <LoadingSkeleton variant="block" lines={2} />}

          <div style={{ display: "flex", gap: 12, justifyContent: "flex-end" }}>
            <Button
              type="button"
              variant="secondary"
              disabled={submitting}
              onClick={handleReset}
            >
              Clear
            </Button>
            <Button type="submit" variant="primary" loading={submitting}>
              {submitting ? "Submitting..." : "Submit Grievance"}
            </Button>
          </div>
        </form>
      ) : (
        <section
          style={{
            backgroundColor: "var(--bg-surface)",
            border: "1px solid var(--border-strong)",
            borderRadius: "var(--radius-md)",
            padding: 22,
            display: "grid",
            gap: 16,
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              flexWrap: "wrap",
              gap: 12,
            }}
          >
            <div>
              <div
                style={{
                  fontSize: "0.75rem",
                  color: "var(--text-muted)",
                  textTransform: "uppercase",
                  letterSpacing: "0.05em",
                }}
              >
                Grievance Recorded
              </div>
              <div
                style={{
                  fontSize: "1.375rem",
                  fontWeight: 700,
                  fontFamily: "var(--font-mono)",
                  color: "var(--accent-primary)",
                  marginTop: 4,
                }}
              >
                {receipt.ticket_id}
              </div>
            </div>
            <StatusChip status={receipt.status} />
          </div>

          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
              gap: 12,
              padding: 12,
              backgroundColor: "var(--bg-canvas)",
              borderRadius: "var(--radius-sm)",
              border: "1px solid var(--border-subtle)",
              fontSize: "0.875rem",
            }}
          >
            <div>
              <span style={{ color: "var(--text-muted)" }}>Database ID: </span>
              <span style={{ fontFamily: "var(--font-mono)" }}>
                #{receipt.grievance_id}
              </span>
            </div>
            <div>
              <span style={{ color: "var(--text-muted)" }}>
                Detected Language:{" "}
              </span>
              <span style={{ fontFamily: "var(--font-mono)" }}>
                {receipt.detected_language}
              </span>
            </div>
            <div>
              <span style={{ color: "var(--text-muted)" }}>Stage: </span>
              <span>Status: pending processing</span>
            </div>
          </div>

          {loadingDetail && <LoadingSkeleton variant="card" />}

          {detail && (
            <div
              style={{
                padding: 14,
                backgroundColor: "var(--bg-canvas)",
                borderRadius: "var(--radius-sm)",
                border: "1px solid var(--border-subtle)",
                fontSize: "0.875rem",
                display: "grid",
                gap: 6,
              }}
            >
              <div style={{ fontWeight: 600, color: "var(--text-secondary)" }}>
                Stored Record (GET /grievances/{detail.id})
              </div>
              <div>{detail.raw_text_redacted}</div>
              <div
                style={{
                  fontSize: "0.75rem",
                  color: "var(--text-muted)",
                  fontFamily: "var(--font-mono)",
                }}
              >
                mode={detail.input_mode} | lang={detail.language} | created=
                {detail.created_at}
              </div>
            </div>
          )}

          <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
            <Button
              variant="secondary"
              size="sm"
              loading={loadingDetail}
              onClick={() => void handleLoadDetail()}
            >
              Verify Stored Record (GET)
            </Button>
            <Button variant="primary" size="sm" onClick={handleReset}>
              Submit Another Grievance
            </Button>
          </div>
        </section>
      )}
    </div>
  );
}
