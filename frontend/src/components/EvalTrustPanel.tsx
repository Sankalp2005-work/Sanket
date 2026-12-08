import type { CSSProperties, ReactNode } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import type { EvalExtraMetrics } from "@/lib/api";

export interface EvalTrustPanelProps {
  metrics: EvalExtraMetrics;
}

const ENGINE_LABEL: Record<string, string> = {
  llm_dual_key: "LLM + dual-key",
  llm: "LLM only",
  sentinel_fallback: "Offline Sentinel",
  abstained: "Abstained (no answer)",
};

const card: CSSProperties = {
  backgroundColor: "var(--bg-surface)",
  border: "1px solid var(--border-subtle)",
  borderRadius: "var(--radius-md)",
  padding: 16,
  display: "grid",
  gap: 10,
  alignContent: "start",
  minWidth: 0,
};

const tooltipStyle: CSSProperties = {
  backgroundColor: "var(--bg-surface)",
  border: "1px solid var(--border-strong)",
  borderRadius: "var(--radius-sm)",
  color: "var(--text-primary)",
  fontSize: "0.8125rem",
};

const axisTick = { fill: "var(--text-muted)", fontSize: 11 };

function pct(v: number | null | undefined): string {
  return v === null || v === undefined ? "—" : `${(v * 100).toFixed(1)}%`;
}

function asPercent(value: unknown): string {
  return typeof value === "number" ? `${Math.round(value * 100)}%` : String(value);
}

/**
 * The trust layer of the scorecard: is the confidence honest (calibration), what does
 * each threshold buy (risk-coverage), and what do the offline Sentinel and the dual-key
 * check contribute.
 */
export function EvalTrustPanel({ metrics }: EvalTrustPanelProps) {
  const sentinel = metrics.sentinel;
  const modelCard = sentinel.model_card;
  const dualKey = metrics.dual_key;
  const engines = Object.entries(metrics.engine_mix).sort((a, b) => b[1] - a[1]);
  const totalCases = engines.reduce((sum, [, n]) => sum + n, 0);

  const reliability = metrics.calibration.bins.map((b) => ({
    confidence: b.avg_confidence,
    accuracy: b.accuracy,
    count: b.count,
  }));

  return (
    <section style={{ display: "grid", gap: 14 }}>
      <header style={{ display: "grid", gap: 4 }}>
        <span
          style={{
            fontSize: "0.6875rem",
            fontWeight: 700,
            letterSpacing: "0.08em",
            textTransform: "uppercase",
            color: "var(--accent-primary)",
          }}
        >
          Trust layer
        </span>
        <h2 style={{ margin: 0, fontSize: "1.125rem" }}>
          Calibration, dual-key verification and offline resilience
        </h2>
        <p style={{ margin: 0, fontSize: "0.875rem", color: "var(--text-secondary)", maxWidth: 820 }}>
          Abstention is only safe if confidence is honest. These panels measure it: a well-calibrated
          system that says 0.9 is right about 90% of the time, and the threshold then trades
          coverage for precision predictably.
        </p>
      </header>

      {/* Engine mix */}
      <div style={{ ...card, gap: 8 }}>
        <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
          Which engine decided each of the {totalCases} gold cases
        </span>
        <div
          style={{
            display: "flex",
            height: 10,
            borderRadius: "var(--radius-pill)",
            overflow: "hidden",
            backgroundColor: "var(--bg-elevated)",
          }}
        >
          {engines.map(([engine, n], i) => (
            <div
              key={engine}
              title={`${ENGINE_LABEL[engine] ?? engine}: ${n}`}
              style={{
                width: `${(n / Math.max(1, totalCases)) * 100}%`,
                backgroundColor:
                  engine === "abstained"
                    ? "var(--status-abstained)"
                    : i === 0
                      ? "var(--accent-primary)"
                      : "var(--accent-primary-bright)",
                opacity: engine === "abstained" ? 0.5 : 1,
              }}
            />
          ))}
        </div>
        <div style={{ display: "flex", gap: 16, flexWrap: "wrap", fontSize: "0.8125rem" }}>
          {engines.map(([engine, n]) => (
            <span key={engine} style={{ color: "var(--text-secondary)" }}>
              <strong style={{ color: "var(--text-primary)" }}>{ENGINE_LABEL[engine] ?? engine}</strong>{" "}
              <span style={{ fontFamily: "var(--font-mono)" }}>{n}</span>
            </span>
          ))}
        </div>
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))",
          gap: 14,
        }}
      >
        {/* Reliability diagram */}
        <div style={card}>
          <CardTitle
            title="Reliability diagram"
            value={metrics.calibration.ece === null ? "—" : metrics.calibration.ece.toFixed(3)}
            valueLabel="ECE (lower is better)"
          />
          <div style={{ width: "100%", height: 240 }}>
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart margin={{ top: 8, right: 12, left: -12, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
                <XAxis
                  type="number"
                  dataKey="confidence"
                  name="Stated confidence"
                  domain={[0, 1]}
                  tickFormatter={asPercent}
                  tick={axisTick}
                />
                <YAxis
                  type="number"
                  dataKey="accuracy"
                  name="Observed accuracy"
                  domain={[0, 1]}
                  tickFormatter={asPercent}
                  tick={axisTick}
                />
                <ZAxis type="number" dataKey="count" range={[40, 360]} name="Cases" />
                <ReferenceLine
                  segment={[
                    { x: 0, y: 0 },
                    { x: 1, y: 1 },
                  ]}
                  stroke="var(--border-strong)"
                  strokeDasharray="4 4"
                />
                <Tooltip
                  contentStyle={tooltipStyle}
                  formatter={(value, name) => (name === "Cases" ? String(value) : asPercent(value))}
                />
                <Scatter data={reliability} fill="var(--accent-primary)" />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
          <Caption>
            Each dot is a confidence bin (size = number of cases). Dots on the dashed diagonal mean
            the stated confidence matches real accuracy.
          </Caption>
        </div>

        {/* Risk-coverage */}
        <div style={card}>
          <CardTitle
            title="Coverage vs precision by threshold"
            value={metrics.threshold.toFixed(2)}
            valueLabel="configured threshold"
          />
          <div style={{ width: "100%", height: 240 }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={metrics.risk_coverage} margin={{ top: 8, right: 12, left: -12, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
                <XAxis type="number" dataKey="tau" domain={[0, 1]} tick={axisTick} />
                <YAxis domain={[0, 1]} tickFormatter={asPercent} tick={axisTick} />
                <Tooltip
                  contentStyle={tooltipStyle}
                  formatter={(value) => asPercent(value)}
                  labelFormatter={(label) => `Threshold ${label}`}
                />
                <Legend wrapperStyle={{ fontSize: "0.75rem" }} />
                <ReferenceLine x={metrics.threshold} stroke="var(--text-primary)" strokeDasharray="4 4" />
                <Line
                  type="monotone"
                  dataKey="precision"
                  name="Precision of auto-routed"
                  stroke="var(--status-auto-routed)"
                  strokeWidth={2}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="coverage"
                  name="Coverage (auto-routed share)"
                  stroke="var(--accent-primary)"
                  strokeWidth={2}
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <Caption>
            Raising the threshold routes fewer complaints automatically but makes those routes more
            reliable. The dashed line is the threshold in the active domain adapter.
          </Caption>
        </div>
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))",
          gap: 14,
        }}
      >
        {/* Sentinel */}
        <div style={card}>
          <CardTitle title="Offline Sentinel (no LLM, ₹0, works without network)" />
          <StatGrid
            stats={[
              ["Top-1", pct(sentinel.top1_accuracy)],
              ["Top-3", pct(sentinel.top3_accuracy)],
              ["Coverage @ ≥95% prec.", pct(sentinel.coverage_at_95_precision)],
              [
                "ECE",
                sentinel.calibration.ece === null ? "—" : sentinel.calibration.ece.toFixed(3),
              ],
              ["District (gazetteer)", pct(metrics.gazetteer_district_accuracy)],
              ["Routed at threshold", `${pct(sentinel.coverage)} @ ${pct(sentinel.precision_on_routed)}`],
            ]}
          />
          {modelCard && (
            <Caption>
              {modelCard.train_examples} YAML examples · {modelCard.labels} labels · temperature{" "}
              {modelCard.temperature.toFixed(2)} · cross-validated accuracy{" "}
              {pct(modelCard.cv_department_accuracy)} · trained in {modelCard.train_ms.toFixed(0)} ms.
              Training examples are written separately from the gold set and checked for word
              overlap (highest: 0.30).
            </Caption>
          )}
        </div>

        {/* Dual-key */}
        <div style={card}>
          <CardTitle title="Dual-key verification (LLM × Sentinel)" />
          {dualKey ? (
            <>
              <StatGrid
                stats={[
                  ["Agreement", pct(dualKey.agreement_rate)],
                  ["Vetoes", String(dualKey.vetoes)],
                  ["LLM right when keys agree", pct(dualKey.llm_accuracy_when_agree)],
                  ["LLM right when vetoed", pct(dualKey.llm_accuracy_when_vetoed)],
                ]}
              />
              <Caption>
                A veto caps the department confidence, sending the case to a human. The lower
                "LLM right when vetoed" is, the more misroutes the second key prevented.
              </Caption>
            </>
          ) : (
            <Caption>
              This run had no LLM answers (offline evaluation), so there is nothing to verify.
              Configure the LLM key on the server and re-run the evaluation to measure agreement
              and vetoes.
            </Caption>
          )}
        </div>

        {/* Adversarial stress set */}
        {metrics.stress && (
          <div style={card}>
            <CardTitle title="Adversarial stress set (the hard test)" />
            <StatGrid
              stats={[
                ["Top-1 on hard paraphrases", pct(metrics.stress.top1_accuracy)],
                ["Top-3", pct(metrics.stress.top3_accuracy)],
                ...(metrics.stress.baseline_top1_accuracy != null
                  ? ([
                      [
                        "Keyword baseline, same cases",
                        `${pct(metrics.stress.baseline_top1_accuracy)} top-1 · routes every case`,
                      ],
                    ] as [string, string][])
                  : []),
                [
                  "Auto-routed at threshold",
                  `${pct(metrics.stress.gate_coverage)} @ ${pct(metrics.stress.gate_precision)} precision`,
                ],
                ["Out-of-scope held for a human", pct(metrics.stress.out_of_scope_held_for_review)],
                ["Injection attempts caught", pct(metrics.stress.injection_caught)],
                ...(metrics.stress.safety_cases
                  ? ([
                      ["Emergency signals detected", pct(metrics.stress.safety_alerted ?? null)],
                      ["Emergency cases held for review", pct(metrics.stress.safety_held_for_review ?? null)],
                      ["Emergency cases tested", String(metrics.stress.safety_cases)],
                    ] satisfies [string, string][])
                  : []),
                ["Cases", String(metrics.stress.cases)],
              ]}
            />
            <Caption>
              The gold set above is built from templates and saturates. These {metrics.stress.cases}{" "}
              cases avoid template keywords and add misleading cues, typos, requests outside the
              taxonomy, prompt-injection attempts, and emergency scenarios. Offline routing and
              deterministic guards are evaluated here.
              {!!metrics.stress.safety_misses?.length &&
                ` Emergency alerts missed: ${metrics.stress.safety_misses.join(", ")}.`}
              {metrics.stress.misses.length > 0
                ? ` Misses: ${metrics.stress.misses
                    .map((m) => `${m.case_id} (${m.kind}) → ${m.predicted ?? "none"}`)
                    .join(", ")}.`
                : ""}
            </Caption>
          </div>
        )}
      </div>
    </section>
  );
}

function CardTitle({ title, value, valueLabel }: { title: string; value?: string; valueLabel?: string }) {
  return (
    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: 12 }}>
      <h3 style={{ margin: 0, fontSize: "0.9375rem" }}>{title}</h3>
      {value !== undefined && (
        <span style={{ display: "grid", justifyItems: "end" }}>
          <span
            style={{
              fontFamily: "var(--font-mono)",
              fontWeight: 700,
              fontSize: "1.125rem",
              color: "var(--accent-primary)",
            }}
          >
            {value}
          </span>
          {valueLabel && (
            <span style={{ fontSize: "0.6875rem", color: "var(--text-muted)" }}>{valueLabel}</span>
          )}
        </span>
      )}
    </div>
  );
}

function StatGrid({ stats }: { stats: Array<[string, string]> }) {
  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(130px, 1fr))",
        gap: 10,
      }}
    >
      {stats.map(([label, value]) => (
        <div key={label} style={{ display: "grid", gap: 2 }}>
          <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>{label}</span>
          <span
            style={{
              fontFamily: "var(--font-mono)",
              fontWeight: 700,
              fontSize: "1.125rem",
              color: "var(--text-primary)",
            }}
          >
            {value}
          </span>
        </div>
      ))}
    </div>
  );
}

function Caption({ children }: { children: ReactNode }) {
  return <p style={{ margin: 0, fontSize: "0.8125rem", color: "var(--text-muted)" }}>{children}</p>;
}
