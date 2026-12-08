import { useLocale } from "@/lib/locale";
import { useEffect, useState, type CSSProperties, type ReactNode } from "react";
import { fetchResolutionQuality, type ResolutionQualityResponse } from "@/lib/api";

const eyebrow: CSSProperties = {
  fontSize: "0.6875rem",
  fontWeight: 700,
  letterSpacing: "0.08em",
  textTransform: "uppercase",
  color: "var(--accent-primary)",
};

function pct(v: number | null | undefined): string {
  return v === null || v === undefined ? "—" : `${Math.round(v * 100)}%`;
}

/**
 * Disposal quality: are "resolved" tickets really resolved? Counts replies the Resolution
 * Integrity Check flagged (stock phrases, copy-paste, off-topic, promises) and how often
 * citizens reopened tickets, per department.
 */
export function ResolutionQualityPanel() {
  const { t } = useLocale();
  const [data, setData] = useState<ResolutionQualityResponse | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    fetchResolutionQuality()
      .then(setData)
      .catch(() => setFailed(true));
  }, []);

  if (failed || (data && data.total_resolutions === 0)) return null;

  return (
    <section
      aria-label="Disposal quality"
      style={{
        backgroundColor: "var(--bg-surface)",
        border: "1px solid var(--border-subtle)",
        borderRadius: "var(--radius-md)",
        padding: 16,
        display: "grid",
        gap: 12,
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", gap: 8, flexWrap: "wrap" }}>
        <div style={{ display: "grid", gap: 3 }}>
          <span style={eyebrow}>{t("निस्तारण की गुणवत्ता · क्या “हल” सच में हल है?", "Disposal quality · is \"resolved\" really resolved?")}</span>
          <span style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>
            {t("नागरिक तक पहुँचने से पहले हर जवाब जाँचा जाता है; नागरिक पुष्टि करते हैं या फिर खोलते हैं।", "Every officer reply is graded before the citizen sees it; citizens confirm or reopen.")}
          </span>
        </div>
        {data && (
          <span style={{ fontFamily: "var(--font-mono)", fontSize: "0.6875rem", color: "var(--text-muted)" }}>
            {data.checker_version}
          </span>
        )}
      </div>

      {!data ? (
        <span style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>{t("लोड हो रहा है…", "Loading…")}</span>
      ) : (
        <>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(130px, 1fr))",
              gap: 10,
            }}
          >
            <Kpi label={t("जाँचे गए जवाब", "Replies graded")} value={String(data.total_resolutions)} />
            <Kpi
              label={t("चिह्नित जवाब", "Flagged replies")}
              value={pct(data.flagged_rate)}
              note={`${data.flagged} of ${data.total_resolutions}`}
              tone="warn"
            />
            <Kpi label={t("कॉपी-पेस्ट जवाब", "Copy-paste stock replies")} value={String(data.copy_paste)} tone="warn" />
            <Kpi
              label={t("नागरिकों ने फिर खोलीं", "Reopened by citizens")}
              value={pct(data.reopen_rate)}
              note={`${data.citizen_reopened} reopened · ${data.citizen_confirmed} confirmed`}
              tone="bad"
            />
            <Kpi label={t("औसत गुणवत्ता", "Avg integrity")} value={data.avg_score === null ? "—" : `${data.avg_score}/100`} />
          </div>

          <details>
            <summary style={{ cursor: "pointer", fontSize: "0.8125rem", fontWeight: 600 }}>
              {t("विभाग-वार और सबसे ज़्यादा दोहराए गए जवाब", "By department and most repeated replies")}
            </summary>
            <div style={{ display: "grid", gap: 8, marginTop: 10 }}>
              {data.by_department.map((d) => (
                <div
                  key={d.department_code}
                  style={{
                    display: "grid",
                    gridTemplateColumns: "minmax(140px, 1.2fr) 2fr auto",
                    gap: 10,
                    alignItems: "center",
                    fontSize: "0.8125rem",
                  }}
                >
                  <span>{d.department_name}</span>
                  <div
                    title={`${d.flagged} of ${d.resolutions} replies flagged`}
                    style={{
                      height: 8,
                      borderRadius: "var(--radius-pill)",
                      backgroundColor: "var(--bg-elevated)",
                      overflow: "hidden",
                    }}
                  >
                    <div
                      style={{
                        width: pct(d.flagged_rate),
                        height: "100%",
                        backgroundColor: "var(--status-reopened)",
                      }}
                    />
                  </div>
                  <span style={{ fontFamily: "var(--font-mono)", fontSize: "0.75rem", color: "var(--text-secondary)" }}>
                    {pct(d.flagged_rate)} flagged · {d.reopened} reopened
                  </span>
                </div>
              ))}
              {data.most_repeated_replies.length > 0 && (
                <div style={{ display: "grid", gap: 4, marginTop: 6 }}>
                  <span style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--text-muted)" }}>
                    Most repeated replies (same text sent on many complaints)
                  </span>
                  {data.most_repeated_replies.map((r) => (
                    <span key={r.note} style={{ fontSize: "0.8125rem" }}>
                      <strong style={{ fontFamily: "var(--font-mono)" }}>×{r.count}</strong> “{r.note}”
                    </span>
                  ))}
                </div>
              )}
            </div>
          </details>
        </>
      )}
    </section>
  );
}

export function Kpi({
  label,
  value,
  note,
  tone,
}: {
  label: string;
  value: string;
  note?: ReactNode;
  tone?: "warn" | "bad";
}) {
  const color =
    tone === "bad" ? "var(--status-reopened)" : tone === "warn" ? "var(--status-abstained)" : "var(--text-primary)";
  return (
    <div
      style={{
        padding: "10px 12px",
        borderRadius: "var(--radius-sm)",
        backgroundColor: "var(--bg-canvas)",
        border: "1px solid var(--border-subtle)",
        display: "grid",
        gap: 2,
      }}
    >
      <span style={{ fontSize: "0.6875rem", color: "var(--text-muted)", fontWeight: 600 }}>{label}</span>
      <strong style={{ fontSize: "1.25rem", color }}>{value}</strong>
      {note && <span style={{ fontSize: "0.6875rem", color: "var(--text-muted)" }}>{note}</span>}
    </div>
  );
}
