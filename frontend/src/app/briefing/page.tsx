"use client";

import { useCallback, useEffect, useState } from "react";
import { HindiBriefingPanel } from "@/components";
import { fetchHindiBriefing, type BriefingResponse } from "@/lib/api";

export default function BriefingPage() {
  const [briefing, setBriefing] = useState<BriefingResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadBriefing = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchHindiBriefing(7);
      setBriefing(res);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to generate Hindi daily briefing."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadBriefing();
  }, [loadBriefing]);

  return (
    <div style={{ display: "grid", gap: 18, maxWidth: 900 }}>
      <header>
        <h1 style={{ margin: 0, fontSize: "1.375rem" }}>
          Hindi Daily Briefing (दैनिक समीक्षा)
        </h1>
        <p
          style={{
            margin: "4px 0 0",
            fontSize: "0.875rem",
            color: "var(--text-muted)",
          }}
        >
          Auto-generated administrative summary strictly grounded in live
          department backlog, category trends, district counts, and active
          spikes.
        </p>
      </header>

      <HindiBriefingPanel
        briefing={briefing}
        loading={loading}
        error={error}
        onRefresh={() => void loadBriefing()}
      />
    </div>
  );
}
