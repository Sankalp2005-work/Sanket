"use client";

import { useState } from "react";
import type { BriefingResponse } from "@/lib/api";
import { Button } from "./Button";
import { ErrorBanner } from "./ErrorBanner";
import { LoadingSkeleton } from "./LoadingSkeleton";
import { fmtDateTimeIN } from "@/lib/india";

export interface HindiBriefingPanelProps {
  briefing: BriefingResponse | null;
  loading?: boolean;
  error?: string | null;
  onRefresh?: () => void;
}

export function HindiBriefingPanel({
  briefing,
  loading = false,
  error = null,
  onRefresh,
}: HindiBriefingPanelProps) {
  const [showFacts, setShowFacts] = useState(false);

  return (
    <section
      aria-label="Hindi Daily Briefing"
      style={{
        backgroundColor: "var(--bg-surface)",
        border: "1px solid var(--border-subtle)",
        borderRadius: "var(--radius-md)",
        padding: 20,
        display: "grid",
        gap: 14,
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 10,
        }}
      >
        <div>
          <h2 style={{ margin: 0, fontSize: "1.0625rem" }}>
            दैनिक समीक्षा — Hindi Daily Briefing
          </h2>
          {briefing && (
            <div
              style={{
                marginTop: 4,
                fontSize: "0.75rem",
                color: "var(--text-muted)",
                fontFamily: "var(--font-mono)",
              }}
            >
              Generated: {fmtDateTimeIN(briefing.generated_at)} |
              mode={briefing.generation_mode}
            </div>
          )}
        </div>

        <div style={{ display: "flex", gap: 8 }}>
          {briefing && (
            <Button
              size="sm"
              variant="secondary"
              onClick={() => setShowFacts((prev) => !prev)}
            >
              {showFacts ? "Hide Source Facts" : "Verify Source Facts"}
            </Button>
          )}
          {onRefresh && (
            <Button
              size="sm"
              variant="primary"
              loading={loading}
              onClick={onRefresh}
            >
              Refresh Briefing
            </Button>
          )}
        </div>
      </div>

      {error && (
        <ErrorBanner
          title="Briefing Load Error"
          message={error}
          onRetry={onRefresh}
        />
      )}

      {loading && <LoadingSkeleton variant="block" lines={4} />}

      {!loading && briefing && (
        <>
          <div
            lang="hi"
            style={{
              padding: 16,
              borderRadius: "var(--radius-sm)",
              backgroundColor: "var(--bg-canvas)",
              border: "1px solid var(--border-strong)",
              fontFamily: "var(--font-sans)",
              fontSize: "1rem",
              lineHeight: 1.7,
              whiteSpace: "pre-line",
              color: "var(--text-primary)",
            }}
          >
            {briefing.briefing_hi}
          </div>

          {showFacts && (
            <div
              style={{
                padding: 12,
                borderRadius: "var(--radius-sm)",
                backgroundColor: "var(--bg-elevated)",
                border: "1px solid var(--border-subtle)",
                fontSize: "0.8125rem",
                display: "grid",
                gap: 8,
              }}
            >
              <div style={{ fontWeight: 600, color: "var(--text-secondary)" }}>
                Verified Underlying Aggregated Facts
              </div>
              <div
                style={{
                  display: "flex",
                  gap: 16,
                  flexWrap: "wrap",
                  fontFamily: "var(--font-mono)",
                }}
              >
                <span>Total: {briefing.source_facts.total_complaints}</span>
                <span>
                  Auto-Routed: {briefing.source_facts.auto_routed_count}
                </span>
                <span>Abstained: {briefing.source_facts.abstained_count}</span>
                <span>
                  Open Backlog: {briefing.source_facts.total_open_backlog}
                </span>
              </div>
              <pre
                style={{
                  margin: 0,
                  overflowX: "auto",
                  fontFamily: "var(--font-mono)",
                  fontSize: "0.75rem",
                  color: "var(--text-muted)",
                }}
              >
                {JSON.stringify(briefing.source_facts, null, 2)}
              </pre>
            </div>
          )}
        </>
      )}
    </section>
  );
}
