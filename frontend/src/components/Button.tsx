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
    backgroundColor: "var(--accent-secondary-bg)",
    color: "var(--text-primary)",
    border: "1px solid var(--border-strong)",
  },
  destructive: {
    backgroundColor: "var(--destructive-bg)",
    color: "var(--text-primary)",
    border: "1px solid var(--error-border)",
  },
};

const SIZE_STYLES: Record<ButtonSize, React.CSSProperties> = {
  sm: { padding: "6px 12px", fontSize: "0.8125rem" },
  md: { padding: "8px 16px", fontSize: "0.875rem" },
  lg: { padding: "11px 20px", fontSize: "0.9375rem" },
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
        borderRadius: "var(--radius-sm)",
        fontWeight: 600,
        cursor: isDisabled ? "not-allowed" : "pointer",
        opacity: isDisabled ? 0.6 : 1,
        transition: "opacity 0.15s ease, background-color 0.15s ease",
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
          }}
        />
      )}
      {children}
    </button>
  );
}
