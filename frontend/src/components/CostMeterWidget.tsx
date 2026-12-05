import type { CostMeterResponse, SystemHealthMetricsResponse } from "@/lib/api";
import { LoadingSkeleton } from "./LoadingSkeleton";

export interface CostMeterWidgetProps {
  costMeter: CostMeterResponse | null;
  systemHealth?: SystemHealthMetricsResponse | null;
  loading?: boolean;
}

export function CostMeterWidget({
  costMeter,
  systemHealth = null,
  loading = false,
}: CostMeterWidgetProps) {
  if (loading) {
    return <LoadingSkeleton variant="card" lines={2} />;
  }

  if (!costMeter) {
    return null;
  }

  return (
    <section
      aria-label="Live AI Cost Meter"
      style={{
        backgroundColor: "var(--bg-surface)",
        border: "1px solid var(--border-strong)",
        borderRadius: "var(--radius-md)",
        padding: 16,
        display: "grid",
        gap: 10,
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 10,
        }}
      >
        <div>
          <div
            style={{
              fontSize: "0.75rem",
              color: "var(--text-muted)",
              textTransform: "uppercase",
              letterSpacing: "0.04em",
            }}
          >
            Live Cost & Telemetry Meter (Last {costMeter.window_hours}h)
          </div>
          <div
            style={{
              fontSize: "1.25rem",
              fontWeight: 700,
              fontFamily: "var(--font-mono)",
              color: "var(--accent-primary)",
              marginTop: 2,
            }}
          >
            ₹{costMeter.cost_per_1000_inr.toFixed(2)} / 1,000 complaints
          </div>
        </div>

        <div
          style={{
            fontSize: "0.8125rem",
            fontFamily: "var(--font-mono)",
            color: "var(--text-secondary)",
          }}
        >
          ₹{costMeter.total_spend_inr.toFixed(4)} spent today •{" "}
          {costMeter.complaints_processed} complaints processed •{" "}
          {costMeter.auto_routed_count} auto-routed •{" "}
          {costMeter.abstained_count} abstained
        </div>
      </div>

      {systemHealth && systemHealth.per_call_type.length > 0 && (
        <div
          style={{
            display: "flex",
            gap: 12,
            flexWrap: "wrap",
            fontSize: "0.75rem",
            fontFamily: "var(--font-mono)",
            color: "var(--text-muted)",
            borderTop: "1px solid var(--border-subtle)",
            paddingTop: 8,
          }}
        >
          {systemHealth.per_call_type.map((ct) => (
            <span key={ct.call_type}>
              {ct.call_type}: {ct.call_count} calls | p95={ct.p95_latency_ms}ms |
              err={(ct.error_rate * 100).toFixed(1)}%
            </span>
          ))}
        </div>
      )}
    </section>
  );
}
