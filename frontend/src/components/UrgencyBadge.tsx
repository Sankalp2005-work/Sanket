import { LoadingSkeleton } from "./LoadingSkeleton";

export type UrgencyLevel = 1 | 2 | 3 | 4 | 5;

export interface UrgencyBadgeProps {
  level: UrgencyLevel;
  showLabel?: boolean;
  loading?: boolean;
}

const URGENCY_META: Record<
  UrgencyLevel,
  { label: string; color: string; bg: string }
> = {
  1: { label: "Low", color: "var(--urgency-1)", bg: "var(--urgency-1-bg)" },
  2: { label: "Routine", color: "var(--urgency-2)", bg: "var(--urgency-2-bg)" },
  3: { label: "Medium", color: "var(--urgency-3)", bg: "var(--urgency-3-bg)" },
  4: { label: "High", color: "var(--urgency-4)", bg: "var(--urgency-4-bg)" },
  5: { label: "Critical", color: "var(--urgency-5)", bg: "var(--urgency-5-bg)" },
};

export function UrgencyBadge({
  level,
  showLabel = true,
  loading = false,
}: UrgencyBadgeProps) {
  if (loading) {
    return <LoadingSkeleton variant="block" lines={1} height={22} />;
  }

  const meta = URGENCY_META[level];

  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 6,
        padding: "3px 10px",
        borderRadius: "var(--radius-pill)",
        backgroundColor: meta.bg,
        color: meta.color,
        border: `1px solid ${meta.color}`,
        fontSize: "0.75rem",
        fontWeight: 700,
        whiteSpace: "nowrap",
      }}
    >
      <span style={{ fontFamily: "var(--font-mono)" }}>U{level}</span>
      {showLabel && <span>{meta.label}</span>}
    </span>
  );
}
