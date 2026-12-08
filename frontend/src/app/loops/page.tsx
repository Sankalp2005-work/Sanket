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

  const t = data?.totals;
  return (
    <div style={{ display: "grid", gap: 16, maxWidth: 1100 }}>
      <header style={{ display: "grid", gap: 4 }}>
        <h1 style={{ fontSize: "1.375rem", margin: 0 }}>Loop Health · हर शिकायत का लूप</h1>
        <p style={{ margin: 0, fontSize: "0.875rem", color: "var(--text-muted)" }}>
          A complaint closes only when the citizen says it is fixed. This page shows every loop that is
          still open: past the deadline, escalated, waiting for the citizen&apos;s answer, or waiting for a
          helpline call. Nothing here can close a complaint.
        </p>
      </header>

      {error && (
        <div role="alert" style={{ ...card, color: "var(--status-reopened)" }}>
          {error}
        </div>
      )}

      <section style={card} aria-label="Loop watchdog">
        <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
          <div style={{ display: "grid", gap: 3 }}>
            <span style={eyebrow}>Loop watchdog</span>
            <span style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>
              Escalates overdue complaints (L2 → L3 → L4), reminds silent citizens on WhatsApp or by a voice
              call, and lists whom an agent must call.{" "}
              {data && data.sweep_interval_minutes > 0
                ? `Runs every ${data.sweep_interval_minutes} min.`
                : "Runs on demand here (set LOOP_SWEEP_INTERVAL_MINUTES to schedule it)."}
            </span>
          </div>
          <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
            <label style={{ fontSize: "0.8125rem", display: "flex", gap: 6, alignItems: "center" }}>
              Demo: days ahead
              <select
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
              {sweeping ? "Sweeping…" : "Run sweep now"}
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
        <div style={card}>Loading…</div>
      ) : (
        <>
          <section style={card} aria-label="Loop totals">
            <span style={eyebrow}>Where every complaint is</span>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(140px, 1fr))", gap: 10 }}>
              <Kpi label="Filed" value={fmtNumIN(t!.filed)} />
              <Kpi label="With departments" value={fmtNumIN(t!.open)} note={`${t!.pending_triage} in triage`} />
              <Kpi label="Past the deadline" value={fmtNumIN(t!.overdue)} tone="bad" />
              <Kpi label="Escalated (open)" value={fmtNumIN(t!.escalated_open)} tone="warn" />
              <Kpi
                label="Awaiting citizen's answer"
                value={fmtNumIN(t!.awaiting_citizen)}
                note={`${t!.reminded} reminded`}
                tone="warn"
              />
              <Kpi label="Helpline must call" value={fmtNumIN(t!.callback_needed)} tone="bad" />
              <Kpi
                label="Closed by the citizen"
                value={fmtNumIN(t!.closed_by_citizen)}
                note={
                  data.median_days_to_close !== null ? `median ${data.median_days_to_close} days to close` : undefined
                }
              />
              <Kpi
                label="Confirmed vs reopened"
                value={pct(data.citizen_confirmed_rate)}
                note={`${t!.reopened_ever} reopened at least once`}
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

          <section style={card} aria-label="By channel">
            <span style={eyebrow}>Every channel closes the same loop</span>
            <table style={{ borderCollapse: "collapse", width: "100%" }}>
              <thead>
                <tr>
                  <th style={th}>How the citizen came</th>
                  <th style={th}>Filed</th>
                  <th style={th}>Open</th>
                  <th style={th}>Awaiting citizen</th>
                  <th style={th}>Closed by citizen</th>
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
                Web entry points (tracked per submitted complaint)
              </span>
              {Object.keys(data.by_source ?? {}).length === 0 ? (
                <span style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>
                  No source-tagged web filings yet (QR posters and installed-app filings appear here).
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

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(420px, 1fr))", gap: 16, alignItems: "start" }}>
            <section style={card} aria-label="Callback list">
              <span style={eyebrow}>Helpline callback list · आज इन्हें कॉल करें</span>
              {data.callback_list.length === 0 ? (
                <span style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>No one is waiting for a call.</span>
              ) : (
                <table style={{ borderCollapse: "collapse", width: "100%" }}>
                  <thead>
                    <tr>
                      <th style={th}>Ticket</th>
                      <th style={th}>Department</th>
                      <th style={th}>Waiting</th>
                      <th style={th}>Number</th>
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

            <section style={card} aria-label="Most overdue">
              <span style={eyebrow}>Most overdue</span>
              {data.overdue_list.length === 0 ? (
                <span style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>Nothing is past its deadline.</span>
              ) : (
                <table style={{ borderCollapse: "collapse", width: "100%" }}>
                  <thead>
                    <tr>
                      <th style={th}>Ticket</th>
                      <th style={th}>Department</th>
                      <th style={th}>Late by</th>
                      <th style={th}>Now with</th>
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
