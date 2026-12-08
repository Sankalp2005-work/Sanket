import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Button, getGreyToCherryColor } from "@/components";
import {
  fetchBriefingAndEvalFallbackSafe,
  type MiniMapFeature,
} from "@/lib/landingHelpers";
import {
  fetchCostMeter,
  fetchDistrictHeatmap,
  fetchEvalScorecard,
  fetchGrievances,
  type CostMeterResponse,
  type DistrictHeatmapItem,
  type EvalRunResponse,
  type GrievanceListItem,
  type HeatmapResponse,
} from "@/lib/api";
import { displayDistrict } from "@/lib/districts";

type IntakeTab = "text" | "voice" | "photo";

const PIPELINE_PANELS = [
  {
    num: "01",
    title: "Pre-LLM PII Redaction",
    subtitle: "Zero personal identifiers leave the boundary",
    body: "Aadhaar numbers, Indian mobile digits, emails, and inline citizen names are deterministically scrubbed via regex before storage or external AI inference.",
    badge: "100% Redacted Pre-LLM",
  },
  {
    num: "02",
    title: "Dialect & Audio Normalisation",
    subtitle: "Awadhi, Bhojpuri, Hinglish & Hindi",
    body: "Regional civic idioms and voice notes pass through dialect normalisation and ASR confidence scoring before department classification.",
    badge: "Multi-Dialect ASR",
  },
  {
    num: "03",
    title: "Confidence-Gated Abstention",
    subtitle: "Abstain instead of silent misrouting",
    body: "Below-threshold fields automatically route to Human Review so low-confidence edge cases never get dumped into the wrong department.",
    badge: "Domain Threshold Active",
  },
  {
    num: "04",
    title: "pgvector Duplicate Clustering",
    subtitle: "Consolidate local surges automatically",
    body: "384-d embeddings in PostgreSQL + pgvector feed cosine HDBSCAN clustering, grouping surges like 47 Ward 12 reports into a single actionable cluster.",
    badge: "Cluster Purity Verified",
  },
  {
    num: "05",
    title: "Immutable Audit & Override",
    subtitle: "Officers hold final resolution authority",
    body: "Every classification, abstention, and manual override writes an append-only audit row protected by PostgreSQL triggers. AI never closes tickets.",
    badge: "Append-Only PG Trigger",
  },
];

const WAVE_BARS = [
  8, 12, 16, 11, 20, 34, 24, 14, 28, 42, 30, 18, 10, 16, 36, 54, 72, 92, 62,
  38, 18, 28, 52, 82, 96, 66, 40, 22, 16, 26, 42, 28, 16, 12, 10, 8,
];

function MiniMeter({
  label,
  pct,
}: {
  label: string;
  pct: number;
}) {
  const clamped = Math.max(8, Math.min(100, pct));
  return (
    <div style={{ display: "grid", gap: 4, minWidth: 68 }}>
      <span
        style={{
          fontSize: "0.6875rem",
          fontWeight: 600,
          color: "var(--text-secondary)",
          lineHeight: 1,
        }}
      >
        {label}
      </span>
      <div
        style={{
          height: 5,
          borderRadius: "var(--radius-pill)",
          backgroundColor: "var(--bg-hover)",
          overflow: "hidden",
        }}
      >
        <div
          style={{
            height: "100%",
            width: `${clamped}%`,
            borderRadius: "var(--radius-pill)",
            backgroundColor: "var(--accent-primary)",
          }}
        />
      </div>
    </div>
  );
}

function buildUpSvgPaths(heatmap: HeatmapResponse | null): MiniMapFeature[] {
  if (!heatmap?.geojson?.features?.length) return [];

  const features = heatmap.geojson.features;
  const countByName = new Map<string, DistrictHeatmapItem>(
    heatmap.districts.map((d) => [d.district_name.toLowerCase(), d])
  );
  const maxCount = Math.max(
    1,
    ...heatmap.districts.map((d) => d.total_count)
  );

  let minLon = Infinity;
  let maxLon = -Infinity;
  let minLat = Infinity;
  let maxLat = -Infinity;

  const visitCoords = (coords: unknown) => {
    if (!Array.isArray(coords) || coords.length === 0) return;
    if (typeof coords[0] === "number" && typeof coords[1] === "number") {
      const lon = coords[0];
      const lat = coords[1];
      if (lon < minLon) minLon = lon;
      if (lon > maxLon) maxLon = lon;
      if (lat < minLat) minLat = lat;
      if (lat > maxLat) maxLat = lat;
      return;
    }
    for (const child of coords) {
      visitCoords(child);
    }
  };

  for (const feat of features) {
    visitCoords(feat.geometry?.coordinates);
  }

  if (!Number.isFinite(minLon) || maxLon <= minLon || maxLat <= minLat) {
    return [];
  }

  const width = 260;
  const height = 210;
  const pad = 10;
  const spanLon = maxLon - minLon;
  const spanLat = maxLat - minLat;
  const scale = Math.min((width - pad * 2) / spanLon, (height - pad * 2) / spanLat);
  const offsetX = (width - spanLon * scale) / 2;
  const offsetY = (height - spanLat * scale) / 2;

  const projectPoint = (lon: number, lat: number): [number, number] => [
    Number((offsetX + (lon - minLon) * scale).toFixed(1)),
    Number((offsetY + (maxLat - lat) * scale).toFixed(1)),
  ];

  const ringToPath = (ring: number[][]): string => {
    if (ring.length === 0) return "";
    return (
      ring
        .map((pt, idx) => {
          const [x, y] = projectPoint(pt[0], pt[1]);
          return `${idx === 0 ? "M" : "L"}${x},${y}`;
        })
        .join("") + "Z"
    );
  };

  const results: MiniMapFeature[] = [];
  for (const feat of features) {
    const name = String(feat.properties?.name ?? "District");
    const geom = feat.geometry;
    if (!geom) continue;

    let d = "";
    if (geom.type === "Polygon") {
      const rings = geom.coordinates as number[][][];
      d = rings.map(ringToPath).join(" ");
    } else if (geom.type === "MultiPolygon") {
      const polys = geom.coordinates as number[][][][];
      d = polys.flatMap((poly) => poly.map(ringToPath)).join(" ");
    }
    if (!d) continue;

    const item = countByName.get(name.toLowerCase()) ?? null;
    const total = item?.total_count ?? 0;
    const fill = getGreyToCherryColor(total, maxCount);

    results.push({ name, d, fill, count: total });
  }
  return results;
}

export default function AboutPage() {
  const [queue, setQueue] = useState<GrievanceListItem[]>([]);
  const [heatmap, setHeatmap] = useState<HeatmapResponse | null>(null);
  const [costMeter, setCostMeter] = useState<CostMeterResponse | null>(null);
  const [evalRun, setEvalRun] = useState<EvalRunResponse | null>(null);
  const [loadingLive, setLoadingLive] = useState(true);
  const [apiOffline, setApiOffline] = useState(false);

  const [intakeTab, setIntakeTab] = useState<IntakeTab>("voice");
  const [hoveredDistrict, setHoveredDistrict] = useState<{
    name: string;
    count: number;
  } | null>(null);
  const [expandedPanel, setExpandedPanel] = useState<number>(0);

  useEffect(() => {
    let cancelled = false;
    void Promise.allSettled([
      fetchGrievances({ limit: 4 }),
      fetchDistrictHeatmap(),
      fetchCostMeter(24),
      fetchEvalScorecard(),
    ]).then(([qRes, hRes, cRes, eRes]) => {
      if (cancelled) return;
      if (qRes.status === "fulfilled") setQueue(qRes.value.items);
      if (hRes.status === "fulfilled") setHeatmap(hRes.value);
      if (cRes.status === "fulfilled") setCostMeter(cRes.value);
      if (eRes.status === "fulfilled") setEvalRun(eRes.value);

      const allFailed =
        qRes.status === "rejected" &&
        hRes.status === "rejected" &&
        cRes.status === "rejected" &&
        eRes.status === "rejected";
      setApiOffline(allFailed);
      setLoadingLive(false);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const upPaths = useMemo(() => buildUpSvgPaths(heatmap), [heatmap]);

  const heroTicket = useMemo(() => {
    if (queue.length > 0) return queue[0];
    return null;
  }, [queue]);

  const queueRows = useMemo(() => {
    return queue.slice(0, 3);
  }, [queue]);

  const kpiLine = useMemo(() => {
    if (apiOffline && !costMeter && !evalRun) {
      return "Live API offline • Preview mode";
    }
    const cost = costMeter ? `₹${costMeter.cost_per_1000_inr.toFixed(1)} / 1k` : "—";
    // Lead with the adversarial stress set: the keyword-rich gold set flatters every method.
    const stress = evalRun?.extra_metrics?.stress;
    const acc = stress?.top1_accuracy != null
      ? `${(stress.top1_accuracy * 100).toFixed(0)}% Top-1 on hard cases`
      : evalRun
        ? `${(evalRun.top1_accuracy * 100).toFixed(1)}% Top-1 (gold set)`
        : "—";
    return fetchBriefingAndEvalFallbackSafe(cost, acc);
  }, [costMeter, evalRun]);

  return (
    <div style={{ display: "grid", gap: 40 }}>
      {/* 1. Asymmetric Mockup Hero: Display Serif Left + Cherry Halo Waveform Card Right */}
      <section
        style={{
          paddingTop: 14,
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))",
          gap: 28,
          alignItems: "center",
        }}
      >
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
          style={{ display: "grid", gap: 14 }}
        >
          <h1
            className="sanket-display"
            style={{
              margin: 0,
              fontSize: "clamp(2.85rem, 5vw, 4.35rem)",
              lineHeight: 1.03,
              color: "var(--text-primary)",
            }}
          >
            Every Citizen Signal,
            <br />
            Routed with Certainty
          </h1>

          <p
            style={{
              margin: 0,
              fontSize: "1.1875rem",
              fontWeight: 500,
              color: "var(--text-primary)",
              letterSpacing: "-0.01em",
            }}
          >
            Multilingual AI Triage for UP 1076 / Jansunwai
          </p>

          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              gap: 10,
              marginTop: 6,
            }}
          >
            <Link to="/intake">
              <Button size="md">Launch Live Intake →</Button>
            </Link>
            <Link to="/heatmap">
              <Button variant="secondary" size="md">
                75-District Live UP Map
              </Button>
            </Link>
            <Link to="/sahayak">
              <Button variant="secondary" size="md">
                📞 Sahayak 24×7 Helpline
              </Button>
            </Link>
          </div>
        </motion.div>

        {/* Right Hero Waveform + Cherry Halo + Floating Ticket Pill Card */}
        <motion.div
          initial={{ opacity: 0, scale: 0.97 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
          style={{
            position: "relative",
            minHeight: 210,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          {/* Ambient Cherry Orb directly matching preview image */}
          <div
            aria-hidden="true"
            style={{
              position: "absolute",
              width: 280,
              height: 280,
              borderRadius: "var(--radius-pill)",
              background:
                "radial-gradient(circle, rgba(255, 177, 107, 0.55) 0%, rgba(173, 70, 31, 0.22) 46%, transparent 74%)",
              filter: "blur(26px)",
              pointerEvents: "none",
            }}
          />

          {/* Horizontal ECG / Signal Waveform behind Floating Ticket Card */}
          <svg
            aria-hidden="true"
            viewBox="0 0 560 90"
            style={{
              position: "absolute",
              insetInline: 0,
              width: "100%",
              height: 90,
              overflow: "visible",
              pointerEvents: "none",
            }}
          >
            <motion.path
              d="M 0 46 L 44 46 L 54 32 L 66 64 L 78 16 L 90 74 L 102 36 L 114 54 L 128 46 L 420 46 L 434 26 L 448 66 L 462 18 L 474 72 L 486 38 L 498 54 L 512 46 L 560 46"
              fill="none"
              stroke="var(--accent-primary)"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              initial={{ pathLength: 0, opacity: 0.4 }}
              animate={{ pathLength: 1, opacity: 0.9 }}
              transition={{ duration: 1.1, ease: "easeOut" }}
            />
          </svg>

          {/* Floating Live Ticket Card */}
          <Link
            to={heroTicket ? `/dashboard/${heroTicket.id}` : "/dashboard"}
            style={{
              position: "relative",
              zIndex: 2,
              backgroundColor: "var(--bg-surface)",
              border: "1px solid var(--border-subtle)",
              borderRadius: "16px",
              padding: "16px 20px",
              boxShadow: "var(--shadow-showcase)",
              display: "grid",
              gap: 10,
              minWidth: 270,
              maxWidth: 340,
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: 10,
              }}
            >
              <span
                style={{
                  fontFamily: "var(--font-mono)",
                  fontSize: "0.9375rem",
                  fontWeight: 600,
                  color: "var(--text-primary)",
                }}
              >
                {heroTicket?.ticket_id ?? "SANKET-2026-W12-001"}
              </span>
              <span
                style={{
                  padding: "3px 10px",
                  borderRadius: "var(--radius-pill)",
                  backgroundColor: "var(--bg-elevated)",
                  border: "1px solid var(--border-subtle)",
                  fontSize: "0.75rem",
                  fontWeight: 600,
                  color: "var(--text-secondary)",
                  whiteSpace: "nowrap",
                }}
              >
                {heroTicket?.overall_confidence != null
                  ? `${Math.round(heroTicket.overall_confidence * 100)}% Match`
                  : "Live Queue"}
              </span>
            </div>

            <div>
              <span
                style={{
                  display: "inline-block",
                  padding: "4px 12px",
                  borderRadius: "var(--radius-pill)",
                  backgroundColor: "var(--bg-elevated)",
                  border: "1px solid var(--border-subtle)",
                  fontSize: "0.8125rem",
                  color: "var(--text-secondary)",
                  fontWeight: 500,
                }}
              >
                {heroTicket
                  ? `${heroTicket.department_name ?? "Department"} • ${displayDistrict(heroTicket.district_name) ?? "Lucknow"}`
                  : "UP Jal Nigam • Lucknow"}
              </span>
            </div>
          </Link>
        </motion.div>
      </section>

      {/* 2. Signature 3-Card Bento Grid (1:1 Mockup Layout) */}
      <section
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(310px, 1fr))",
          gap: 20,
          alignItems: "stretch",
        }}
      >
        {/* CARD 1: Multimodal Intake */}
        <motion.div
          whileHover={{ y: -3 }}
          transition={{ duration: 0.2 }}
          className="sanket-card"
          style={{
            padding: 22,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            gap: 18,
          }}
        >
          <div style={{ display: "grid", gap: 16 }}>
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                gap: 8,
              }}
            >
              <h2 style={{ margin: 0, fontSize: "1.125rem", fontWeight: 600 }}>
                Multimodal Intake
              </h2>
              <Link
                to="/intake"
                style={{
                  fontSize: "0.75rem",
                  fontWeight: 600,
                  color: "var(--accent-primary)",
                }}
              >
                Open →
              </Link>
            </div>

            {/* 3-Tab Pill Switcher */}
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
                padding: 3,
                borderRadius: "var(--radius-pill)",
                border: "1px solid var(--border-subtle)",
                backgroundColor: "var(--bg-canvas)",
              }}
            >
              {(
                [
                  { key: "text", label: "Text" },
                  { key: "voice", label: "Voice • Awadhi" },
                  { key: "photo", label: "Photo" },
                ] as Array<{ key: IntakeTab; label: string }>
              ).map((tab) => {
                const isAct = intakeTab === tab.key;
                return (
                  <button
                    key={tab.key}
                    type="button"
                    onClick={() => setIntakeTab(tab.key)}
                    style={{
                      position: "relative",
                      padding: "7px 8px",
                      borderRadius: "var(--radius-pill)",
                      border: "none",
                      background: "transparent",
                      color: isAct
                        ? "var(--accent-primary-contrast)"
                        : "var(--text-primary)",
                      fontSize: "0.75rem",
                      fontWeight: 600,
                      cursor: "pointer",
                      whiteSpace: "nowrap",
                    }}
                  >
                    {isAct && (
                      <motion.span
                        layoutId="intake-mini-pill"
                        transition={{
                          type: "spring",
                          stiffness: 400,
                          damping: 32,
                        }}
                        style={{
                          position: "absolute",
                          inset: 0,
                          borderRadius: "var(--radius-pill)",
                          backgroundColor: "var(--accent-primary)",
                          zIndex: 0,
                        }}
                      />
                    )}
                    <span style={{ position: "relative", zIndex: 1 }}>
                      {tab.label}
                    </span>
                  </button>
                );
              })}
            </div>

            {/* Card Center Visual */}
            <AnimatePresence mode="wait">
              {intakeTab === "voice" && (
                <motion.div
                  key="voice-wave"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  style={{
                    height: 88,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    gap: 4,
                  }}
                >
                  {WAVE_BARS.map((h, i) => (
                    <span
                      key={i}
                      style={{
                        width: 3,
                        height: `${h}%`,
                        borderRadius: "var(--radius-pill)",
                        backgroundColor: "var(--accent-primary)",
                        transformOrigin: "center",
                        animation: `sanket-wave-bar 1.3s ease-in-out ${(i * 0.05).toFixed(2)}s infinite`,
                      }}
                    />
                  ))}
                </motion.div>
              )}

              {intakeTab === "text" && (
                <motion.div
                  key="text-view"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  style={{
                    minHeight: 88,
                    padding: 12,
                    borderRadius: "var(--radius-sm)",
                    backgroundColor: "var(--bg-canvas)",
                    border: "1px solid var(--border-subtle)",
                    fontSize: "0.8125rem",
                    color: "var(--text-secondary)",
                    display: "grid",
                    alignContent: "center",
                  }}
                >
                  &ldquo;Chinhat ward 12 ka handpump 3 mahine se kharab hai,
                  Lucknow.&rdquo; → Auto-routed to{" "}
                  <strong style={{ color: "var(--text-primary)" }}>
                    UP Jal Nigam
                  </strong>
                </motion.div>
              )}

              {intakeTab === "photo" && (
                <motion.div
                  key="photo-view"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  style={{
                    minHeight: 88,
                    padding: 12,
                    borderRadius: "var(--radius-sm)",
                    backgroundColor: "var(--bg-canvas)",
                    border: "1px solid var(--border-subtle)",
                    fontSize: "0.8125rem",
                    color: "var(--text-secondary)",
                    display: "grid",
                    alignContent: "center",
                    gap: 6,
                  }}
                >
                  <div>EXIF GPS &amp; Camera Serial Stripped pre-vision.</div>
                  <div
                    style={{
                      fontFamily: "var(--font-mono)",
                      color: "var(--accent-primary)",
                      fontWeight: 600,
                    }}
                  >
                    #handpump_failure #drinking_water #ward_12
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* Card 1 Footer: Lock Pill + Confidence Bar */}
          <div style={{ display: "grid", gap: 10 }}>
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                gap: 8,
                flexWrap: "wrap",
              }}
            >
              <span
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 6,
                  padding: "4px 10px",
                  borderRadius: "var(--radius-sm)",
                  backgroundColor: "var(--bg-canvas)",
                  border: "1px solid var(--border-subtle)",
                  fontFamily: "var(--font-mono)",
                  fontSize: "0.75rem",
                  color: "var(--text-primary)",
                }}
              >
                <span aria-hidden="true">🔒</span>
                [AADHAAR_REDACTED]
              </span>

              <span style={{ fontSize: "0.8125rem", fontWeight: 600 }}>
                94% Confidence
              </span>
            </div>

            <div
              style={{
                height: 6,
                borderRadius: "var(--radius-pill)",
                backgroundColor: "var(--bg-hover)",
                overflow: "hidden",
              }}
            >
              <div
                style={{
                  height: "100%",
                  width: "94%",
                  borderRadius: "var(--radius-pill)",
                  backgroundColor: "var(--accent-primary)",
                }}
              />
            </div>
          </div>
        </motion.div>

        {/* CARD 2: Live Officer Triage Queue */}
        <motion.div
          whileHover={{ y: -3 }}
          transition={{ duration: 0.2 }}
          className="sanket-card"
          style={{
            padding: 22,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            gap: 14,
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              gap: 8,
            }}
          >
            <h2 style={{ margin: 0, fontSize: "1.125rem", fontWeight: 600 }}>
              Live Officer Triage Queue
            </h2>
            <Link
              to="/dashboard"
              style={{
                fontSize: "0.75rem",
                fontWeight: 600,
                color: "var(--accent-primary)",
              }}
            >
              Full Queue →
            </Link>
          </div>

          <div style={{ display: "grid", gap: 10 }}>
            {queueRows.length === 0 ? (
              <div
                style={{
                  padding: 16,
                  fontSize: "0.875rem",
                  color: "var(--text-muted)",
                }}
              >
                {apiOffline
                  ? "Backend offline — start FastAPI on :8001 for live queue"
                  : loadingLive
                    ? "Connecting to live grievance queue..."
                    : "No grievances in queue yet"}
              </div>
            ) : (
              queueRows.map((row, idx) => {
                const confPct =
                  row.overall_confidence != null
                    ? Math.round(row.overall_confidence * 100)
                    : 88;
                const urgPct = Math.round(((row.urgency_score ?? 3) / 5) * 100);
                const isFirst = idx === 0;
                return (
                  <Link
                    key={row.id}
                    to={`/dashboard/${row.id}`}
                    style={{
                      padding: "12px 14px",
                      borderRadius: "var(--radius-sm)",
                      backgroundColor: isFirst
                        ? "var(--bg-elevated)"
                        : "transparent",
                      borderBottom: isFirst
                        ? "none"
                        : "1px solid var(--border-subtle)",
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      gap: 12,
                    }}
                  >
                    <div style={{ minWidth: 0, display: "grid", gap: 5 }}>
                      <div
                        style={{
                          fontFamily: "var(--font-mono)",
                          fontSize: "0.8125rem",
                          fontWeight: 600,
                          color: "var(--text-primary)",
                          whiteSpace: "nowrap",
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                        }}
                      >
                        {row.ticket_id} • {row.category ?? "General"}
                      </div>
                      {row.duplicate_count && row.duplicate_count > 1 ? (
                        <span
                          style={{
                            width: "fit-content",
                            padding: "2px 10px",
                            borderRadius: "var(--radius-pill)",
                            backgroundColor: "var(--accent-primary)",
                            color: "var(--accent-primary-contrast)",
                            fontSize: "0.6875rem",
                            fontWeight: 600,
                          }}
                        >
                          {row.duplicate_count} similar merged
                        </span>
                      ) : (
                        <span
                          style={{
                            fontSize: "0.75rem",
                            color: "var(--text-muted)",
                          }}
                        >
                          • {row.department_name ?? "Routed"}
                        </span>
                      )}
                    </div>

                    <div
                      style={{
                        display: "flex",
                        gap: 10,
                        flexShrink: 0,
                      }}
                    >
                      <MiniMeter label="Urgency" pct={urgPct} />
                      <MiniMeter label="Confidence" pct={confPct} />
                    </div>
                  </Link>
                );
              })
            )}
          </div>
        </motion.div>

        {/* CARD 3: District Heatmap & Hindi Daily Briefing (Real 75-District SVG!) */}
        <motion.div
          whileHover={{ y: -3 }}
          transition={{ duration: 0.2 }}
          className="sanket-card"
          style={{
            padding: 22,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            gap: 12,
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              gap: 8,
            }}
          >
            <h2 style={{ margin: 0, fontSize: "1.0625rem", fontWeight: 600 }}>
              District Heatmap &amp; Hindi Daily Briefing
            </h2>
            <Link
              to="/heatmap"
              style={{
                fontSize: "0.75rem",
                fontWeight: 600,
                color: "var(--accent-primary)",
                whiteSpace: "nowrap",
              }}
            >
              Interactive Map →
            </Link>
          </div>

          <Link
            to="/heatmap"
            aria-label="Open interactive 75-district Uttar Pradesh heatmap"
            style={{
              position: "relative",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              minHeight: 165,
            }}
          >
            {upPaths.length > 0 ? (
              <svg
                viewBox="0 0 260 210"
                style={{ width: "100%", maxHeight: 175 }}
              >
                {upPaths.map((feat) => (
                  <path
                    key={feat.name}
                    d={feat.d}
                    fill={feat.fill}
                    stroke="#6C6460"
                    strokeWidth="0.65"
                    onMouseEnter={() =>
                      setHoveredDistrict({
                        name: feat.name,
                        count: feat.count,
                      })
                    }
                    onMouseLeave={() => setHoveredDistrict(null)}
                  >
                    <title>
                      {feat.name}: {feat.count} live complaints
                    </title>
                  </path>
                ))}
              </svg>
            ) : (
              <div style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>
                {apiOffline
                  ? "Backend offline — start FastAPI on :8001 to load 75-district map"
                  : loadingLive
                    ? "Loading 75-district Uttar Pradesh map..."
                    : "No district data available yet"}
              </div>
            )}

            {hoveredDistrict && (
              <div
                style={{
                  position: "absolute",
                  top: 4,
                  right: 4,
                  padding: "3px 8px",
                  borderRadius: "var(--radius-pill)",
                  backgroundColor: "var(--surface-dark)",
                  color: "var(--surface-dark-ink)",
                  fontSize: "0.6875rem",
                  fontWeight: 600,
                  pointerEvents: "none",
                }}
              >
                {hoveredDistrict.name}: {hoveredDistrict.count}
              </div>
            )}
          </Link>

          <div style={{ display: "grid", gap: 10 }}>
            <div
              style={{
                padding: "6px 12px",
                borderRadius: "var(--radius-pill)",
                backgroundColor: "var(--bg-elevated)",
                border: "1px solid var(--border-subtle)",
                fontSize: "0.75rem",
                fontWeight: 600,
                color: "var(--text-primary)",
                textAlign: "center",
              }}
            >
              {kpiLine}
            </div>

            <Link
              to="/briefing"
              style={{
                borderTop: "1px solid var(--border-subtle)",
                paddingTop: 10,
                fontSize: "0.8125rem",
                color: "var(--text-secondary)",
                textAlign: "center",
              }}
            >
              दैनिक संक्षिप्त • लखनऊ एवं वाराणसी क्लस्टर →
            </Link>
          </div>
        </motion.div>
      </section>

      {/* 3. Below-the-Fold Compact Pipeline Guardrails Accordion */}
      <motion.section
        initial={{ opacity: 0, y: 18 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, amount: 0.15 }}
        transition={{ duration: 0.45 }}
        style={{ display: "grid", gap: 20, marginTop: 12 }}
      >
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "space-between",
            alignItems: "flex-end",
            gap: 12,
          }}
        >
          <div>
            <div className="sanket-eyebrow">Architecture &amp; Safeguards</div>
            <h2
              className="sanket-display"
              style={{ margin: "4px 0 0", fontSize: "clamp(1.75rem, 3vw, 2.4rem)" }}
            >
              How every complaint moves cleanly to resolution.
            </h2>
          </div>
          <Link to="/eval">
            <Button variant="secondary" size="sm">
              View Evaluation Scorecard →
            </Button>
          </Link>
        </div>

        <div className="sanket-accordion">
          {PIPELINE_PANELS.map((panel, idx) => {
            const isOpen = expandedPanel === idx;
            return (
              <motion.button
                key={panel.num}
                layout
                type="button"
                className="sanket-accordion-panel"
                data-active={isOpen}
                aria-expanded={isOpen}
                onClick={() => setExpandedPanel(idx)}
              >
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    width: "100%",
                  }}
                >
                  <span
                    style={{
                      fontFamily: "var(--font-mono)",
                      fontSize: "0.8125rem",
                      fontWeight: 700,
                      color: isOpen
                        ? "var(--accent-primary)"
                        : "var(--text-muted)",
                    }}
                  >
                    {panel.num}
                  </span>
                  {!isOpen && (
                    <span
                      aria-hidden="true"
                      style={{ fontSize: "1.125rem", color: "var(--text-muted)" }}
                    >
                      +
                    </span>
                  )}
                </div>

                {isOpen ? (
                  <motion.div
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    transition={{ duration: 0.2 }}
                    style={{ display: "grid", gap: 10, marginTop: 22 }}
                  >
                    <span
                      style={{
                        display: "inline-block",
                        width: "fit-content",
                        padding: "4px 12px",
                        borderRadius: "var(--radius-pill)",
                        backgroundColor: "var(--accent-primary-soft)",
                        border: "1px solid var(--accent-primary-border)",
                        color: "var(--accent-primary)",
                        fontSize: "0.75rem",
                        fontWeight: 600,
                      }}
                    >
                      {panel.badge}
                    </span>
                    <h3
                      className="sanket-display"
                      style={{ margin: 0, fontSize: "1.75rem" }}
                    >
                      {panel.title}
                    </h3>
                    <div style={{ fontSize: "0.9375rem", fontWeight: 600 }}>
                      {panel.subtitle}
                    </div>
                    <p
                      style={{
                        margin: 0,
                        fontSize: "0.875rem",
                        color: "var(--text-secondary)",
                        lineHeight: 1.6,
                        maxWidth: 500,
                      }}
                    >
                      {panel.body}
                    </p>
                  </motion.div>
                ) : (
                  <span className="sanket-accordion-collapsed-title">
                    {panel.title}
                  </span>
                )}
              </motion.button>
            );
          })}
        </div>
      </motion.section>
    </div>
  );
}
