import type { SpikeAlertItem } from "@/lib/api";

export interface SpikeAlertProps {
  spikes: SpikeAlertItem[];
}

export function SpikeAlert({ spikes }: SpikeAlertProps) {
  if (spikes.length === 0) {
    return (
      <div
        style={{
          padding: "12px 16px",
          borderRadius: "var(--radius-md)",
          backgroundColor: "var(--bg-surface)",
          border: "1px solid var(--border-subtle)",
          fontSize: "0.875rem",
          color: "var(--text-muted)",
        }}
      >
        No active complaint spikes detected in the trailing 48-hour window.
      </div>
    );
  }

  return (
    <div
      role="region"
      aria-label="Active Spike Alerts"
      style={{
        display: "grid",
        gap: 10,
      }}
    >
      {spikes.map((spike, idx) => (
        <div
          key={`${spike.district_id}-${spike.department_id ?? "all"}-${spike.category}-${idx}`}
          role="alert"
          style={{
            padding: "12px 16px",
            borderRadius: "var(--radius-md)",
            backgroundColor: "var(--urgency-5-bg)",
            border: "1px solid var(--urgency-5)",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: 10,
          }}
        >
          <div style={{ display: "grid", gap: 2 }}>
            <span
              style={{
                fontSize: "0.75rem",
                fontWeight: 700,
                color: "var(--urgency-5)",
                textTransform: "uppercase",
                letterSpacing: "0.04em",
              }}
            >
              Spike Alert Detected
            </span>
            <span
              style={{
                fontSize: "0.9375rem",
                fontWeight: 600,
                color: "var(--text-primary)",
              }}
            >
              {spike.alert_message}
            </span>
          </div>
          {spike.department_name && (
            <span
              style={{
                fontFamily: "var(--font-mono)",
                fontSize: "0.75rem",
                padding: "4px 10px",
                borderRadius: "var(--radius-pill)",
                backgroundColor: "var(--bg-surface)",
                border: "1px solid var(--border-strong)",
                color: "var(--text-secondary)",
              }}
            >
              Dept: {spike.department_name}
            </span>
          )}
        </div>
      ))}
    </div>
  );
}
