import type { AuditLogEntry } from "@/lib/api";
import { EmptyState } from "./EmptyState";
import { LoadingSkeleton } from "./LoadingSkeleton";
import { fmtDateTimeIN } from "@/lib/india";

export interface AuditTimelineProps {
  entries: AuditLogEntry[];
  loading?: boolean;
}

function actionColor(action: string): string {
  switch (action) {
    case "routed":
      return "var(--status-auto-routed)";
    case "abstained":
    case "canonicalisation_failed":
      return "var(--status-abstained)";
    case "overridden":
      return "var(--status-overridden)";
    case "resolved":
      return "var(--status-resolved)";
    case "reopened":
    case "dual_key_disagreement":
    case "prompt_injection_suspected":
    case "safety_alert":
      return "var(--status-reopened)";
    case "closed":
      return "var(--status-closed)";
    case "pii_redacted":
    case "sahayak_call_started":
      return "var(--urgency-1)";
    case "citizen_added_detail":
      return "var(--status-resolved)";
    default:
      return "var(--accent-primary)";
  }
}

export function AuditTimeline({ entries, loading = false }: AuditTimelineProps) {
  if (loading) {
    return <LoadingSkeleton variant="block" lines={4} />;
  }

  if (entries.length === 0) {
    return (
      <EmptyState
        title="No audit history"
        description="Audit entries appear here as the grievance moves through the pipeline."
      />
    );
  }

  return (
    <ol
      style={{
        listStyle: "none",
        margin: 0,
        padding: 0,
        display: "grid",
        gap: 12,
      }}
    >
      {entries.map((entry) => {
        const dotColor = actionColor(entry.action);
        return (
          <li
            key={entry.id}
            style={{
              display: "grid",
              gap: 6,
              padding: "12px 14px",
              borderRadius: "var(--radius-sm)",
              backgroundColor: "var(--bg-canvas)",
              border: "1px solid var(--border-subtle)",
              borderLeft: `3px solid ${dotColor}`,
            }}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                gap: 8,
                flexWrap: "wrap",
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span
                  style={{
                    fontFamily: "var(--font-mono)",
                    fontSize: "0.75rem",
                    fontWeight: 700,
                    color: dotColor,
                    textTransform: "uppercase",
                  }}
                >
                  {entry.action}
                </span>
                <span
                  style={{
                    fontSize: "0.75rem",
                    color: "var(--text-muted)",
                    fontFamily: "var(--font-mono)",
                  }}
                >
                  actor={entry.actor}
                </span>
                {entry.model_version && (
                  <span
                    style={{
                      fontSize: "0.75rem",
                      color: "var(--text-muted)",
                      fontFamily: "var(--font-mono)",
                    }}
                  >
                    model={entry.model_version}
                  </span>
                )}
                {entry.confidence_at_action !== null && (
                  <span
                    style={{
                      fontSize: "0.75rem",
                      color: "var(--text-secondary)",
                      fontFamily: "var(--font-mono)",
                    }}
                  >
                    conf={Math.round(entry.confidence_at_action * 100)}%
                  </span>
                )}
              </div>
              <time
                dateTime={entry.created_at}
                style={{
                  fontSize: "0.75rem",
                  color: "var(--text-muted)",
                  fontFamily: "var(--font-mono)",
                }}
              >
                {fmtDateTimeIN(entry.created_at)}
              </time>
            </div>
            <p
              style={{
                margin: 0,
                fontSize: "0.875rem",
                color: "var(--text-primary)",
                lineHeight: 1.45,
              }}
            >
              {entry.reason}
            </p>
          </li>
        );
      })}
    </ol>
  );
}
