"use client";
import { useLocale } from "@/lib/locale";


import { useEffect, useState, type CSSProperties, type FormEvent } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { Button, CitizenChannels } from "@/components";
import { Icon } from "@/components/Icon";
import { SaveTicketButton } from "@/components/SaveTicketButton";
import {
  ApiError,
  eraseMyNumber,
  getCitizenToken,
  submitCitizenFeedback,
  trackTicket,
  type FeedbackReason,
  type TrackResponse,
} from "@/lib/api";
import { fmtDateIN, fmtDateTimeIN } from "@/lib/india";

const card: CSSProperties = {
  backgroundColor: "var(--bg-surface)",
  border: "1px solid var(--border-subtle)",
  borderRadius: "var(--radius-md)",
  padding: 20,
  display: "grid",
  gap: 14,
};

const label: CSSProperties = {
  fontSize: "0.6875rem",
  fontWeight: 600,
  letterSpacing: "0.05em",
  textTransform: "uppercase",
  color: "var(--text-muted)",
};

const ESCALATION_LABEL: Record<number, [string, string]> = {
  1: ["वरिष्ठ अधिकारी को भेजी गई (L2)", "Escalated to the district nodal officer"],
  2: ["ज़िलाधिकारी कार्यालय (L3)", "Escalated to the DM's office"],
  3: ["राज्य निगरानी प्रकोष्ठ (L4)", "Escalated to the state monitoring cell"],
};

const STAGE_COLOR: Record<string, string> = {
  resolved: "var(--status-resolved)",
  reopened: "var(--status-reopened)",
  closed: "var(--status-closed)",
  abstained: "var(--status-abstained)",
  safety_alert: "var(--status-reopened)",
};

function fmtDate(iso: string | null): string {
  if (!iso) return "—";
  return fmtDateIN(iso);
}

/**
 * Public complaint tracking (no login, no personal data). The citizen sees where the
 * complaint is, the department's reply, and confirms the fix or reopens the ticket:
 * the online version of the 1076 feedback call.
 */
const safetyBanner = {
  padding: "12px 14px",
  borderRadius: "var(--radius-md)",
  border: "1px solid var(--status-reopened)",
  backgroundColor: "var(--status-reopened-bg)",
  color: "var(--status-reopened)",
  fontWeight: 600,
  fontSize: "0.9375rem",
} as const;

export default function TrackPage() {
  const { t } = useLocale();
  const params = useParams<{ ticketId?: string }>();
  const { hash } = useLocation();
  const navigate = useNavigate();
  const [query, setQuery] = useState(params.ticketId ?? "");
  const [data, setData] = useState<TrackResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<"not-found" | "unavailable" | null>(null);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    const ticket = params.ticketId ?? "";
    setQuery(ticket);
    setData(null);
    setError(null);
    setLoading(Boolean(ticket));
    if (!ticket) return;

    const request = new AbortController();
    void trackTicket(ticket, request.signal)
      .then((result) => {
        if (!request.signal.aborted) setData(result);
      })
      .catch((err: unknown) => {
        if (request.signal.aborted) return;
        setError(err instanceof ApiError && err.statusCode === 404 ? "not-found" : "unavailable");
      })
      .finally(() => {
        if (!request.signal.aborted) setLoading(false);
      });
    return () => request.abort();
  }, [params.ticketId, retry]);

  const loadedTicket = data?.ticket_id;
  useEffect(() => {
    if (!loadedTicket || !hash) return;
    const target = document.getElementById(hash.slice(1));
    if (target) target.focus({ preventScroll: true });
    target?.scrollIntoView({ block: "start" });
  }, [loadedTicket, hash]);

  const onSearch = (e: FormEvent) => {
    e.preventDefault();
    const t = query.trim().toUpperCase();
    if (!t) return;
    if (t === params.ticketId) setRetry((attempt) => attempt + 1);
    else navigate(`/track/${encodeURIComponent(t)}`);
  };

  return (
    <div className="sanket-journey">
      <header className="sanket-journey-heading">
        <h1>{t("शिकायत की स्थिति", "Track your complaint")}</h1>
        <p>{t("अपना टिकट नंबर डालें। इस पेज पर कोई व्यक्तिगत जानकारी नहीं दिखाई जाती।", "Enter your ticket number. No personal details are shown on this page.")}</p>
      </header>

      <form className="sanket-track-form" onSubmit={onSearch}>
        <label htmlFor="track-ticket">{t("टिकट नंबर", "Ticket number")}</label>
        <div className="sanket-track-fields">
          <input
            className="citizen-ticket-input"
            id="track-ticket"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="SANKET-2026-XXXXXX"
            autoComplete="off"
            autoCapitalize="characters"
            spellCheck={false}
            required
          />
          <Button type="submit" loading={loading} disabled={!query.trim()}>{t("देखें", "Track")}</Button>
        </div>
      </form>

      {loading && <p role="status">{t("शिकायत खोज रहे हैं…", "Looking up your complaint…")}</p>}
      {error && (
        <p role="alert" style={{ margin: 0, color: "var(--error-text)" }}>
          {error === "not-found"
            ? t("इस नंबर की कोई शिकायत नहीं मिली। रसीद पर नंबर जाँचें।", "Check the ticket number on your receipt.")
            : t("सेवा उपलब्ध नहीं है। फिर कोशिश करें।", "Couldn’t load the complaint. Please try again.")}
        </p>
      )}

      {!params.ticketId && !data && !loading && (
        <section className="track-empty" aria-labelledby="track-empty-title">
          <h2 id="track-empty-title">{t("टिकट नंबर कहाँ मिलेगा?", "Where is my ticket number?")}</h2>
          <ul>
            <li><Icon name="ticket" size={20} /><span><strong>{t("रसीद पर", "On the receipt")}</strong>{t("शिकायत भेजते ही स्क्रीन पर दिखी रसीद, जैसे SANKET-2026-A3F9C1।", "The receipt shown right after you submitted, like SANKET-2026-A3F9C1.")}</span></li>
            <li><Icon name="message" size={20} /><span><strong>{t("SMS या WhatsApp पर", "By SMS or WhatsApp")}</strong>{t("नंबर दिया था तो रसीद संदेश में भी है।", "If you gave a number, the receipt message has it too.")}</span></li>
            <li><Icon name="phone" size={20} /><span><strong>{t("1076 पर", "On 1076")}</strong>{t("नंबर खो गया हो तो हेल्पलाइन से पूछें।", "Lost it? Ask the helpline.")}</span></li>
          </ul>
          <div className="track-empty-actions">
            <Link className="ui-btn ui-btn--secondary ui-btn--sm" to="/intake"><Icon name="pen" size={16} /> {t("नई शिकायत दर्ज करें", "File a new complaint")}</Link>
            <Link className="ui-link-arrow" to="/help?video=track-and-confirm#videos"><Icon name="play" size={16} /> {t("स्थिति देखने का वीडियो", "Watch how tracking works")}</Link>
          </div>
        </section>
      )}

      {data && <TrackDetails key={data.ticket_id} data={data} onUpdated={setData} />}
    </div>
  );
}

const PROGRESS_STEPS: [string, string][] = [
  ["दर्ज हुई", "Filed"],
  ["विभाग के पास", "With the department"],
  ["समाधान की सूचना", "Fix reported"],
  ["बंद", "Closed"],
];

function progressIndex(status: string): number {
  if (status === "pending") return 0;
  if (status === "resolved") return 2;
  if (status === "closed") return 3;
  return 1;
}

/** Where the complaint is, as four steps a citizen can read at a glance. */
function TrackProgress({ status }: { status: string }) {
  const { t } = useLocale();
  const current = progressIndex(status);
  return (
    <ol className="track-progress" aria-label={t("शिकायत की प्रगति", "Complaint progress")}>
      {PROGRESS_STEPS.map(([hi, en], index) => {
        const state = index < current || status === "closed" ? "done" : index === current ? "current" : "todo";
        return (
          <li key={en} data-state={state} aria-current={state === "current" ? "step" : undefined}>
            <span className="track-progress-dot" aria-hidden="true">{state === "done" ? "✓" : index + 1}</span>
            <span>{t(hi, en)}</span>
          </li>
        );
      })}
    </ol>
  );
}

function TrackDetails({ data, onUpdated }: { data: TrackResponse; onUpdated: (d: TrackResponse) => void }) {
  const { t } = useLocale();
  const navigate = useNavigate();
  const color = STAGE_COLOR[data.status] ?? "var(--status-auto-routed)";
  const [verified, setVerified] = useState(() => getCitizenToken(data.ticket_id) !== null);
  useEffect(() => setVerified(getCitizenToken(data.ticket_id) !== null), [data.ticket_id]);
  return (
    <>
      <section style={card} aria-label="Complaint status">
        <div style={{ display: "flex", justifyContent: "space-between", gap: 10, flexWrap: "wrap" }}>
          <div style={{ display: "grid", gap: 2 }}>
            <span style={label}>{data.ticket_id}</span>
            <strong style={{ fontSize: "1.25rem", color }}>{t(data.stage_hi, data.stage_en)}</strong>
          </div>
          {data.overdue && (
            <span
              style={{
                alignSelf: "flex-start",
                padding: "4px 10px",
                borderRadius: "var(--radius-pill)",
                backgroundColor: "var(--status-reopened-bg)",
                color: "var(--status-reopened)",
                fontSize: "0.75rem",
                fontWeight: 700,
              }}
            >{t("समय-सीमा पार", "Past the deadline")}</span>
          )}
          {(data.escalation_level ?? 0) > 0 && data.status !== "closed" && (
            <span
              data-testid="escalation-level"
              style={{
                alignSelf: "flex-start",
                padding: "4px 10px",
                borderRadius: "var(--radius-pill)",
                backgroundColor: "var(--status-abstained-bg, var(--bg-canvas))",
                color: "var(--status-abstained, var(--text-primary))",
                fontSize: "0.75rem",
                fontWeight: 700,
              }}
            >
              ⬆ {t(...ESCALATION_LABEL[Math.min(3, data.escalation_level ?? 0)])}
            </span>
          )}
        </div>
        <TrackProgress status={data.status} />
        <div className="citizen-account-inline">
          <SaveTicketButton ticket={data.ticket_id} />
          <Link className="ui-link-arrow" to="/my-complaints">{t("मेरी शिकायतें", "My complaints")} <Icon name="arrow" size={16} /></Link>
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 12 }}>
          <Field k={t("विभाग", "Department")} v={data.department_name ?? t("निर्धारण हो रहा है", "Being assigned")} />
          <Field k={t("ज़िला", "District")} v={data.district_name ?? "—"} />
          <Field k={t("श्रेणी", "Category")} v={data.category ?? "—"} />
          <Field k={t("दर्ज", "Filed")} v={`${fmtDate(data.filed_at)} (${t(`${data.days_open} दिन`, `${data.days_open} days`)})`} />
          <Field k={t("समय-सीमा", "Due by")} v={data.sla_due_at ? fmtDate(data.sla_due_at) : "—"} />
        </div>
      </section>

      {data.timeline.some((e) => e.event === "safety_alert") && data.status !== "closed" && (
        <div role="alert" data-testid="safety-alert" style={safetyBanner}>{t("🚨 आपकी जान या सुरक्षा को खतरा हो तो तुरंत 112 पर कॉल करें।", "If anyone is in danger, call 112 now.")}</div>
      )}

      {data.latest_reply && (
        <section style={card} aria-label={t("विभाग का जवाब", "Department reply")}>
          <span style={label}>{t("विभाग का जवाब", "Department's reply")}</span>
          <p style={{ margin: 0, fontSize: "0.9375rem", lineHeight: 1.6 }}>{data.latest_reply}</p>
        </section>
      )}

      {data.feedback_allowed ? (
        <FeedbackForm data={data} onUpdated={onUpdated} locked={Boolean(data.verification_required) && !verified} />
      ) : data.feedback ? (
        <section style={card}>
          <span style={{ fontSize: "0.9375rem" }}>
            {data.feedback.satisfied
              ? t("धन्यवाद। आपकी पुष्टि के बाद शिकायत बंद की गई।", "Thank you. The complaint was closed after your confirmation.")
              : t("आपकी शिकायत पुनः खोली गई और विभाग को वापस भेजी गई।", "Your complaint was reopened and sent back to the department.")}
          </span>
        </section>
      ) : null}

      <CitizenChannels ticketId={data.ticket_id} onVerified={() => setVerified(true)} />

      {data.timeline.length > 0 && (
        <section style={card} aria-label="Timeline">
          <span style={label}>{t("क्या हुआ", "What happened")}</span>
          <ol style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 10 }}>
            {data.timeline.map((e, i) => (
              <li key={`${e.event}-${i}`} style={{ display: "grid", gridTemplateColumns: "14px 1fr", gap: 10 }}>
                <span
                  aria-hidden
                  style={{
                    width: 10,
                    height: 10,
                    marginTop: 5,
                    borderRadius: "50%",
                    backgroundColor: STAGE_COLOR[e.event] ?? "var(--accent-primary)",
                  }}
                />
                <div style={{ display: "grid" }}>
                  <span style={{ fontSize: "0.9375rem" }}>{t(e.label_hi, e.label_en)}</span>
                  <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
                    {fmtDateTimeIN(e.at)}
                  </span>
                </div>
              </li>
            ))}
          </ol>
        </section>
      )}

      <section
        style={{ ...card, border: "1px solid var(--accent-primary-border)", backgroundColor: "var(--accent-primary-soft)" }}
        aria-label="SANKET Sahayak"
      >
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
          <div style={{ display: "grid", gap: 2, flex: "1 1 260px" }}>
            <strong style={{ fontSize: "0.9375rem" }}>{t("सहायक से पूछें", "Ask Sahayak")}</strong>
            <span style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
              {t("आगे क्या होगा और कब तक, जानें या अधिकारी के लिए जानकारी जोड़ें।", "Find out what happens next and when, or add details for the officer.")}
            </span>
          </div>
          <Button onClick={() => navigate(`/sahayak/${data.ticket_id}`, { state: { autoStart: true } })}>{t("📞 बात करें", "Talk to Sahayak")}</Button>
        </div>
      </section>

      <MyNumberSection ticketId={data.ticket_id} verified={verified} onErased={() => setVerified(false)} />
    </>
  );
}

/** DPDP right to erasure: a verified citizen deletes their number from every complaint. */
function MyNumberSection({
  ticketId,
  verified,
  onErased,
}: {
  ticketId: string;
  verified: boolean;
  onErased: () => void;
}) {
  const { t } = useLocale();
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const erase = async () => {
    setBusy(true);
    setError(null);
    try {
      const r = await eraseMyNumber(ticketId);
      setDone(r.erased);
      setConfirming(false);
      onErased();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not delete the number");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section style={{ ...card, gap: 8 }} aria-label="Your mobile number" data-testid="my-number">
      <span style={label}>{t("आपका नंबर", "Your number")}</span>
      {done !== null ? (
        <span style={{ fontSize: "0.875rem" }} data-testid="number-erased">
          {t(`आपका नंबर मिटा दिया गया (${done})। अब इस नंबर पर संदेश या कॉल नहीं आएगी।`,
             `Your number was deleted (${done}). You will get no more messages or calls on it.`)}
        </span>
      ) : verified ? (
        confirming ? (
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
            <span style={{ fontSize: "0.875rem" }}>{t("पक्का? इसके बाद अपडेट और पुष्टि की कॉल नहीं आएगी।", "Sure? You will stop getting updates and the confirmation call.")}</span>
            <Button variant="destructive" onClick={erase} disabled={busy} data-testid="erase-confirm">{t("हाँ, मिटाएँ", "Yes, delete")}</Button>
            <Button variant="secondary" onClick={() => setConfirming(false)} disabled={busy}>{t("रहने दें", "Keep it")}</Button>
          </div>
        ) : (
          <div>
            <Button variant="secondary" onClick={() => setConfirming(true)} data-testid="erase-number">{t("🗑 मेरा नंबर हटाएँ", "Delete my number")}</Button>
          </div>
        )
      ) : (
        <span style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>{t("नंबर हटाने के लिए ऊपर OTP से पुष्टि करें, या WhatsApp पर DELETE भेजें।", "To delete your number, verify it with the one-time code above, or send DELETE on WhatsApp.")}</span>
      )}
      {error && (
        <span role="alert" style={{ fontSize: "0.8125rem", color: "var(--status-reopened)" }}>
          {error}
        </span>
      )}
      <Link className="sanket-tap-link" to="/privacy" style={{ fontSize: "0.8125rem" }}>{t("गोपनीयता सूचना", "Privacy notice")}</Link>
    </section>
  );
}

function Field({ k, v }: { k: string; v: string }) {
  return (
    <div style={{ display: "grid", gap: 2 }}>
      <span style={label}>{k}</span>
      <span style={{ fontSize: "0.9375rem" }}>{v}</span>
    </div>
  );
}

function FeedbackForm({
  data,
  onUpdated,
  locked,
}: {
  data: TrackResponse;
  onUpdated: (d: TrackResponse) => void;
  locked: boolean;
}) {
  const { t } = useLocale();
  const [unsolved, setUnsolved] = useState(false);
  const [reason, setReason] = useState<FeedbackReason | null>(null);
  const [comment, setComment] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const send = async (satisfied: boolean) => {
    setSending(true);
    setError(null);
    try {
      onUpdated(
        await submitCitizenFeedback(data.ticket_id, {
          satisfied,
          reason: satisfied ? undefined : (reason ?? undefined),
          comment: comment.trim() || undefined,
        })
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not send feedback.");
    } finally {
      setSending(false);
    }
  };

  return (
    <section id="respond-to-fix" tabIndex={-1} style={card} aria-label={t("पुष्टि करें या फिर खोलें", "Confirm or reopen")}>
      <strong style={{ fontSize: "1rem" }}>{t("क्या आपकी समस्या हल हो गई?", "Is your problem solved?")}</strong>
      {locked ? (
        <p style={{ margin: 0, fontSize: "0.875rem", color: "var(--text-secondary)" }} data-testid="feedback-locked">
          <Link className="ui-link-arrow" to="#verify-mobile">{t("जवाब देने से पहले अपना मोबाइल सत्यापित करें", "Verify your mobile before responding")} <Icon name="arrow" size={16} /></Link>
        </p>
      ) : !unsolved ? (
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <Button onClick={() => void send(true)} loading={sending}>{t("हाँ, हल हो गई", "Yes, solved")}</Button>
          <Button variant="destructive" onClick={() => setUnsolved(true)} disabled={sending}>{t("नहीं", "No, still a problem")}</Button>
        </div>
      ) : (
        <div style={{ display: "grid", gap: 10 }}>
          <span style={{ fontSize: "0.875rem" }}>{t("कारण चुनें", "Tell us why")}</span>
          <div style={{ display: "grid", gap: 6 }}>
            {Object.entries(data.feedback_reasons).map(([code, [en, hi]]) => (
              <label key={code} style={{ display: "flex", gap: 8, alignItems: "center", fontSize: "0.875rem" }}>
                <input
                  type="radio"
                  name="reason"
                  checked={reason === code}
                  onChange={() => setReason(code as FeedbackReason)}
                />
                {t(hi, en)}
              </label>
            ))}
          </div>
          <textarea
            rows={2}
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            maxLength={500}
            placeholder={t("और कुछ बताना चाहें (वैकल्पिक)", "Anything else (optional)")}
            style={{
              backgroundColor: "var(--bg-canvas)",
              color: "var(--text-primary)",
              border: "1px solid var(--border-strong)",
              borderRadius: "var(--radius-sm)",
              padding: 10,
              fontFamily: "inherit",
              fontSize: "0.875rem",
            }}
          />
          <div style={{ display: "flex", gap: 10 }}>
            <Button variant="destructive" onClick={() => void send(false)} disabled={!reason} loading={sending}>{t("शिकायत फिर से खोलें", "Reopen complaint")}</Button>
            <Button variant="secondary" onClick={() => setUnsolved(false)} disabled={sending}>{t("वापस", "Back")}</Button>
          </div>
        </div>
      )}
      {error && <p role="alert" style={{ margin: 0, color: "var(--status-reopened)", fontSize: "0.8125rem" }}>{error}</p>}
    </section>
  );
}
