"use client";

export interface SanketLogoProps {
  size?: "sm" | "md" | "lg";
  showFullForm?: boolean;
  inverted?: boolean;
}

const MARK_SIZE = {
  sm: 28,
  md: 34,
  lg: 54,
} as const;

export function SanketLogo({
  size = "md",
  showFullForm = false,
  inverted = false,
}: SanketLogoProps) {
  const iconPx = MARK_SIZE[size];
  const inkColor = inverted ? "var(--surface-dark-ink)" : "var(--text-primary)";
  const mutedColor = inverted
    ? "var(--surface-dark-muted)"
    : "var(--text-secondary)";

  return (
    <div
      style={{
        display: "inline-flex",
        flexDirection: showFullForm ? "column" : "row",
        alignItems: "center",
        gap: showFullForm ? 12 : 10,
        textAlign: showFullForm ? "center" : "left",
      }}
    >
      <div
        style={{
          display: "inline-flex",
          alignItems: "center",
          gap: size === "lg" ? 14 : 10,
        }}
      >
        <svg
          width={iconPx}
          height={iconPx}
          viewBox="0 0 48 48"
          fill="none"
          aria-hidden="true"
        >
          <rect
            x="2"
            y="2"
            width="44"
            height="44"
            rx="12"
            fill="var(--accent-primary)"
          />
          <rect
            x="2.75"
            y="2.75"
            width="42.5"
            height="42.5"
            rx="11.25"
            stroke="var(--accent-primary-contrast)"
            strokeOpacity="0.22"
            strokeWidth="1.5"
          />
          <circle
            cx="24"
            cy="24"
            r="13.5"
            stroke="var(--accent-primary-contrast)"
            strokeOpacity="0.35"
            strokeWidth="1.25"
            strokeDasharray="3 3"
          />
          <path
            d="M24 9.5L26.9 21.1L38.5 24L26.9 26.9L24 38.5L21.1 26.9L9.5 24L21.1 21.1L24 9.5Z"
            fill="var(--accent-primary-contrast)"
          />
          <circle cx="24" cy="24" r="3.2" fill="var(--accent-primary)" />
        </svg>

        <span
          style={{
            fontFamily: size === "lg" ? "var(--font-serif)" : "var(--font-sans)",
            fontSize:
              size === "lg"
                ? "2.5rem"
                : size === "md"
                  ? "1.1875rem"
                  : "1rem",
            fontWeight: size === "lg" ? 400 : 800,
            letterSpacing: size === "lg" ? "0.08em" : "0.05em",
            lineHeight: 1,
            color: inkColor,
          }}
        >
          SANKET
        </span>
      </div>

      {showFullForm && (
        <div
          style={{
            fontSize: size === "lg" ? "0.9375rem" : "0.75rem",
            fontWeight: 500,
            letterSpacing: "0.06em",
            color: mutedColor,
            maxWidth: 520,
            lineHeight: 1.45,
          }}
        >
          Smart Automated Navigation of Knowledge, Escalation &amp; Triage
        </div>
      )}
    </div>
  );
}
