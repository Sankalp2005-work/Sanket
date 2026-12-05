"use client";

import { useEffect, useState } from "react";
import { fetchHealth, type HealthResponse } from "@/lib/api";

const STATUS_COLORS: Record<string, string> = {
  healthy: "#10b981",
  degraded: "#fbbf24",
  unhealthy: "#ef4444",
  not_configured: "#9ca3af",
};

export default function HomePage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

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
    <main
      style={{
        maxWidth: 760,
        margin: "48px auto",
        padding: "0 20px",
      }}
    >
      <header style={{ marginBottom: 28 }}>
        <h1 style={{ fontSize: 28, margin: 0, color: "#f59e0b" }}>SANKET</h1>
        <p style={{ margin: "6px 0 0", color: "#9ca3af" }}>
          Structured AI for Natural-language Knowledge Extraction &amp; Triage —
          Phase 1 Foundation Health Check
        </p>
      </header>

      <section
        style={{
          backgroundColor: "#111827",
          border: "1px solid #1f2937",
          borderRadius: 10,
          padding: 20,
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: 16,
          }}
        >
          <h2 style={{ fontSize: 18, margin: 0 }}>Backend Component Status</h2>
          <button
            type="button"
            onClick={() => void loadHealth()}
            style={{
              backgroundColor: "#1f2937",
              color: "#f9fafb",
              border: "1px solid #374151",
              borderRadius: 6,
              padding: "6px 12px",
              cursor: "pointer",
            }}
          >
            Refresh
          </button>
        </div>

        {loading && <p style={{ color: "#9ca3af" }}>Checking /health...</p>}

        {error && (
          <p style={{ color: "#ef4444" }}>
            Backend unreachable: {error}
          </p>
        )}

        {!loading && health && (
          <div style={{ display: "grid", gap: 12 }}>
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
                  backgroundColor: "#0b1120",
                  borderRadius: 8,
                  border: "1px solid #1f2937",
                }}
              >
                <div>
                  <div style={{ fontWeight: 600 }}>{label}</div>
                  <div style={{ fontSize: 13, color: "#9ca3af", marginTop: 2 }}>
                    {comp.detail}
                  </div>
                </div>
                <span
                  style={{
                    fontSize: 12,
                    fontWeight: 700,
                    textTransform: "uppercase",
                    padding: "4px 10px",
                    borderRadius: 999,
                    backgroundColor: "#1f2937",
                    color: STATUS_COLORS[comp.status] ?? "#f9fafb",
                  }}
                >
                  {comp.status}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}
