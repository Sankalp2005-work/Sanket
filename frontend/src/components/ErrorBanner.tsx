"use client";

import { useState } from "react";
import { Button } from "./Button";

export interface ErrorBannerProps {
  title?: string;
  message: string;
  dismissible?: boolean;
  onDismiss?: () => void;
  onRetry?: () => void;
}

export function ErrorBanner({
  title = "Error",
  message,
  dismissible = false,
  onDismiss,
  onRetry,
}: ErrorBannerProps) {
  const [dismissed, setDismissed] = useState(false);

  if (dismissed) {
    return null;
  }

  const handleDismiss = () => {
    setDismissed(true);
    onDismiss?.();
  };

  return (
    <div
      role="alert"
      style={{
        display: "flex",
        alignItems: "flex-start",
        justifyContent: "space-between",
        gap: 12,
        padding: "12px 16px",
        borderRadius: "var(--radius-md)",
        backgroundColor: "var(--error-bg)",
        border: "1px solid var(--error-border)",
        color: "var(--error-text)",
      }}
    >
      <div style={{ minWidth: 0 }}>
        <div style={{ fontWeight: 700, fontSize: "0.875rem" }}>{title}</div>
        <div style={{ fontSize: "0.875rem", marginTop: 2 }}>{message}</div>
      </div>

      <div style={{ display: "flex", gap: 8, flexShrink: 0 }}>
        {onRetry && (
          <Button variant="secondary" size="sm" onClick={onRetry}>
            Retry
          </Button>
        )}
        {dismissible && (
          <Button
            variant="secondary"
            size="sm"
            aria-label="Dismiss error"
            onClick={handleDismiss}
          >
            Dismiss
          </Button>
        )}
      </div>
    </div>
  );
}
