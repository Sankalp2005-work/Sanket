export interface SanketLogoProps {
  size?: "sm" | "md" | "lg";
  showFullForm?: boolean;
  inverted?: boolean;
  /** Small label after the name, e.g. "Officer workspace". */
  tag?: string;
}

const MARK_SIZE = { sm: 36, md: 42, lg: 56 } as const;

/** The same mark and wordmark as the citizen desk (public/desk/mark.svg), drawn inline. */
export function SanketLogo({ size = "md", showFullForm = false, inverted = false, tag }: SanketLogoProps) {
  const px = MARK_SIZE[size];
  return (
    <span className={`sanket-logo sanket-logo--${size}${inverted ? " sanket-logo--inverted" : ""}`}>
      <svg width={px} height={px} viewBox="0 0 48 48" aria-hidden="true">
        <rect width="48" height="48" rx="12" fill={inverted ? "#f7edcf" : "#173e34"} />
        <g fill="none" stroke={inverted ? "#173e34" : "#f7edcf"} strokeWidth="1.6">
          <path d="M24 5c0 10.5-8.5 19-19 19 10.5 0 19 8.5 19 19 0-10.5 8.5-19 19-19-10.5 0-19-8.5-19-19Z" />
          <path d="M24 11c0 7.2-5.8 13-13 13 7.2 0 13 5.8 13 13 0-7.2 5.8-13 13-13-7.2 0-13-5.8-13-13Z" />
        </g>
        <circle cx="24" cy="24" r="4" fill={inverted ? "#ad461f" : "#ffb16b"} />
      </svg>
      <span className="sanket-logo__text">
        <span className="sanket-logo__name">Sanket</span>
        {tag && <span className="sanket-logo__tag">{tag}</span>}
        {showFullForm && <span className="sanket-logo__tag">संकेत · जनसुनवाई सहायता</span>}
      </span>
    </span>
  );
}
