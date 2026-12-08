
import { useLocale } from "@/lib/locale";
import { useEffect, useState, type CSSProperties, type ReactNode } from "react";
import { ApiError, previewTriage, type TriagePreviewResponse } from "@/lib/api";
import { UrgencyBadge, type UrgencyLevel } from "./UrgencyBadge";

export interface LiveTriagePreviewProps {
  /** Complaint text to analyse; re-analysed (debounced) whenever it changes. */
  text: string;
  debounceMs?: number;
  minChars?: number;
  title?: string;
  subtitle?: string;
  /**
   * Citizen view: a plain summary (where it goes, district, due date, safety) with the full
   * model analysis folded away. Officers and demos use the full view.
   */
  citizen?: boolean;
}

const VIA_LABEL: Record<TriagePreviewResponse["district"]["via"], string> = {
  district: "named in text",
  block: "inferred from block",
  locality: "inferred from a block or tehsil name",
  ambiguous: "several districts named",
  none: "not mentioned",
};

const PII_LABEL: Record<string, string> = {
  aadhaar: "Aadhaar",
  phone: "phone",
  name: "name",
};

const eyebrow: CSSProperties = {
  fontSize: "0.6875rem",
  fontWeight: 700,
  letterSpacing: "0.08em",
  textTransform: "uppercase",
  color: "var(--accent-primary)",
};

const fieldLabel: CSSProperties = {
  fontSize: "0.6875rem",
  fontWeight: 600,
  letterSpacing: "0.05em",
  textTransform: "uppercase",
  color: "var(--text-muted)",
};

const mono: CSSProperties = {
  fontFamily: "var(--font-mono)",
  fontSize: "0.75rem",
  color: "var(--text-secondary)",
};

const track: CSSProperties = {
  position: "relative",
  height: 6,
  width: "100%",
  backgroundColor: "var(--bg-elevated)",
  borderRadius: "var(--radius-pill)",
  overflow: "hidden",
};

function pct(value: number): string {
  return `${Math.round(Math.max(0, Math.min(1, value)) * 100)}%`;
}

function toUrgency(score: number): UrgencyLevel {
  return Math.max(1, Math.min(5, Math.round(score))) as UrgencyLevel;
}

/**
 * Live, explainable triage preview powered by the backend's offline Sentinel model.
 * Shows what SANKET would decide (and why) before anything is submitted or stored.
 */
export function LiveTriagePreview({
  text,
  debounceMs = 350,
  minChars = 8,
  title = "Live AI triage",
  subtitle = "Offline Sentinel model on this server · no LLM call · nothing stored until you submit",
  citizen = false,
}: LiveTriagePreviewProps) {
  const { t } = useLocale();
  const [result, setResult] = useState<TriagePreviewResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const trimmed = text.trim();
  const tooShort = trimmed.length < minChars;

  useEffect(() => {
    if (tooShort) {
      setResult(null);
      setError(null);
      setLoading(false);
      return;
    }
    const controller = new AbortController();
    setLoading(true);
    const timer = window.setTimeout(() => {
      previewTriage(trimmed, controller.signal)
        .then((res) => {
          setResult(res);
          setError(null);
        })
        .catch((err: unknown) => {
          if (controller.signal.aborted) return;
          setError(err instanceof ApiError ? err.message : "preview service unreachable");
        })
        .finally(() => {
          if (!controller.signal.aborted) setLoading(false);
        });
    }, debounceMs);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [trimmed, tooShort, debounceMs]);

  return (
    <section
      aria-label="Live AI triage preview"
      aria-live="polite"
      aria-busy={loading}
      style={{
        backgroundColor: "var(--bg-surface)",
        border: "1px solid var(--border-subtle)",
        borderRadius: "var(--radius-md)",
        padding: 18,
        display: "grid",
        gap: 14,
      }}
    >
      <header
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
          gap: 12,
          flexWrap: "wrap",
        }}
      >
        <div style={{ display: "grid", gap: 3 }}>
          <span style={eyebrow}>{title}</span>
          <span style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>{subtitle}</span>
        </div>
        {result && !citizen && (
          <span
            style={{
              ...mono,
              fontSize: "0.6875rem",
              padding: "3px 8px",
              borderRadius: "var(--radius-pill)",
              border: "1px solid var(--border-subtle)",
              backgroundColor: "var(--bg-canvas)",
            }}
          >
            {result.model_version} · {result.latency_ms.toFixed(1)} ms
          </span>
        )}
      </header>

      {tooShort ? (
        <p style={{ margin: 0, fontSize: "0.875rem", color: "var(--text-muted)" }}>
          {citizen
            ? t("लिखना शुरू करें: यहाँ दिखेगा कि शिकायत किस विभाग और ज़िले को जाएगी।", "Start typing to see which department and district it goes to.")
            : "Start typing. SANKET will show the department, district and urgency it would assign, and the words that drove the decision."}
        </p>
      ) : error ? (
        <p style={{ margin: 0, fontSize: "0.875rem", color: "var(--text-muted)" }}>
          {citizen
            ? t("अंदाज़ा अभी उपलब्ध नहीं है। आप फिर भी शिकायत भेज सकते हैं।", "The preview is unavailable. You can still submit your complaint.")
            : `Preview unavailable: ${error}.`}
        </p>
      ) : !result ? (
        <p role="status" style={{ margin: 0, fontSize: "0.875rem", color: "var(--text-muted)" }}>{t("शिकायत देख रहे हैं…", "Checking the complaint…")}</p>
      ) : citizen ? (
        <CitizenSummary result={result} stale={loading} />
      ) : (
        <PreviewBody result={result} stale={loading} />
      )}
    </section>
  );
}

function CitizenSummary({ result, stale }: { result: TriagePreviewResponse; stale: boolean }) {
  const { t } = useLocale();
  const routed = result.decision === "auto_route";
  const hasSafety = (result.urgency.safety?.length ?? 0) > 0;
  const lead = result.has_signal ? result.ranking[0] : undefined;
  const district = result.district.display_name ?? result.district.district;
  const piiFound = Object.keys(result.pii_counts).length > 0;
  const line = { margin: 0, fontSize: "0.9375rem", lineHeight: 1.45 } as const;

  return (
    <div style={{ display: "grid", gap: 10, opacity: stale ? 0.6 : 1, transition: "opacity 0.15s ease" }}>
      {hasSafety && (
        <p role="alert" data-testid="live-safety-alert" style={{ ...line, color: "var(--status-reopened)", fontWeight: 700 }}>{t("🚨 आपकी जान या सुरक्षा को खतरा हो तो तुरंत 112 पर कॉल करें।", "If anyone is in danger, call 112 now.")}</p>
      )}
      <p style={line}>{t("विभाग", "Department")}{" "}<strong>{lead ? lead.name : t("अभी तय नहीं", "not clear yet")}</strong>
      </p>
      <p style={line}>{t("📍 ज़िला", "District:")}{" "}
        <strong>{district ?? t("नहीं लिखा", "not named")}</strong>
        {!district && (
          <span style={{ color: "var(--text-muted)" }}> {t("(ज़िला और गाँव या वार्ड लिखें)", "(add your district and village or ward)")}</span>
        )}
      </p>
      {lead && (
        <p style={line}>{t("अनुमानित समय-सीमा", "Estimated deadline")}{" "}<strong>{result.urgency.sla_days} {t("दिन", "days")}</strong>
        </p>
      )}
      <p style={{ ...line, fontSize: "0.875rem", color: "var(--text-secondary)" }}>
        {routed
          ? t("✓ सीधे विभाग को भेजी जाएगी।", "It will go straight to the department.")
          : t("👤 एक अधिकारी पढ़कर सही विभाग चुनेंगे।", "An officer will read it and choose the department.")}
      </p>
      {result.injection.suspected && (
        <p role="alert" style={{ ...line, fontSize: "0.8125rem", color: "var(--status-abstained)" }}>
          {t("शिकायत की विषयवस्तु की समीक्षा के बाद अधिकारी विभाग तय करेंगे।", "Prompt-injection guard: an officer will confirm the department.")}
        </p>
      )}
      {piiFound && (
        <p style={{ ...line, fontSize: "0.8125rem", color: "var(--text-muted)" }}>{t("🔒 आपका नंबर/नाम AI से छिपा दिया गया।", "Your number/name is hidden from the AI.")}</p>
      )}
    </div>
  );
}

function PreviewBody({ result, stale }: { result: TriagePreviewResponse; stale: boolean }) {
  const { t } = useLocale();
  const routed = result.decision === "auto_route";
  const hasSafety = (result.urgency.safety?.length ?? 0) > 0;
  const piiEntries = Object.entries(result.pii_counts);
  const supporting = result.evidence.filter((e) => e.weight > 0);
  const opposing = result.evidence.filter((e) => e.weight < 0);

  return (
    <div style={{ display: "grid", gap: 14, opacity: stale ? 0.6 : 1, transition: "opacity 0.15s ease" }}>
      {/* Decision */}
      <div
        style={{
          borderRadius: "var(--radius-sm)",
          padding: "10px 12px",
          backgroundColor: routed
            ? "var(--status-auto-routed-bg)"
            : hasSafety
              ? "var(--status-reopened-bg)"
              : "var(--status-abstained-bg)",
          display: "grid",
          gap: 3,
        }}
      >
        <strong
          style={{
            fontSize: "0.875rem",
            color: routed
              ? "var(--status-auto-routed)"
              : hasSafety
                ? "var(--status-reopened)"
                : "var(--status-abstained)",
          }}
        >
          {routed ? "Would auto-route" : hasSafety ? "Safety alert — officer acts now" : "Would go to human review"}
        </strong>
        <span style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
          {result.decision_reason}
        </span>
        {hasSafety ? (
          <span
            role="alert"
            data-testid="live-safety-alert"
            style={{ fontSize: "0.8125rem", color: "var(--status-reopened)", fontWeight: 700 }}
          >{t("🚨 आपकी जान या सुरक्षा को खतरा हो तो तुरंत 112 पर कॉल करें।", "If anyone is in danger, call 112 now.")}</span>
        ) : null}
        {result.injection.suspected ? (
          <span
            role="alert"
            style={{ fontSize: "0.8125rem", color: "var(--status-abstained)", fontWeight: 600 }}
          >
            Prompt-injection guard: text addressed to the AI was found
            {result.injection.excerpts.length ? ` ("${result.injection.excerpts[0]}")` : ""}. An officer
            confirms the department.
          </span>
        ) : null}
      </div>

      {/* Confidence gate */}
      <div style={{ display: "grid", gap: 6 }}>
        <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
          <span style={fieldLabel}>Confidence gate · weakest field: {result.weakest_field}</span>
          <span style={mono}>
            {result.overall_confidence.toFixed(2)} / {result.threshold.toFixed(2)}
          </span>
        </div>
        <div style={{ ...track, height: 8, overflow: "visible" }}>
          <div
            style={{
              height: "100%",
              width: pct(result.overall_confidence),
              borderRadius: "var(--radius-pill)",
              backgroundColor: routed ? "var(--status-auto-routed)" : "var(--status-abstained)",
              transition: "width 0.25s ease",
            }}
          />
          <div
            title={`Threshold ${result.threshold.toFixed(2)}`}
            style={{
              position: "absolute",
              top: -3,
              bottom: -3,
              left: pct(result.threshold),
              width: 2,
              backgroundColor: "var(--text-primary)",
              borderRadius: 1,
            }}
          />
        </div>
      </div>

      {/* Department probabilities */}
      <div style={{ display: "grid", gap: 8 }}>
        <span style={fieldLabel}>Department {result.has_signal ? "" : "· no civic signal yet"}</span>
        {result.ranking.slice(0, 3).map((dept, i) => {
          const lead = i === 0 && result.has_signal;
          return (
            <div
              key={dept.code}
              style={{
                display: "grid",
                gridTemplateColumns: "minmax(0, 1fr) 44px",
                gap: 10,
                alignItems: "end",
              }}
            >
              <div style={{ display: "grid", gap: 4, minWidth: 0 }}>
                <span
                  style={{
                    fontSize: "0.8125rem",
                    fontWeight: lead ? 650 : 500,
                    color: lead ? "var(--text-primary)" : "var(--text-secondary)",
                    whiteSpace: "nowrap",
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                  }}
                >
                  {dept.name}
                </span>
                <div style={track}>
                  <div
                    style={{
                      height: "100%",
                      width: pct(dept.probability),
                      borderRadius: "var(--radius-pill)",
                      backgroundColor: lead ? "var(--accent-primary)" : "var(--border-strong)",
                      transition: "width 0.25s ease",
                    }}
                  />
                </div>
              </div>
              <span style={{ ...mono, textAlign: "right" }}>{pct(dept.probability)}</span>
            </div>
          );
        })}
      </div>

      {/* Facts */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))",
          gap: 12,
        }}
      >
        <Fact label="District">
          <span style={{ fontWeight: 600 }}>{result.district.display_name ?? result.district.district ?? "Not named"}</span>
          <span style={mono}>
            {VIA_LABEL[result.district.via]}
            {result.district.district ? ` · ${result.district.confidence.toFixed(2)}` : ""}
          </span>
        </Fact>
        <Fact label="Category">
          <span style={{ fontWeight: 600 }}>{result.category ?? "—"}</span>
          {result.category && <span style={mono}>{result.category_confidence.toFixed(2)} within dept.</span>}
        </Fact>
        <Fact label="Urgency">
          <span style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
            <UrgencyBadge level={toUrgency(result.urgency.score)} showLabel />
            <span style={mono}>SLA {result.urgency.sla_days}d</span>
          </span>
        </Fact>
        <Fact label="PII redacted">
          <span style={{ fontWeight: 600 }}>
            {piiEntries.length
              ? piiEntries.map(([k, v]) => `${v} ${PII_LABEL[k] ?? k}`).join(", ")
              : "None found"}
          </span>
          <span style={mono}>before any model sees the text</span>
        </Fact>
      </div>

      {/* Evidence */}
      {(supporting.length > 0 || opposing.length > 0) && (
        <div style={{ display: "grid", gap: 8 }}>
          <span style={fieldLabel}>Why · share of the evidence for this department</span>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
            {supporting.map((e) => (
              <EvidenceChip key={`+${e.token}`} token={e.token} weight={e.weight} />
            ))}
            {opposing.map((e) => (
              <EvidenceChip key={`-${e.token}`} token={e.token} weight={e.weight} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div
      style={{
        display: "grid",
        gap: 4,
        alignContent: "start",
        padding: "10px 12px",
        borderRadius: "var(--radius-sm)",
        border: "1px solid var(--border-subtle)",
        backgroundColor: "var(--bg-canvas)",
        fontSize: "0.8125rem",
        color: "var(--text-primary)",
        minWidth: 0,
      }}
    >
      <span style={fieldLabel}>{label}</span>
      {children}
    </div>
  );
}

function EvidenceChip({ token, weight }: { token: string; weight: number }) {
  const supports = weight > 0;
  return (
    <span
      title={
        supports
          ? `Removing "${token}" removes ${pct(weight)} of the evidence for this department`
          : `"${token}" argues against this department`
      }
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 6,
        padding: "4px 10px",
        borderRadius: "var(--radius-pill)",
        fontSize: "0.8125rem",
        border: `1px solid ${supports ? "var(--accent-primary-border)" : "var(--border-subtle)"}`,
        backgroundColor: supports ? "var(--accent-primary-soft)" : "transparent",
        color: supports ? "var(--accent-primary)" : "var(--text-muted)",
      }}
    >
      {token}
      <span style={{ ...mono, color: "inherit", fontSize: "0.6875rem" }}>
        {supports ? "" : "−"}
        {pct(Math.abs(weight))}
      </span>
    </span>
  );
}
