"use client";

import type { ButtonHTMLAttributes, ReactNode } from "react";

export type ButtonVariant = "primary" | "secondary" | "destructive";
export type ButtonSize = "sm" | "md" | "lg";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  children: ReactNode;
}

const VARIANT_STYLES: Record<ButtonVariant, React.CSSProperties> = {
  primary: {
    backgroundColor: "var(--accent-primary)",
    color: "var(--accent-primary-contrast)",
    border: "1px solid var(--accent-primary)",
  },
  secondary: {
    backgroundColor: "var(--bg-surface)",
    color: "var(--text-primary)",
    border: "1px solid var(--border-strong)",
  },
  destructive: {
    backgroundColor: "var(--destructive-bg)",
    color: "var(--accent-primary-contrast)",
    border: "1px solid var(--error-border)",
  },
};

// Minimum heights keep every button an easy thumb target on a phone (WCAG 2.5.8 asks
// for 24 px; 36-48 px is what people with work-worn hands can actually hit).
const SIZE_STYLES: Record<ButtonSize, React.CSSProperties> = {
  sm: { padding: "6px 14px", fontSize: "0.8125rem", minHeight: 36 },
  md: { padding: "9px 18px", fontSize: "0.875rem", minHeight: 42 },
  lg: { padding: "12px 24px", fontSize: "0.9375rem", minHeight: 48 },
};

export function Button({
  variant = "primary",
  size = "md",
  loading = false,
  disabled = false,
  children,
  style,
  type = "button",
  ...rest
}: ButtonProps) {
  const isDisabled = disabled || loading;

  return (
    <button
      type={type}
      disabled={isDisabled}
      aria-busy={loading}
      style={{
        display: "inline-flex",
        alignItems: "center",
        justifyContent: "center",
        gap: 8,
        borderRadius: "var(--radius-pill)",
        fontWeight: 600,
        letterSpacing: "-0.01em",
        cursor: isDisabled ? "not-allowed" : "pointer",
        opacity: isDisabled ? 0.58 : 1,
        transition:
          "transform 0.18s ease, opacity 0.15s ease, background-color 0.18s ease, border-color 0.18s ease",
        ...VARIANT_STYLES[variant],
        ...SIZE_STYLES[size],
        ...style,
      }}
      {...rest}
    >
      {loading && (
        <span
          aria-hidden="true"
          style={{
            width: 14,
            height: 14,
            borderRadius: "var(--radius-pill)",
            border: "2px solid currentColor",
            borderTopColor: "transparent",
            display: "inline-block",
            animation: "sanket-spin 0.7s linear infinite",
          }}
        />
      )}
      {children}
    </button>
  );
}
