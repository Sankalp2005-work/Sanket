
import { useLocale } from "@/lib/locale";
import { useCallback, useEffect, useState, type CSSProperties } from "react";
import { Link } from "react-router-dom";
import { Kpi } from "@/components/ResolutionQualityPanel";
import { fmtNumIN } from "@/lib/india";
import {
  ApiError,
  fetchLoopHealth,
  runLoopSweep,
  type LoopHealth,
  type LoopSweepReport,
} from "@/lib/api";

const card: CSSProperties = {
  backgroundColor: "var(--bg-surface)",
  border: "1px solid var(--border-subtle)",
  borderRadius: "var(--radius-md)",
  padding: 16,
  display: "grid",
  gap: 12,
};

const eyebrow: CSSProperties = {
  fontSize: "0.6875rem",
  fontWeight: 700,
  letterSpacing: "0.08em",
  textTransform: "uppercase",
  color: "var(--accent-primary)",
};

const th: CSSProperties = {
  textAlign: "left",
  fontSize: "0.6875rem",
  color: "var(--text-muted)",
  fontWeight: 600,
  padding: "6px 8px",
  borderBottom: "1px solid var(--border-subtle)",
};
const td: CSSProperties = { fontSize: "0.8125rem", padding: "6px 8px", borderBottom: "1px solid var(--border-subtle)" };

const CHANNEL_LABEL: Record<string, string> = {
  phone: "📞 Phone call (IVR)",
  whatsapp: "💬 WhatsApp",
  intake: "🌐 Web + mobile number",
  csc: "🏢 CSC / helper",
  web_no_number: "🌐 Web, no number",
};

const SOURCE_LABEL: Record<string, string> = {
  qr: "📷 QR poster",
  pwa: "📲 Installed app (PWA)",
  web: "🌐 Web browser",
};

function pct(v: number | null | undefined): string {
  return v === null || v === undefined ? "—" : `${Math.round(v * 100)}%`;
}

/**
 * Loop health: is every complaint moving towards the citizen's own "yes, it is fixed"?
 * For the 1076 helpline supervisor and district nodal officers: what is overdue, what was
 * escalated, which citizens have not answered, and whom an agent must call today.
 */
export default function LoopHealthPage() {
  const { t } = useLocale();
  const [data, setData] = useState<LoopHealth | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [days, setDays] = useState(0);
  const [sweeping, setSweeping] = useState(false);
  const [report, setReport] = useState<LoopSweepReport | null>(null);

  const load = useCallback((simulate: number) => {
    fetchLoopHealth(simulate)
      .then((d) => {
        setData(d);
        setError(null);
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : "Could not reach the SANKET API."));
  }, []);

  useEffect(() => {
    load(days);
  }, [load, days]);

  const sweep = async () => {
    setSweeping(true);
    try {
      setReport(await runLoopSweep(days));
      load(days);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Sweep failed.");
    } finally {
      setSweeping(false);
    }
  };

  const totals = data?.totals;
  return (
    <div style={{ display: "grid", gap: 16, maxWidth: 1100 }}>
      <header style={{ display: "grid", gap: 4 }}>
        <h1 style={{ fontSize: "1.375rem", margin: 0 }}>{t("अनुवर्ती कार्रवाई", "Follow-up operations")}</h1>
        <p style={{ margin: 0, fontSize: "0.875rem", color: "var(--text-muted)" }}>
          {t("शिकायत तभी बंद होती है जब नागरिक कहे कि समस्या हल हो गई। यहाँ हर खुली शिकायत दिखती है: समय-सीमा पार, ऊपर भेजी गई, नागरिक के जवाब या हेल्पलाइन कॉल की प्रतीक्षा में। इस पेज से कोई शिकायत बंद नहीं होती।",
             "A complaint closes only when the citizen says it is fixed. This page shows every loop that is still open: past the deadline, escalated, waiting for the citizen’s answer, or waiting for a helpline call. Nothing here can close a complaint.")}
        </p>
      </header>

      {error && (
        <div role="alert" style={{ ...card, color: "var(--status-reopened)" }}>
          {error}
        </div>
      )}

      <section style={card} aria-label={t("समय-सीमा की निगरानी", "Loop watchdog")}>
        <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
          <div style={{ display: "grid", gap: 3 }}>
            <span style={eyebrow}>{t("समय-सीमा की निगरानी", "Loop watchdog")}</span>
            <span style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>
              {t("समय-सीमा पार शिकायतें ऊपर भेजता है (L2 → L3 → L4), चुप नागरिकों को WhatsApp या कॉल से याद दिलाता है, और बताता है किसे फ़ोन करना है।",
                 "Escalates overdue complaints (L2 → L3 → L4), reminds silent citizens on WhatsApp or by a voice call, and lists whom an agent must call.")}{" "}
              {data && data.sweep_interval_minutes > 0
                ? `Runs every ${data.sweep_interval_minutes} min.`
                : "Runs on demand here (set LOOP_SWEEP_INTERVAL_MINUTES to schedule it)."}
            </span>
          </div>
          <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
            <label style={{ fontSize: "0.8125rem", display: "flex", gap: 6, alignItems: "center" }}>{t("प्रदर्शन के लिए आगे के दिन", "Demo: days ahead")}<select
                value={days}
                onChange={(e) => setDays(Number(e.target.value))}
                data-testid="loop-days"
                style={{ padding: "4px 6px", borderRadius: "var(--radius-sm)" }}
              >
                {[0, 1, 3, 5, 8, 12, 20].map((d) => (
                  <option key={d} value={d}>
                    {d === 0 ? "today" : `+${d} days`}
                  </option>
                ))}
              </select>
            </label>
            <button
              type="button"
              onClick={sweep}
              disabled={sweeping}
              data-testid="loop-sweep"
              style={{
                padding: "6px 14px",
                borderRadius: "var(--radius-sm)",
                border: "1px solid var(--accent-primary)",
                background: "var(--accent-primary)",
                color: "#fff",
                fontWeight: 600,
                cursor: sweeping ? "wait" : "pointer",
              }}
            >
              {sweeping ? t("चल रहा है…", "Sweeping…") : t("अभी जाँच चलाएँ", "Run sweep now")}
            </button>
          </div>
        </div>
        {report && (
          <div data-testid="sweep-report" style={{ fontSize: "0.8125rem", display: "grid", gap: 4 }}>
            <strong>
              Checked {report.checked}: {report.escalated.length} escalated · {report.reminders.length} reminded ·{" "}
              {report.callbacks.length} sent to the callback list
            </strong>
            {report.escalated.slice(0, 5).map((e) => (
              <span key={`${e.ticket_id}-${e.level}`}>
                ⬆ <Link to={`/track/${e.ticket_id}`}>{e.ticket_id}</Link> → {e.to}: {e.why}
              </span>
            ))}
            {report.reminders.slice(0, 5).map((r) => (
              <span key={`${r.ticket_id}-r${r.reminder}`}>
                🔔 <Link to={`/track/${r.ticket_id}`}>{r.ticket_id}</Link> reminder {r.reminder} (WhatsApp ×{r.whatsapp},
                voice call ×{r.calls})
              </span>
            ))}
          </div>
        )}
      </section>

      {!data ? (
        <div style={card}>{t("लोड हो रहा है…", "Loading…")}</div>
      ) : (
        <>
          <section style={card} aria-label={t("शिकायतों की कुल स्थिति", "Loop totals")}>
            <span style={eyebrow}>{t("हर शिकायत कहाँ है", "Where every complaint is")}</span>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 120px), 1fr))", gap: 10 }}>
              <Kpi label={t("दर्ज", "Filed")} value={fmtNumIN(totals!.filed)} />
              <Kpi label={t("विभागों के पास", "With departments")} value={fmtNumIN(totals!.open)} note={t(`${totals!.pending_triage} जाँच में`, `${totals!.pending_triage} in triage`)} />
              <Kpi label={t("समय-सीमा पार", "Past the deadline")} value={fmtNumIN(totals!.overdue)} tone="bad" />
              <Kpi label={t("ऊपर भेजी गई (खुली)", "Escalated (open)")} value={fmtNumIN(totals!.escalated_open)} tone="warn" />
              <Kpi
                label={t("नागरिक के जवाब की प्रतीक्षा", "Awaiting citizen's answer")}
                value={fmtNumIN(totals!.awaiting_citizen)}
                note={`${totals!.reminded} reminded`}
                tone="warn"
              />
              <Kpi label={t("हेल्पलाइन को कॉल करना है", "Helpline must call")} value={fmtNumIN(totals!.callback_needed)} tone="bad" />
              <Kpi
                label={t("नागरिक ने बंद की", "Closed by the citizen")}
                value={fmtNumIN(totals!.closed_by_citizen)}
                note={
                  data.median_days_to_close !== null ? `median ${data.median_days_to_close} days to close` : undefined
                }
              />
              <Kpi
                label={t("पुष्टि बनाम फिर खुली", "Confirmed vs reopened")}
                value={pct(data.citizen_confirmed_rate)}
                note={`${totals!.reopened_ever} reopened at least once`}
              />
            </div>
            <div style={{ display: "flex", gap: 14, flexWrap: "wrap", fontSize: "0.8125rem" }}>
              {Object.entries(data.escalation_levels).map(([lvl, n]) => (
                <span key={lvl}>
                  <strong style={{ fontFamily: "var(--font-mono)" }}>{n}</strong> at {lvl}
                </span>
              ))}
            </div>
          </section>

          <section style={card} aria-label={t("माध्यम के अनुसार", "By channel")}>
            <span style={eyebrow}>{t("हर माध्यम से शिकायत एक ही तरह बंद होती है", "Every channel closes the same loop")}</span>
            <table style={{ borderCollapse: "collapse", width: "100%" }}>
              <thead>
                <tr>
                  <th style={th}>{t("शिकायत दर्ज करने का माध्यम", "How the citizen came")}</th>
                  <th style={th}>{t("दर्ज", "Filed")}</th>
                  <th style={th}>{t("खुली", "Open")}</th>
                  <th style={th}>{t("नागरिक की पुष्टि बाकी", "Awaiting citizen")}</th>
                  <th style={th}>{t("नागरिक ने बंद की", "Closed by citizen")}</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(data.by_channel)
                  .sort((a, b) => b[1].filed - a[1].filed)
                  .map(([ch, v]) => (
                    <tr key={ch} data-testid={`channel-${ch}`}>
                      <td style={td}>{CHANNEL_LABEL[ch] ?? ch}</td>
                      <td style={td}>{v.filed}</td>
                      <td style={td}>{v.open}</td>
                      <td style={td}>{v.awaiting_citizen}</td>
                      <td style={td}>{v.closed}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
            <div style={{ display: "grid", gap: 6, paddingTop: 6, borderTop: "1px solid var(--border-subtle)" }}>
              <span style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--text-secondary)" }}>
                {t("वेब से आने के रास्ते (हर शिकायत पर दर्ज)", "Web entry points (tracked per submitted complaint)")}
              </span>
              {Object.keys(data.by_source ?? {}).length === 0 ? (
                <span style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>
                  {t("अभी कोई चिह्नित वेब शिकायत नहीं (QR पोस्टर और ऐप से आई शिकायतें यहाँ दिखेंगी)।", "No source-tagged web filings yet (QR posters and installed-app filings appear here).")}
                </span>
              ) : (
                <div style={{ display: "flex", gap: 10, flexWrap: "wrap", fontSize: "0.8125rem" }}>
                  {Object.entries(data.by_source ?? {})
                    .sort((a, b) => b[1] - a[1])
                    .map(([src, count]) => (
                      <span
                        key={src}
                        data-testid={`source-${src}`}
                        style={{
                          padding: "4px 10px",
                          borderRadius: "var(--radius-pill)",
                          border: "1px solid var(--border-subtle)",
                          backgroundColor: "var(--bg-canvas)",
                        }}
                      >
                        {SOURCE_LABEL[src] ?? src}: <strong style={{ fontFamily: "var(--font-mono)" }}>{count}</strong>
                      </span>
                    ))}
                </div>
              )}
            </div>
          </section>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 420px), 1fr))", gap: 16, alignItems: "start" }}>
            <section style={card} aria-label={t("वापस कॉल की सूची", "Callback list")}>
              <span style={eyebrow}>{t("हेल्पलाइन से वापस कॉल की सूची", "Helpline callback list")}</span>
              {data.callback_list.length === 0 ? (
                <span style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>{t("कोई कॉल बाकी नहीं है।", "No one is waiting for a call.")}</span>
              ) : (
                <table style={{ borderCollapse: "collapse", width: "100%" }}>
                  <thead>
                    <tr>
                      <th style={th}>{t("टिकट", "Ticket")}</th>
                      <th style={th}>{t("विभाग", "Department")}</th>
                      <th style={th}>{t("प्रतीक्षा", "Waiting")}</th>
                      <th style={th}>{t("नंबर", "Number")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.callback_list.map((c) => (
                      <tr key={c.ticket_id}>
                        <td style={td}>
                          <Link to={`/track/${c.ticket_id}`}>{c.ticket_id}</Link>
                        </td>
                        <td style={td}>{c.department ?? "—"}</td>
                        <td style={td}>{c.days_waiting} d</td>
                        <td style={{ ...td, fontFamily: "var(--font-mono)" }}>{c.number ?? "none on file"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </section>

            <section style={card} aria-label={t("सबसे अधिक देरी वाली शिकायतें", "Most overdue")}>
              <span style={eyebrow}>{t("सबसे अधिक देरी वाली शिकायतें", "Most overdue")}</span>
              {data.overdue_list.length === 0 ? (
                <span style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>{t("किसी शिकायत की समय-सीमा नहीं बीती।", "Nothing is past its deadline.")}</span>
              ) : (
                <table style={{ borderCollapse: "collapse", width: "100%" }}>
                  <thead>
                    <tr>
                      <th style={th}>{t("टिकट", "Ticket")}</th>
                      <th style={th}>{t("विभाग", "Department")}</th>
                      <th style={th}>{t("देरी", "Late by")}</th>
                      <th style={th}>{t("अभी जिसके पास", "Now with")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.overdue_list.slice(0, 12).map((o) => (
                      <tr key={o.ticket_id}>
                        <td style={td}>
                          <Link to={`/track/${o.ticket_id}`}>{o.ticket_id}</Link>
                        </td>
                        <td style={td}>{o.department ?? "—"}</td>
                        <td style={td}>{o.days_overdue} d</td>
                        <td style={td}>{o.level}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  );
}
