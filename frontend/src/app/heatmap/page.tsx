import { motion } from "framer-motion";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  BacklogChart,
  Button,
  CostMeterWidget,
  DistrictMap,
  EmptyState,
  ErrorBanner,
  HindiBriefingPanel,
  LoadingSkeleton,
  SpikeAlert,
  StatusChip,
  UrgencyBadge,
  type DistrictFeatureSelection,
  type UrgencyLevel,
} from "@/components";
import {
  fetchAnalyticsSpikes,
  fetchAnalyticsTrends,
  fetchCostMeter,
  fetchDepartmentBacklog,
  fetchDistrictHeatmap,
  fetchGrievances,
  fetchHindiBriefing,
  fetchSystemHealthMetrics,
  type BriefingResponse,
  type CategoryTrendItem,
  type CostMeterResponse,
  type DepartmentBacklogItem,
  type DistrictHeatmapItem,
  type GrievanceListItem,
  type HeatmapResponse,
  type SpikeAlertItem,
  type SystemHealthMetricsResponse,
} from "@/lib/api";
import { displayDistrict } from "@/lib/districts";

export default function HeatmapPage() {
  const [heatmap, setHeatmap] = useState<HeatmapResponse | null>(null);
  const [showAllDistricts, setShowAllDistricts] = useState(false);
  const [trends, setTrends] = useState<CategoryTrendItem[]>([]);
  const [backlog, setBacklog] = useState<DepartmentBacklogItem[]>([]);
  const [spikes, setSpikes] = useState<SpikeAlertItem[]>([]);
  const [briefing, setBriefing] = useState<BriefingResponse | null>(null);
  const [costMeter, setCostMeter] = useState<CostMeterResponse | null>(null);
  const [systemHealth, setSystemHealth] =
    useState<SystemHealthMetricsResponse | null>(null);

  const [selectedFeature, setSelectedFeature] =
    useState<DistrictFeatureSelection | null>(null);
  const [districtIssues, setDistrictIssues] = useState<GrievanceListItem[]>([]);
  const [issuesLoading, setIssuesLoading] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshingBriefing, setRefreshingBriefing] = useState(false);
  const [briefingError, setBriefingError] = useState<string | null>(null);

  const loadDistrictIssues = useCallback(
    async (selection: DistrictFeatureSelection | null) => {
      if (!selection || !selection.item) {
        setDistrictIssues([]);
        return;
      }
      setIssuesLoading(true);
      try {
        const res = await fetchGrievances({
          district_id: selection.item.district_id,
          abstained_first: true,
          limit: 12,
        });
        setDistrictIssues(res.items);
      } catch {
        setDistrictIssues([]);
      } finally {
        setIssuesLoading(false);
      }
    },
    []
  );

  const handleSelectFeature = useCallback(
    (selection: DistrictFeatureSelection) => {
      setSelectedFeature(selection);
      void loadDistrictIssues(selection);
    },
    [loadDistrictIssues]
  );

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      // The Hindi briefing may call the LLM: load it on its own so the map never waits for it.
      setRefreshingBriefing(true);
      fetchHindiBriefing(7)
        .then(setBriefing)
        .catch(() => setBriefing(null))
        .finally(() => setRefreshingBriefing(false));
      const [hm, tr, bl, sp, cm, sh] = await Promise.all([
        fetchDistrictHeatmap(),
        fetchAnalyticsTrends(7, 5),
        fetchDepartmentBacklog(),
        fetchAnalyticsSpikes(),
        fetchCostMeter(24),
        fetchSystemHealthMetrics(24),
      ]);
      setHeatmap(hm);
      setTrends(tr);
      setBacklog(bl);
      setSpikes(sp);
      setCostMeter(cm);
      setSystemHealth(sh);

      // Auto-select top active district so present issues appear immediately beside the UP map
      if (hm.districts.length > 0) {
        const top = hm.districts[0];
        const initialSelection: DistrictFeatureSelection = {
          name: top.district_name,
          lgdCode: top.lgd_code,
          item: top,
        };
        setSelectedFeature(initialSelection);
        void loadDistrictIssues(initialSelection);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to load district analytics."
      );
    } finally {
      setLoading(false);
    }
  }, [loadDistrictIssues]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const handleRefreshBriefing = async () => {
    setRefreshingBriefing(true);
    setBriefingError(null);
    try {
      const fresh = await fetchHindiBriefing(7);
      setBriefing(fresh);
    } catch (err) {
      setBriefingError(
        err instanceof Error
          ? err.message
          : "Unable to refresh Hindi daily briefing."
      );
    } finally {
      setRefreshingBriefing(false);
    }
  };

  const allGeoDistrictNames = useMemo(() => {
    if (!heatmap?.geojson?.features) return [];
    return heatmap.geojson.features
      .map((f) => ({
        name: String(f.properties?.name ?? "").trim(),
        lgdCode: String(f.properties?.lgd_code ?? "").trim(),
      }))
      .filter((d) => d.name.length > 0)
      .sort((a, b) => a.name.localeCompare(b.name));
  }, [heatmap]);

  const byNameMap = useMemo(() => {
    const map = new Map<string, DistrictHeatmapItem>();
    heatmap?.districts.forEach((d) =>
      map.set(d.district_name.toLowerCase(), d)
    );
    return map;
  }, [heatmap]);

  return (
    <div style={{ display: "grid", gap: 22 }}>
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
          <div className="sanket-eyebrow" style={{ marginBottom: 4 }}>
            Spatial Intelligence • 75 UP Districts
          </div>
          <h1
            className="sanket-display"
            style={{ margin: 0, fontSize: "clamp(1.75rem, 3vw, 2.35rem)" }}
          >
            Uttar Pradesh Live District Heatmap &amp; Issue Inspector
          </h1>
          <p
            style={{
              margin: "4px 0 0",
              fontSize: "0.875rem",
              color: "var(--text-secondary)",
            }}
          >
            Click any of the 75 UP districts directly inside the map to view
            present issues, backlog density, and 48-hour spike alerts.
          </p>
        </div>

        <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
          {allGeoDistrictNames.length > 0 && (
            <select
              aria-label="Jump to any Uttar Pradesh district"
              value={selectedFeature?.name ?? ""}
              onChange={(e) => {
                const name = e.target.value;
                const foundGeo = allGeoDistrictNames.find(
                  (d) => d.name === name
                );
                if (!foundGeo) return;
                handleSelectFeature({
                  name: foundGeo.name,
                  lgdCode: foundGeo.lgdCode,
                  item: byNameMap.get(foundGeo.name.toLowerCase()) ?? null,
                });
              }}
              style={{
                padding: "8px 12px",
                borderRadius: "var(--radius-pill)",
                backgroundColor: "var(--bg-surface)",
                border: "1px solid var(--border-strong)",
                color: "var(--text-primary)",
                fontSize: "0.8125rem",
              }}
            >
              <option value="">Jump to District (All 75 UP)</option>
              {allGeoDistrictNames.map((d) => {
                const active = byNameMap.get(d.name.toLowerCase());
                return (
                  <option key={d.name} value={d.name}>
                    {displayDistrict(d.name)}
                    {active ? ` (${active.total_count} issues)` : ""}
                  </option>
                );
              })}
            </select>
          )}
          <Button
            variant="secondary"
            size="sm"
            onClick={() => void loadAnalytics()}
            disabled={loading}
          >
            Refresh Map
          </Button>
        </div>
      </header>

      {error && (
        <ErrorBanner
          title="Analytics Load Error"
          message={error}
          onRetry={() => void loadAnalytics()}
        />
      )}

      {loading && <LoadingSkeleton variant="card" lines={8} />}

      {!loading && heatmap && (
        <>
          <CostMeterWidget costMeter={costMeter} systemHealth={systemHealth} />
          <SpikeAlert spikes={spikes} />

          {/* Interactive 75-District UP Map + Live Clicked District Issues Panel */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(min(360px, 100%), 1fr))",
              gap: 20,
              alignItems: "stretch",
            }}
          >
            {/* Left: Full UP 75-District Choropleth */}
            <section
              className="sanket-card"
              style={{
                padding: 18,
                display: "grid",
                gap: 12,
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: 8,
                }}
              >
                <h2 style={{ margin: 0, fontSize: "1.0625rem" }}>
                  Uttar Pradesh District Map (Interactive)
                </h2>
                {selectedFeature && (
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => handleSelectFeature(selectedFeature)}
                  >
                    Selected: {selectedFeature.name}
                  </Button>
                )}
              </div>

              <DistrictMap
                data={heatmap}
                selectedDistrictName={selectedFeature?.name}
                onSelectFeature={handleSelectFeature}
              />

              {/* Active Hotspot Quick Pills */}
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(125px, 1fr))",
                  gap: 8,
                }}
              >
                {(showAllDistricts ? heatmap.districts : heatmap.districts.slice(0, 12)).map((d) => {
                  const isSel =
                    selectedFeature?.name.toLowerCase() ===
                    d.district_name.toLowerCase();
                  return (
                    <button
                      key={d.district_id}
                      type="button"
                      onClick={() =>
                        handleSelectFeature({
                          name: d.district_name,
                          lgdCode: d.lgd_code,
                          item: d,
                        })
                      }
                      style={{
                        textAlign: "left",
                        padding: "9px 11px",
                        borderRadius: "var(--radius-sm)",
                        backgroundColor: isSel
                          ? "var(--accent-primary-soft)"
                          : "var(--bg-canvas)",
                        border: isSel
                          ? "1px solid var(--accent-primary)"
                          : "1px solid var(--border-subtle)",
                        color: "var(--text-primary)",
                        cursor: "pointer",
                      }}
                    >
                      <div style={{ fontSize: "0.8125rem", fontWeight: 700 }}>
                        {displayDistrict(d.district_name)}
                      </div>
                      <div
                        style={{
                          fontSize: "0.75rem",
                          fontFamily: "var(--font-mono)",
                          color: "var(--accent-primary)",
                          fontWeight: 600,
                        }}
                      >
                        {d.total_count} live
                      </div>
                    </button>
                  );
                })}
              </div>
              {heatmap.districts.length > 12 && (
                <button
                  type="button"
                  className="ui-btn ui-btn--secondary ui-btn--sm"
                  style={{ justifySelf: "start" }}
                  aria-expanded={showAllDistricts}
                  onClick={() => setShowAllDistricts((open) => !open)}
                >
                  {showAllDistricts
                    ? "Show the 12 busiest districts"
                    : `Show all ${heatmap.districts.length} districts`}
                </button>
              )}
            </section>

            {/* Right: Instant Present Issues for Clicked District */}
            <motion.section
              key={selectedFeature?.name ?? "none"}
              initial={{ opacity: 0.7, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.22 }}
              className="sanket-card"
              style={{
                padding: 20,
                display: "grid",
                gap: 14,
                alignContent: "start",
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "flex-start",
                  gap: 10,
                  borderBottom: "1px solid var(--border-subtle)",
                  paddingBottom: 12,
                }}
              >
                <div>
                  <div className="sanket-eyebrow" style={{ marginBottom: 4 }}>
                    Present District Issues
                  </div>
                  <h2
                    className="sanket-display"
                    style={{ margin: 0, fontSize: "1.75rem" }}
                  >
                    {selectedFeature?.name ?? "Select a District"}
                  </h2>
                </div>
                {selectedFeature?.item && (
                  <Link to="/dashboard">
                    <Button size="sm" variant="secondary">
                      Full Queue →
                    </Button>
                  </Link>
                )}
              </div>

              {selectedFeature?.item ? (
                <>
                  <div
                    style={{
                      display: "grid",
                      gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
                      gap: 8,
                    }}
                  >
                    {[
                      {
                        label: "Total",
                        val: selectedFeature.item.total_count,
                        color: "var(--accent-primary)",
                      },
                      {
                        label: "Auto-Routed",
                        val: selectedFeature.item.auto_routed_count,
                        color: "var(--status-auto-routed)",
                      },
                      {
                        label: "Review",
                        val: selectedFeature.item.abstained_count,
                        color: "var(--status-abstained)",
                      },
                      {
                        label: "Urgency 4-5",
                        val: selectedFeature.item.high_urgency_count,
                        color: "var(--urgency-5)",
                      },
                    ].map((stat) => (
                      <div
                        key={stat.label}
                        style={{
                          padding: "10px 10px",
                          borderRadius: "var(--radius-sm)",
                          backgroundColor: "var(--bg-elevated)",
                          border: "1px solid var(--border-subtle)",
                        }}
                      >
                        <div
                          style={{
                            fontSize: "0.6875rem",
                            color: "var(--text-muted)",
                            textTransform: "uppercase",
                          }}
                        >
                          {stat.label}
                        </div>
                        <div
                          style={{
                            fontSize: "1.125rem",
                            fontWeight: 700,
                            fontFamily: "var(--font-mono)",
                            color: stat.color,
                          }}
                        >
                          {stat.val}
                        </div>
                      </div>
                    ))}
                  </div>

                  {issuesLoading ? (
                    <LoadingSkeleton variant="card" lines={5} />
                  ) : districtIssues.length === 0 ? (
                    <EmptyState
                      title="No open complaints found"
                      description="No unresolved tickets are active for this district."
                    />
                  ) : (
                    <div
                      style={{
                        display: "grid",
                        gap: 10,
                        maxHeight: 410,
                        overflowY: "auto",
                        paddingRight: 4,
                      }}
                    >
                      {districtIssues.map((issue) => (
                        <Link
                          key={issue.id}
                          to={`/dashboard/${issue.id}`}
                          style={{
                            padding: 12,
                            borderRadius: "var(--radius-sm)",
                            backgroundColor: "var(--bg-canvas)",
                            border: "1px solid var(--border-subtle)",
                            display: "grid",
                            gap: 6,
                            transition: "border-color 0.15s ease",
                          }}
                        >
                          <div
                            style={{
                              display: "flex",
                              justifyContent: "space-between",
                              alignItems: "center",
                              flexWrap: "wrap",
                              gap: 8,
                            }}
                          >
                            <span
                              style={{
                                fontFamily: "var(--font-mono)",
                                fontSize: "0.75rem",
                                fontWeight: 700,
                                color: "var(--accent-primary)",
                              }}
                            >
                              {issue.ticket_id}
                            </span>
                            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                              {issue.urgency_score && (
                                <UrgencyBadge
                                  level={
                                    Math.min(
                                      5,
                                      Math.max(1, issue.urgency_score)
                                    ) as UrgencyLevel
                                  }
                                />
                              )}
                              <StatusChip status={issue.status} />
                            </div>
                          </div>

                          <div
                            style={{
                              fontSize: "0.875rem",
                              color: "var(--text-primary)",
                              lineHeight: 1.45,
                            }}
                          >
                            {issue.snippet}
                          </div>

                          <div
                            style={{
                              display: "flex",
                              justifyContent: "space-between",
                              alignItems: "center",
                              fontSize: "0.75rem",
                              color: "var(--text-muted)",
                              flexWrap: "wrap",
                              gap: 8,
                            }}
                          >
                            <span>
                              {issue.department_name ?? "Unassigned"} •{" "}
                              {issue.category ?? "General"}
                            </span>
                            <span style={{ color: "var(--accent-primary)", fontWeight: 600 }}>
                              Inspect &amp; Override →
                            </span>
                          </div>
                        </Link>
                      ))}
                    </div>
                  )}
                </>
              ) : (
                <div
                  style={{
                    padding: 20,
                    borderRadius: "var(--radius-md)",
                    backgroundColor: "var(--bg-elevated)",
                    border: "1px solid var(--border-subtle)",
                    display: "grid",
                    gap: 10,
                  }}
                >
                  <div style={{ fontWeight: 700, fontSize: "0.9375rem" }}>
                    0 active complaints logged in{" "}
                    {selectedFeature?.name ?? "this district"}
                  </div>
                  <p
                    style={{
                      margin: 0,
                      fontSize: "0.875rem",
                      color: "var(--text-secondary)",
                    }}
                  >
                    This Uttar Pradesh district boundary is live on the state
                    map (Census/LGD Code:{" "}
                    <code>{selectedFeature?.lgdCode || "N/A"}</code>). Any
                    complaint submitted mentioning{" "}
                    <strong>{selectedFeature?.name}</strong> or mapped under this
                    district will populate here in real time.
                  </p>
                  <div>
                    <Link to="/intake">
                      <Button size="sm">Submit Issue for This District →</Button>
                    </Link>
                  </div>
                </div>
              )}
            </motion.section>
          </div>

          {/* Analytics Row: Top 5 Categories + Department Backlog */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))",
              gap: 20,
            }}
          >
            <section
              className="sanket-card"
              style={{
                padding: 18,
                display: "grid",
                gap: 12,
              }}
            >
              <h2 style={{ margin: 0, fontSize: "1rem" }}>
                Top 5 Categories (Last 7 Days)
              </h2>
              {trends.length === 0 ? (
                <EmptyState
                  title="No category trends"
                  description="Submit or seed grievances to view category volume."
                />
              ) : (
                <div style={{ display: "grid", gap: 10 }}>
                  {trends.map((t) => (
                    <div key={t.category} style={{ display: "grid", gap: 4 }}>
                      <div
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          fontSize: "0.875rem",
                        }}
                      >
                        <span>{t.category}</span>
                        <span
                          style={{
                            fontFamily: "var(--font-mono)",
                            color: "var(--accent-primary)",
                            fontWeight: 600,
                          }}
                        >
                          {t.count} ({t.share_pct}%)
                        </span>
                      </div>
                      <div
                        style={{
                          height: 6,
                          borderRadius: "var(--radius-pill)",
                          backgroundColor: "var(--bg-elevated)",
                          overflow: "hidden",
                        }}
                      >
                        <div
                          style={{
                            height: "100%",
                            width: `${Math.min(100, t.share_pct)}%`,
                            backgroundColor: "var(--accent-primary)",
                          }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section
              className="sanket-card"
              style={{
                padding: 18,
                display: "grid",
                gap: 12,
              }}
            >
              <h2 style={{ margin: 0, fontSize: "1rem" }}>
                Open Department Backlog (Non-Closed)
              </h2>
              <BacklogChart items={backlog} />
            </section>
          </div>

          <HindiBriefingPanel
            briefing={briefing}
            loading={refreshingBriefing}
            error={briefingError}
            onRefresh={() => void handleRefreshBriefing()}
          />
        </>
      )}
    </div>
  );
}
