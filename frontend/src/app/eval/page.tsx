"use client";
import { useLocale } from "@/lib/locale";


import { useCallback, useEffect, useState } from "react";
import {
  Button,
  CostMeterWidget,
  EmptyState,
  ErrorBanner,
  EvalTrustPanel,
  LoadingSkeleton,
} from "@/components";
import {
  ApiError,
  fetchCostMeter,
  fetchEvalScorecard,
  fetchSystemHealthMetrics,
  runEvalHarness,
  type CostMeterResponse,
  type EvalRunResponse,
  type EvalSliceMetrics,
  type SystemHealthMetricsResponse,
} from "@/lib/api";
import { fmtDateTimeIN } from "@/lib/india";

function pct(val: number): string {
  return `${(val * 100).toFixed(1)}%`;
}

function SliceTable({
  title,
  slices,
}: {
  title: string;
  slices: Record<string, EvalSliceMetrics>;
}) {
  const entries = Object.entries(slices);
  if (entries.length === 0) return null;

  return (
    <section
      style={{
        backgroundColor: "var(--bg-surface)",
        border: "1px solid var(--border-subtle)",
        borderRadius: "var(--radius-md)",
        padding: 18,
        display: "grid",
        gap: 12,
      }}
    >
      <h2 style={{ margin: 0, fontSize: "1rem" }}>{title}</h2>
      <div className="sanket-table-wrapper">
        <table className="sanket-table">
          <thead>
            <tr>
              <th>Slice</th>
              <th>Cases</th>
              <th>SANKET Top-1</th>
              <th>Baseline Top-1</th>
              <th>Top-3</th>
              <th>Coverage</th>
              <th>Precision@Routed</th>
              <th>Urgency MAE</th>
            </tr>
          </thead>
          <tbody>
            {entries.map(([key, row]) => (
              <tr key={key}>
                <td style={{ fontWeight: 600 }}>{key}</td>
                <td style={{ fontFamily: "var(--font-mono)" }}>{row.count}</td>
                <td
                  style={{
                    fontFamily: "var(--font-mono)",
                    color: "var(--status-auto-routed)",
                    fontWeight: 600,
                  }}
                >
                  {pct(row.top1_accuracy)}
                </td>
                <td style={{ fontFamily: "var(--font-mono)" }}>
                  {pct(row.baseline_top1)}
                </td>
                <td style={{ fontFamily: "var(--font-mono)" }}>
                  {pct(row.top3_accuracy)}
                </td>
                <td style={{ fontFamily: "var(--font-mono)" }}>
                  {pct(row.coverage)}
                </td>
                <td style={{ fontFamily: "var(--font-mono)" }}>
                  {pct(row.precision_on_routed)}
                </td>
                <td style={{ fontFamily: "var(--font-mono)" }}>
                  {row.urgency_mae.toFixed(2)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default function EvalPage() {
  const { t } = useLocale();
  const [scorecard, setScorecard] = useState<EvalRunResponse | null>(null);
  const [costMeter, setCostMeter] = useState<CostMeterResponse | null>(null);
  const [systemHealth, setSystemHealth] =
    useState<SystemHealthMetricsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadScorecard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [cm, sh] = await Promise.all([
        fetchCostMeter(24).catch(() => null),
        fetchSystemHealthMetrics(24).catch(() => null),
      ]);
      setCostMeter(cm);
      setSystemHealth(sh);

      try {
        const latest = await fetchEvalScorecard();
        setScorecard(latest);
      } catch (evalErr) {
        if (evalErr instanceof ApiError && evalErr.statusCode === 404) {
          setScorecard(null);
        } else {
          throw evalErr;
        }
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load evaluation scorecard."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadScorecard();
  }, [loadScorecard]);

  const handleRunEval = async () => {
    setRunning(true);
    setError(null);
    try {
      const fresh = await runEvalHarness();
      setScorecard(fresh);
      const [cm, sh] = await Promise.all([
        fetchCostMeter(24).catch(() => null),
        fetchSystemHealthMetrics(24).catch(() => null),
      ]);
      setCostMeter(cm);
      setSystemHealth(sh);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to run evaluation harness."
      );
    } finally {
      setRunning(false);
    }
  };

  return (
    <div style={{ display: "grid", gap: 20 }}>
      <header
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-end",
          flexWrap: "wrap",
          gap: 12,
        }}
      >
        <div>
          <h1 style={{ margin: 0, fontSize: "1.375rem" }}>{t("मॉडल मूल्यांकन और समूहवार परिणाम", "Live Evaluation Scorecard & Equity Breakdown")}</h1>
          <p
            style={{
              margin: "4px 0 0",
              fontSize: "0.875rem",
              color: "var(--text-muted)",
            }}
          >
            Benchmarks SANKET&apos;s live pipeline against a deterministic
            keyword-router baseline across the 150-case stratified gold set.
          </p>
        </div>
        <Button
          variant="primary"
          size="sm"
          loading={running}
          onClick={() => void handleRunEval()}
        >
          {running ? "Running Gold Set..." : "Re-run Evaluation (offline engine)"}
        </Button>
      </header>

      {error && (
        <ErrorBanner
          title={t("मूल्यांकन में समस्या", "Evaluation Error")}
          message={error}
          onRetry={() => void loadScorecard()}
        />
      )}

      <CostMeterWidget costMeter={costMeter} systemHealth={systemHealth} />

      {loading && <LoadingSkeleton variant="card" lines={6} />}

      {!loading && !scorecard && (
        <EmptyState
          title={t("अभी कोई मूल्यांकन दर्ज नहीं है", "No evaluation run recorded yet")}
          description="Click 'Re-run Evaluation' above to execute the pipeline across eval/gold_set.jsonl."
          actionLabel="Run Evaluation Now"
          onAction={() => void handleRunEval()}
        />
      )}

      {!loading && scorecard && (
        <>
          <div
            style={{
              padding: "12px 16px",
              borderRadius: "var(--radius-md)",
              backgroundColor: "var(--bg-elevated)",
              border: "1px solid var(--border-strong)",
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              flexWrap: "wrap",
              gap: 10,
              fontSize: "0.8125rem",
            }}
          >
            <span style={{ fontFamily: "var(--font-mono)" }}>
              Run #{scorecard.id} | Gold Size: {scorecard.gold_set_size} |
              Provenance: {scorecard.gold_set_provenance}
            </span>
            <span
              style={{
                fontFamily: "var(--font-mono)",
                color: "var(--text-muted)",
              }}
            >
              {fmtDateTimeIN(scorecard.run_at)}
            </span>
          </div>

          {scorecard.notes && (
            <div
              role="note"
              style={{
                border: "1px solid var(--border-strong)",
                borderLeft: "3px solid var(--accent-primary)",
                borderRadius: "var(--radius-sm)",
                backgroundColor: "var(--bg-surface)",
                padding: "10px 14px",
                fontSize: "0.875rem",
                color: "var(--text-secondary)",
              }}
            >
              <strong style={{ color: "var(--text-primary)" }}>About this run: </strong>
              {scorecard.notes}
            </div>
          )}

          {/* 7 Core Metrics Grid */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))",
              gap: 14,
            }}
          >
            {[
              {
                label: "Top-1 Accuracy",
                sanket: pct(scorecard.top1_accuracy),
                baseline: `Baseline: ${pct(scorecard.baseline_metrics.top1_accuracy)}`,
              },
              {
                label: "Top-3 Accuracy",
                sanket: pct(scorecard.top3_accuracy),
                baseline: `Baseline: ${pct(scorecard.baseline_metrics.top3_accuracy)}`,
              },
              {
                label: "Coverage @ >=95% Prec",
                sanket: pct(scorecard.coverage_at_precision),
                baseline: `Config tau: ${pct(scorecard.configured_threshold_coverage)} cov / ${pct(scorecard.configured_threshold_precision)} prec`,
              },
              {
                label: "Urgency MAE (1-5)",
                sanket: scorecard.urgency_mae.toFixed(2),
                baseline: "Target: < 0.60",
              },
              {
                label: "Cluster Purity",
                sanket: pct(scorecard.cluster_purity),
                baseline: "Target: > 90%",
              },
              {
                label: "p95 Latency",
                sanket: `${scorecard.p95_latency_ms.toFixed(1)} ms`,
                baseline: "NFR1 Target: < 2500 ms",
              },
              {
                label: "Cost / 1,000",
                sanket: `₹${scorecard.cost_per_1000.toFixed(2)}`,
                baseline: "Target: < ₹50",
              },
            ].map((card) => (
              <div
                key={card.label}
                style={{
                  backgroundColor: "var(--bg-surface)",
                  border: "1px solid var(--border-subtle)",
                  borderRadius: "var(--radius-md)",
                  padding: 16,
                  display: "grid",
                  gap: 4,
                }}
              >
                <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
                  {card.label}
                </span>
                <span
                  style={{
                    fontSize: "1.375rem",
                    fontWeight: 700,
                    fontFamily: "var(--font-mono)",
                    color: "var(--accent-primary)",
                  }}
                >
                  {card.sanket}
                </span>
                <span
                  style={{
                    fontSize: "0.75rem",
                    fontFamily: "var(--font-mono)",
                    color: "var(--text-secondary)",
                  }}
                >
                  {card.baseline}
                </span>
              </div>
            ))}
          </div>

          {scorecard.extra_metrics?.calibration && (
            <EvalTrustPanel metrics={scorecard.extra_metrics} />
          )}

          <SliceTable
            title={t("भाषावार परिणाम (हिन्दी, अवधी, भोजपुरी, अंग्रेज़ी)", "Language Equity Breakdown (Hindi / Awadhi / Bhojpuri / English)")}
            slices={scorecard.by_language}
          />
          <SliceTable
            title={t("ज़िलावार परिणाम", "District Equity Breakdown")}
            slices={scorecard.by_district}
          />
        </>
      )}
    </div>
  );
}
