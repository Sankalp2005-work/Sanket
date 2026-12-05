export type SkeletonVariant = "card" | "row" | "block";

export interface LoadingSkeletonProps {
  variant?: SkeletonVariant;
  lines?: number;
  height?: number;
  label?: string;
}

export function LoadingSkeleton({
  variant = "block",
  lines = 3,
  height = 16,
  label = "Loading content",
}: LoadingSkeletonProps) {
  if (variant === "card") {
    return (
      <div
        role="status"
        aria-label={label}
        style={{
          backgroundColor: "var(--bg-surface)",
          border: "1px solid var(--border-subtle)",
          borderRadius: "var(--radius-md)",
          padding: 16,
          display: "grid",
          gap: 10,
        }}
      >
        <div className="sanket-skeleton" style={{ height: 18, width: "45%" }} />
        <div className="sanket-skeleton" style={{ height: 14, width: "90%" }} />
        <div className="sanket-skeleton" style={{ height: 14, width: "70%" }} />
      </div>
    );
  }

  if (variant === "row") {
    return (
      <div
        role="status"
        aria-label={label}
        style={{
          display: "grid",
          gridTemplateColumns: "1fr 2fr 1fr",
          gap: 12,
          padding: "10px 0",
        }}
      >
        <div className="sanket-skeleton" style={{ height }} />
        <div className="sanket-skeleton" style={{ height }} />
        <div className="sanket-skeleton" style={{ height }} />
      </div>
    );
  }

  return (
    <div
      role="status"
      aria-label={label}
      style={{ display: "grid", gap: 8 }}
    >
      {Array.from({ length: lines }).map((_, idx) => (
        <div
          key={idx}
          className="sanket-skeleton"
          style={{
            height,
            width: idx === lines - 1 ? "65%" : "100%",
          }}
        />
      ))}
    </div>
  );
}
