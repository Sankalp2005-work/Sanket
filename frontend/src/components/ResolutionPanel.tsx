
import { useLocale } from "@/lib/locale";
import { useCallback, useEffect, useState, type CSSProperties } from "react";
import { Link } from "react-router-dom";
import {
  ApiError,
  checkResolution,
  fetchResolutions,
  resolveGrievance,
  type GrievanceResolution,
  type GrievanceStatusValue,
  type IntegrityReport,
} from "@/lib/api";
import { Button } from "./Button";
import { fmtDateTimeIN } from "@/lib/india";

export interface ResolutionPanelProps {
  grievanceId: number;
  ticketId: string;
  status: GrievanceStatusValue;
  verifiedOfficer?: string | null;
  /** Called after a reply is recorded, so the page can refresh status and audit trail. */
  onResolved?: () => void;
}

const RESOLVABLE: GrievanceStatusValue[] = ["auto_routed", "overridden", "reopened"];

const REASON_LABEL: Record<string, string> = {
  not_resolved: "problem not solved",
  partially_resolved: "only partly solved",
  no_site_visit: "no one visited the site",
  wrong_department: "wrong department",
  other: "other",
};

const eyebrow: CSSProperties = {
  fontSize: "0.6875rem",
  fontWeight: 700,
  letterSpacing: "0.08em",
  textTransform: "uppercase",
  color: "var(--accent-primary)",
};

const muted: CSSProperties = { margin: 0, fontSize: "0.8125rem", color: "var(--text-muted)" };

function scoreColor(score: number, verdict: string): string {
  if (verdict === "specific") return "var(--status-auto-routed)";
  return score >= 40 ? "var(--status-abstained)" : "var(--status-reopened)";
}

/**
 * Closing the loop. The officer writes what was done; SANKET's Resolution Integrity Check
 * grades the reply live (specific action? date? copy-pasted? about this complaint?).
 * The citizen then confirms (ticket closes) or reopens it from the public /track page.
 */
export function ResolutionPanel({
  grievanceId,
  ticketId,
  status,
  verifiedOfficer,
  onResolved,
}: ResolutionPanelProps) {
  const { t } = useLocale();
  const [history, setHistory] = useState<GrievanceResolution[]>([]);
  const [note, setNote] = useState("");
  const [report, setReport] = useState<IntegrityReport | null>(null);
  const [checking, setChecking] = useState(false);
  const [acknowledged, setAcknowledged] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const canResolve = RESOLVABLE.includes(status);
  const trimmed = note.trim();

  const loadHistory = useCallback(() => {
    fetchResolutions(grievanceId)
      .then(setHistory)
      .catch(() => setHistory([]));
  }, [grievanceId]);

  useEffect(loadHistory, [loadHistory]);

  useEffect(() => {
    setAcknowledged(false);
    if (trimmed.length < 4) {
      setReport(null);
      return;
    }
    const controller = new AbortController();
    setChecking(true);
    const timer = window.setTimeout(() => {
      checkResolution(grievanceId, trimmed, controller.signal)
        .then((res) => setReport(res.report))
        .catch(() => {
          if (!controller.signal.aborted) setReport(null);
        })
        .finally(() => {
          if (!controller.signal.aborted) setChecking(false);
        });
    }, 350);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [grievanceId, trimmed]);

  const flagged = report !== null && report.verdict !== "specific";
  const submitDisabled = !report || checking || submitting || (flagged && !acknowledged);

  const submit = async () => {
    setSubmitting(true);
    setError(null);
    try {
      await resolveGrievance(grievanceId, { note: trimmed, acknowledge_flags: acknowledged });
      setNote("");
      setReport(null);
      loadHistory();
      onResolved?.();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("समाधान दर्ज नहीं हो सका।", "Could not record the resolution."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section
      aria-label={t("समाधान और नागरिक की पुष्टि", "Resolution and citizen confirmation")}
      style={{
        backgroundColor: "var(--bg-surface)",
        border: "1px solid var(--border-subtle)",
        borderRadius: "var(--radius-md)",
        padding: 18,
        display: "grid",
        gap: 14,
      }}
    >
      <div style={{ display: "grid", gap: 3 }}>
        <span style={eyebrow}>{t("समाधान दर्ज करें", "Close the loop")}</span>
        <span style={muted}>
          {t("जवाब जाँचा जाता है: ठोस कार्रवाई, तारीख़ और ज़िम्मेदार अधिकारी है या नहीं, कहीं कॉपी-पेस्ट तो नहीं, और क्या यह इसी शिकायत के बारे में है। शिकायत तभी बंद होती है जब नागरिक पुष्टि करे:",
             "Your reply is checked for a concrete action, date and responsible official, for copy-paste across complaints, and for whether it addresses this complaint. The ticket closes only when the citizen confirms on")}{" "}
          <Link to={`/track/${ticketId}`} style={{ color: "var(--accent-primary)" }}>{t("सार्वजनिक स्थिति पेज", "the public tracking page")}</Link>
          .
        </span>
      </div>

      {history.length > 0 && (
        <ol style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 10 }}>
          {history.map((r) => (
            <li
              key={r.id}
              style={{
                padding: "10px 12px",
                borderRadius: "var(--radius-sm)",
                backgroundColor: "var(--bg-canvas)",
                border: "1px solid var(--border-subtle)",
                display: "grid",
                gap: 6,
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", gap: 8, flexWrap: "wrap" }}>
                <strong style={{ fontSize: "0.8125rem", color: scoreColor(r.integrity_score, r.integrity_verdict) }}>{t("जवाब की गुणवत्ता", "Integrity")}{r.integrity_score}/100 ·{" "}
                  {r.integrity_verdict === "specific" ? "specific reply" : "flagged"}
                  {r.flags_acknowledged ? " (sent despite flags)" : ""}
                </strong>
                <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
                  {r.officer_id} · {fmtDateTimeIN(r.created_at)}
                </span>
              </div>
              <span style={{ fontSize: "0.875rem", color: "var(--text-primary)" }}>{r.note_redacted}</span>
              {r.integrity_flags.length > 0 && (
                <span style={{ fontSize: "0.75rem", color: "var(--text-secondary)" }}>
                  {r.integrity_flags.map((f) => f.message).join(" · ")}
                </span>
              )}
              <span
                style={{
                  fontSize: "0.75rem",
                  fontWeight: 600,
                  color:
                    r.citizen_satisfied === true
                      ? "var(--status-auto-routed)"
                      : r.citizen_satisfied === false
                        ? "var(--status-reopened)"
                        : "var(--text-muted)",
                }}
              >
                {r.citizen_satisfied === true
                  ? t("नागरिक ने पुष्टि की कि हल हो गई", "Citizen confirmed it is fixed")
                  : r.citizen_satisfied === false
                    ? `${t("नागरिक ने फिर खोली", "Citizen reopened it")}: ${REASON_LABEL[r.feedback_reason ?? "other"] ?? r.feedback_reason}`
                    : t("नागरिक की पुष्टि बाकी", "Awaiting citizen confirmation")}
              </span>
            </li>
          ))}
        </ol>
      )}

      {canResolve ? (
        <div style={{ display: "grid", gap: 10 }}>
          <label htmlFor="resolution-note" style={{ fontSize: "0.8125rem", fontWeight: 600 }}>
            {status === "reopened" ? t("नया जवाब (नागरिक ने शिकायत फिर खोली है)", "New reply (the citizen reopened this ticket)") : t("नागरिक को जवाब: क्या कार्रवाई हुई?", "Reply to the citizen: what was done?")}
          </label>
          <textarea
            id="resolution-note"
            rows={3}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            disabled={submitting}
            placeholder="उदा. दिनांक 05/12 को अवर अभियंता ने निरीक्षण कर हैंडपंप का सिलेंडर बदला, जलापूर्ति चालू। फोटो संलग्न।"
            style={{
              width: "100%",
              backgroundColor: "var(--bg-canvas)",
              color: "var(--text-primary)",
              border: "1px solid var(--border-strong)",
              borderRadius: "var(--radius-sm)",
              padding: 10,
              fontSize: "0.875rem",
              fontFamily: "inherit",
              resize: "vertical",
            }}
          />
          {report && <IntegrityMeter report={report} stale={checking} />}
          {flagged && (
            <label style={{ display: "flex", gap: 8, alignItems: "flex-start", fontSize: "0.8125rem" }}>
              <input
                type="checkbox"
                checked={acknowledged}
                onChange={(e) => setAcknowledged(e.target.checked)}
              />
              <span>
                {t("मैंने चेतावनियाँ पढ़ लीं और फिर भी यह जवाब भेजना चाहता/चाहती हूँ। चेतावनियाँ ऑडिट में दर्ज होती हैं।",
                   "I have read the flags and still want to send this reply. The flags are recorded in the audit trail.")}
              </span>
            </label>
          )}
          {error && <p style={{ ...muted, color: "var(--status-reopened)" }}>{error}</p>}
          <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
            <Button size="sm" onClick={submit} disabled={submitDisabled} loading={submitting}>{t("जवाब भेजें और नागरिक से पुष्टि माँगें", "Send reply and ask citizen to confirm")}</Button>
            {verifiedOfficer && (
              <span data-testid="resolved-by-verified" style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>{t("सत्यापित अधिकारी के नाम पर दर्ज:", "Recorded under verified key:")}{" "}<strong style={{ fontFamily: "var(--font-mono)" }}>{verifiedOfficer}</strong>
              </span>
            )}
          </div>
        </div>
      ) : status === "resolved" ? (
        <div style={{ display: "grid", gap: 6 }}>
          <p style={muted}>{t("नागरिक की पुष्टि या शिकायत फिर खोलने की प्रतीक्षा है।", "Waiting for the citizen to confirm or reopen this ticket.")}</p>
          <p style={muted} data-testid="verification-call-note">
            {t("📞 संकेत नागरिक को अभी कॉल कर रहा है और पूछ रहा है कि समस्या सच में हल हुई या नहीं (बटन या आवाज़ से)। हाँ पर शिकायत बंद, नहीं पर फिर खुलेगी।",
              "📞 SANKET is calling the citizen now to ask, by keypad or voice, whether it is really fixed. Yes closes it; no reopens it.")}{" "}
            <Link to="/demo/phone" style={{ color: "var(--accent-primary)" }}>{t("डेमो: ब्राउज़र फ़ोन पर उठाएँ", "Demo: answer on the browser phone")}</Link>
          </p>
        </div>
      ) : status === "closed" ? (
        <p style={muted}>{t("नागरिक की पुष्टि के बाद शिकायत बंद हुई।", "Closed after the citizen confirmed the fix.")}</p>
      ) : (
        <p style={muted}>{t("पहले सही विभाग चुनें, फिर की गई कार्रवाई दर्ज करें।", "Confirm the department first (Override), then record what was done.")}</p>
      )}
    </section>
  );
}

function IntegrityMeter({ report, stale }: { report: IntegrityReport; stale: boolean }) {
  const { t } = useLocale();
  const color = scoreColor(report.score, report.verdict);
  return (
    <div
      aria-live="polite"
      style={{ display: "grid", gap: 8, opacity: stale ? 0.6 : 1, transition: "opacity 0.15s ease" }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
        <strong style={{ fontSize: "0.8125rem", color }}>
          {report.verdict === "specific" ? t("ठोस जवाब", "Specific reply") : t("जवाब बेहतर करें", "Needs a better reply")}
        </strong>
        <span style={{ fontFamily: "var(--font-mono)", fontSize: "0.75rem", color: "var(--text-secondary)" }}>
          integrity {report.score}/100
        </span>
      </div>
      <div
        style={{
          height: 6,
          borderRadius: "var(--radius-pill)",
          backgroundColor: "var(--bg-elevated)",
          overflow: "hidden",
        }}
      >
        <div style={{ width: `${report.score}%`, height: "100%", backgroundColor: color }} />
      </div>
      {report.flags.length > 0 && (
        <ul style={{ margin: 0, paddingLeft: 18, display: "grid", gap: 3 }}>
          {report.flags.map((f) => (
            <li
              key={f.code}
              style={{
                fontSize: "0.8125rem",
                color: f.severity === "high" ? "var(--status-reopened)" : "var(--status-abstained)",
              }}
            >
              {f.message}
            </li>
          ))}
        </ul>
      )}
      {report.strengths.length > 0 && (
        <span style={{ fontSize: "0.75rem", color: "var(--status-auto-routed)" }}>
          ✓ {report.strengths.join(" · ")}
        </span>
      )}
    </div>
  );
}
