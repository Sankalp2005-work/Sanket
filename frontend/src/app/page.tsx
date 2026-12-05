"use client";

import { useEffect, useState } from "react";
import {
  Button,
  ConfidenceBar,
  DataTable,
  EmptyState,
  ErrorBanner,
  LoadingSkeleton,
  StatusChip,
  UrgencyBadge,
  type DataTableColumn,
} from "@/components";
import { fetchHealth, type HealthResponse } from "@/lib/api";

interface SampleComponentRow {
  id: string;
  componentName: string;
  confidence: number;
  urgency: 1 | 2 | 3 | 4 | 5;
  status: "auto_routed" | "abstained" | "overridden" | "closed";
}

const PREVIEW_ROWS: SampleComponentRow[] = [
  {
    id: "PREVIEW-1",
    componentName: "High-confidence state",
    confidence: 94,
    urgency: 4,
    status: "auto_routed",
  },
  {
    id: "PREVIEW-2",
    componentName: "Below-threshold abstention",
    confidence: 58,
    urgency: 5,
    status: "abstained",
  },
  {
    id: "PREVIEW-3",
    componentName: "Operator override state",
    confidence: 72,
    urgency: 2,
    status: "overridden",
  },
];

const PREVIEW_COLUMNS: DataTableColumn<SampleComponentRow>[] = [
  {
    key: "name",
    header: "UI State",
    render: (row) => row.componentName,
  },
  {
    key: "confidence",
    header: "ConfidenceBar",
    render: (row) => <ConfidenceBar value={row.confidence} />,
  },
  {
    key: "urgency",
    header: "UrgencyBadge",
    render: (row) => <UrgencyBadge level={row.urgency} />,
  },
  {
    key: "status",
    header: "StatusChip",
    render: (row) => <StatusChip status={row.status} />,
  },
];

export default function SystemStatusPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [previewMode, setPreviewMode] = useState<
    "populated" | "loading" | "error" | "empty"
  >("populated");

  const loadHealth = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchHealth();
      setHealth(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reach backend");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadHealth();
  }, []);

  return (
    <div style={{ display: "grid", gap: 28 }}>
      <section
        style={{
          backgroundColor: "var(--bg-surface)",
          border: "1px solid var(--border-subtle)",
          borderRadius: "var(--radius-md)",
          padding: 20,
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: 16,
            gap: 12,
          }}
        >
          <div>
            <h1 style={{ fontSize: "1.25rem", margin: 0 }}>
              System Health Status
            </h1>
            <p
              style={{
                margin: "4px 0 0",
                fontSize: "0.875rem",
                color: "var(--text-muted)",
              }}
            >
              Live FastAPI, PostgreSQL + pgvector, and Redis connectivity
            </p>
          </div>
          <Button
            variant="secondary"
            size="sm"
            loading={loading}
            onClick={() => void loadHealth()}
          >
            Refresh
          </Button>
        </div>

        {loading && <LoadingSkeleton variant="card" />}

        {!loading && error && (
          <ErrorBanner
            title="Backend unreachable"
            message={error}
            onRetry={() => void loadHealth()}
          />
        )}

        {!loading && !error && health && (
          <div style={{ display: "grid", gap: 10 }}>
            {(
              [
                ["FastAPI Process", health.components.api],
                ["PostgreSQL + pgvector", health.components.database],
                ["Redis Queue", health.components.redis],
              ] as const
            ).map(([label, comp]) => (
              <div
                key={label}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  padding: "12px 14px",
                  backgroundColor: "var(--bg-canvas)",
                  borderRadius: "var(--radius-sm)",
                  border: "1px solid var(--border-subtle)",
                }}
              >
                <div>
                  <div style={{ fontWeight: 600 }}>{label}</div>
                  <div
                    style={{
                      fontSize: "0.8125rem",
                      color: "var(--text-muted)",
                      marginTop: 2,
                    }}
                  >
                    {comp.detail}
                  </div>
                </div>
                <StatusChip
                  status={
                    comp.status === "healthy" ? "auto_routed" : "abstained"
                  }
                />
              </div>
            ))}
          </div>
        )}
      </section>

      <section style={{ display: "grid", gap: 14 }}>
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "space-between",
            alignItems: "center",
            gap: 12,
          }}
        >
          <div>
            <h2 style={{ fontSize: "1.125rem", margin: 0 }}>
              Phase 2 Design System Showcase
            </h2>
            <p
              style={{
                margin: "4px 0 0",
                fontSize: "0.8125rem",
                color: "var(--text-muted)",
              }}
            >
              Reusable primitives verified across populated, loading, error, and
              empty states (no real grievance data wired).
            </p>
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <Button
              variant={previewMode === "populated" ? "primary" : "secondary"}
              size="sm"
              onClick={() => setPreviewMode("populated")}
            >
              Populated
            </Button>
            <Button
              variant={previewMode === "loading" ? "primary" : "secondary"}
              size="sm"
              onClick={() => setPreviewMode("loading")}
            >
              Loading
            </Button>
            <Button
              variant={previewMode === "error" ? "destructive" : "secondary"}
              size="sm"
              onClick={() => setPreviewMode("error")}
            >
              Error
            </Button>
            <Button
              variant={previewMode === "empty" ? "primary" : "secondary"}
              size="sm"
              onClick={() => setPreviewMode("empty")}
            >
              Empty
            </Button>
          </div>
        </div>

        <DataTable
          caption="Shared Component States (Design System Preview)"
          columns={PREVIEW_COLUMNS}
          rows={previewMode === "empty" ? [] : PREVIEW_ROWS}
          rowKey={(row) => row.id}
          loading={previewMode === "loading"}
          error={
            previewMode === "error"
              ? "Simulated component error state for verification."
              : null
          }
          onRetry={() => setPreviewMode("populated")}
          emptyTitle="No preview items"
          emptyDescription="EmptyState renders cleanly when a queue or table has zero rows."
          page={1}
          pageSize={10}
          totalItems={previewMode === "empty" ? 0 : PREVIEW_ROWS.length}
          onPageChange={() => {}}
        />

        {previewMode === "populated" && (
          <EmptyState
            icon="◫"
            title="Standalone EmptyState & Dismissible Banner Ready"
            description="All 8 reusable components are centralized in /frontend/src/components and styled via tokens.css."
          />
        )}
      </section>
    </div>
  );
}
