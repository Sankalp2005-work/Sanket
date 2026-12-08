"use client";

import { useLocale } from "@/lib/locale";
import { useCallback, useEffect, useState } from "react";
import { Button, HindiBriefingPanel } from "@/components";
import { fetchHindiBriefing, type BriefingResponse } from "@/lib/api";

const WINDOW_OPTIONS = [3, 7, 14, 30] as const;

export default function BriefingPage() {
  const { t } = useLocale();
  const [days, setDays] = useState<number>(7);
  const [briefing, setBriefing] = useState<BriefingResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadBriefing = useCallback(async (windowDays: number) => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchHindiBriefing(windowDays);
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
    void loadBriefing(days);
  }, [days, loadBriefing]);

  return (
    <div style={{ display: "grid", gap: 18, maxWidth: 900 }}>
      <header
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
          flexWrap: "wrap",
          gap: 12,
        }}
      >
        <div>
          <h1 style={{ margin: 0, fontSize: "var(--fs-2xl)" }}>
            {t("दैनिक समीक्षा", "Hindi Daily Briefing (दैनिक समीक्षा)")}
          </h1>
          <p
            style={{
              margin: "4px 0 0",
              fontSize: "0.875rem",
              color: "var(--text-muted)",
            }}
          >
            {t("विभागों के लंबित मामलों, श्रेणी के रुझान, ज़िलों की गिनती और अचानक बढ़ी शिकायतों से अपने आप बना सारांश। हर संख्या स्रोत से जाँची जा सकती है।",
               "Auto-generated administrative summary strictly grounded in live department backlog, category trends, district counts, and active spikes.")}
          </p>
        </div>

        <div
          role="group"
          aria-label="Briefing Window"
          style={{ display: "inline-flex", gap: 6, flexWrap: "wrap" }}
        >
          {WINDOW_OPTIONS.map((opt) => (
            <Button
              key={opt}
              type="button"
              size="sm"
              variant={days === opt ? "primary" : "secondary"}
              onClick={() => setDays(opt)}
            >
              {opt}d
            </Button>
          ))}
        </div>
      </header>

      <HindiBriefingPanel
        briefing={briefing}
        loading={loading}
        error={error}
        onRefresh={() => void loadBriefing(days)}
      />
    </div>
  );
}
