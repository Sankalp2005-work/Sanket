import { useLocale } from "@/lib/locale";
import { LoadingSkeleton } from "./LoadingSkeleton";

export interface ConfidenceBarProps {
  value: number;
  label?: string;
  highThreshold?: number;
  mediumThreshold?: number;
  loading?: boolean;
  error?: string | null;
}

export function ConfidenceBar({
  value,
  label,
  highThreshold = 80,
  mediumThreshold = 60,
  loading = false,
  error = null,
}: ConfidenceBarProps) {
  const { t } = useLocale();
  if (loading) {
    return <LoadingSkeleton variant="block" lines={1} height={14} />;
  }

  if (error) {
    return (
      <span style={{ fontSize: "0.75rem", color: "var(--error-text)" }}>
        {error}
      </span>
    );
  }

  const clamped = Math.max(0, Math.min(100, Math.round(value)));
  const fillColor =
    clamped >= highThreshold
      ? "var(--status-auto-routed)"
      : clamped >= mediumThreshold
        ? "var(--urgency-3)"
        : "var(--status-abstained)";

  return (
    <div style={{ display: "grid", gap: 4, minWidth: 120 }}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          fontSize: "0.75rem",
          color: "var(--text-secondary)",
        }}
      >
        <span>{label ?? t("भरोसा", "Confidence")}</span>
        <span
          style={{
            fontFamily: "var(--font-mono)",
            fontWeight: 600,
            color: fillColor,
          }}
        >
          {clamped}%
        </span>
      </div>
      <div
        role="progressbar"
        aria-valuenow={clamped}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={label ?? "Confidence score"}
        style={{
          height: 6,
          width: "100%",
          backgroundColor: "var(--bg-elevated)",
          borderRadius: "var(--radius-pill)",
          overflow: "hidden",
        }}
      >
        <div
          style={{
            height: "100%",
            width: `${clamped}%`,
            backgroundColor: fillColor,
            borderRadius: "var(--radius-pill)",
            transition: "width 0.2s ease",
          }}
        />
      </div>
    </div>
  );
}
