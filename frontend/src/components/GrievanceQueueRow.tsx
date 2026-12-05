import type { GrievanceListItem } from "@/lib/api";

export interface GrievanceQueueRowProps {
  item: GrievanceListItem;
}

const MODE_LABELS: Record<string, string> = {
  text: "TXT",
  voice: "VOX",
  photo: "IMG",
};

export function GrievanceQueueRow({ item }: GrievanceQueueRowProps) {
  return (
    <div style={{ display: "grid", gap: 4 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
        <span
          style={{
            fontFamily: "var(--font-mono)",
            fontSize: "0.6875rem",
            fontWeight: 700,
            padding: "2px 6px",
            borderRadius: "var(--radius-sm)",
            backgroundColor: "var(--bg-elevated)",
            border: "1px solid var(--border-strong)",
            color: "var(--text-secondary)",
          }}
        >
          {MODE_LABELS[item.input_mode] ?? item.input_mode.toUpperCase()}
        </span>
        <span
          style={{
            fontFamily: "var(--font-mono)",
            fontSize: "0.8125rem",
            fontWeight: 600,
            color: "var(--accent-primary)",
          }}
        >
          {item.ticket_id}
        </span>
        <span
          style={{
            fontFamily: "var(--font-mono)",
            fontSize: "0.6875rem",
            color: "var(--text-muted)",
          }}
        >
          [{item.language}]
        </span>
        {item.duplicate_count && item.duplicate_count > 1 && (
          <span
            style={{
              fontFamily: "var(--font-mono)",
              fontSize: "0.6875rem",
              fontWeight: 700,
              padding: "2px 7px",
              borderRadius: "var(--radius-pill)",
              backgroundColor: "var(--urgency-3-bg)",
              color: "var(--urgency-3)",
              border: "1px solid var(--urgency-3)",
            }}
          >
            {item.duplicate_count} similar merged
          </span>
        )}
      </div>
      <div
        style={{
          fontSize: "0.8125rem",
          color: "var(--text-primary)",
          lineHeight: 1.35,
          maxWidth: 380,
          overflow: "hidden",
          textOverflow: "ellipsis",
          whiteSpace: "nowrap",
        }}
        title={item.snippet}
      >
        {item.snippet}
      </div>
    </div>
  );
}
