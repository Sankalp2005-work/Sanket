"use client";

import { useLocale } from "@/lib/locale";
import { Link, useParams } from "react-router-dom";
import { useCallback, useEffect, useState } from "react";
import {
  AuditTimeline,
  Button,
  ClusterDetailModal,
  ComplaintJourneyTracker,
  ConfidenceBar,
  EmptyState,
  ErrorBanner,
  LiveTriagePreview,
  LoadingSkeleton,
  OverrideModal,
  ResolutionPanel,
  StatusChip,
  UrgencyBadge,
  type UrgencyLevel,
} from "@/components";
import {
  fetchFilterMeta,
  fetchGrievanceAudit,
  fetchGrievanceById,
  fetchWhoAmI,
  overrideGrievance,
  type AuditLogEntry,
  type FilterMetaResponse,
  type GrievanceDetail,
} from "@/lib/api";
import { displayDistrict } from "@/lib/districts";
import TranslateComplaint from "@/components/TranslateComplaint";

export default function GrievanceDetailPage() {
  const { t } = useLocale();
  const params = useParams<{ id: string }>();
  const grievanceId = Number(params.id);

  const [detail, setDetail] = useState<GrievanceDetail | null>(null);
  const [activeClusterId, setActiveClusterId] = useState<number | null>(null);
  const [showTracker, setShowTracker] = useState(false);
  const [auditEntries, setAuditEntries] = useState<AuditLogEntry[]>([]);
  const [meta, setMeta] = useState<FilterMetaResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [overriding, setOverriding] = useState(false);
  const [verifiedOfficer, setVerifiedOfficer] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    if (!Number.isFinite(grievanceId) || grievanceId <= 0) {
      setError("Invalid grievance ID.");
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [g, audit, filterMeta, me] = await Promise.all([
        fetchGrievanceById(grievanceId),
        fetchGrievanceAudit(grievanceId),
        fetchFilterMeta(),
        fetchWhoAmI().catch(() => null),
      ]);
      setDetail(g);
      setAuditEntries(audit);
      setMeta(filterMeta);
      setVerifiedOfficer(me?.officer ?? null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load grievance detail."
      );
    } finally {
      setLoading(false);
    }
  }, [grievanceId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleOverride = async (payload: {
    new_department_id: number;
    new_district_id?: number | null;
    reason: string;
    officer_id: string;
  }) => {
    setOverriding(true);
    setError(null);
    try {
      const updated = await overrideGrievance(grievanceId, payload);
      setDetail(updated);
      const freshAudit = await fetchGrievanceAudit(grievanceId);
      setAuditEntries(freshAudit);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to apply officer override."
      );
    } finally {
      setOverriding(false);
    }
  };

  return (
    <div style={{ display: "grid", gap: 20, maxWidth: 1040, width: "100%", marginInline: "auto" }}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 10,
        }}
      >
        <Link
          className="sanket-tap-link"
          to="/dashboard"
          style={{
            fontSize: "0.875rem",
            color: "var(--accent-primary)",
            fontWeight: 600,
          }}
        >
          ← {t("शिकायत सूची पर वापस", "Back to the complaint queue")}
        </Link>
      </div>

      {error && (
        <ErrorBanner
          title={t("शिकायत लोड नहीं हुई", "Unable to Load Ticket")}
          message={error}
          onRetry={() => void loadAll()}
        />
      )}

      {loading && <LoadingSkeleton variant="card" lines={6} />}

      {!loading && !detail && !error && (
        <EmptyState
          title={t("शिकायत नहीं मिली", "Grievance not found")}
          description="No grievance exists for this ID."
        />
      )}

      {!loading && detail && (
        <>
          {detail.status !== "closed" &&
            auditEntries.some((e) => e.action === "safety_alert") && (
              <div
                role="alert"
                data-testid="officer-safety-alert"
                style={{
                  padding: "12px 16px",
                  borderRadius: "var(--radius-md)",
                  border: "1px solid var(--status-reopened)",
                  backgroundColor: "var(--status-reopened-bg)",
                  color: "var(--status-reopened)",
                  fontWeight: 600,
                  fontSize: "0.9375rem",
                }}
              >
                🚨 Safety Alert: this complaint triggered danger signals and was held from AI auto-routing for immediate officer action.
              </div>
            )}
          <section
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
                gap: 12,
              }}
            >
              <div>
                <div
                  style={{
                    fontSize: "0.75rem",
                    color: "var(--text-muted)",
                    textTransform: "uppercase",
                  }}
                >
                  {t("शिकायत", "Grievance Ticket")} #{detail.id}
                </div>
                <h1
                  style={{
                    margin: "4px 0 0",
                    fontSize: "1.375rem",
                    fontFamily: "var(--font-mono)",
                    color: "var(--accent-primary)",
                  }}
                >
                  {detail.ticket_id}
                </h1>
              </div>

              <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
                {detail.duplicate_count && detail.duplicate_count > 1 && (
                  <button
                    type="button"
                    onClick={() => {
                      if (detail.cluster_id) setActiveClusterId(detail.cluster_id);
                    }}
                    title="Open Duplicate Cluster Explorer"
                    style={{
                      fontFamily: "var(--font-mono)",
                      fontSize: "0.75rem",
                      fontWeight: 700,
                      padding: "4px 10px",
                      borderRadius: "var(--radius-pill)",
                      backgroundColor: "var(--urgency-3-bg)",
                      color: "var(--urgency-3)",
                      border: "1px solid var(--urgency-3)",
                      cursor: detail.cluster_id ? "pointer" : "default",
                    }}
                  >
                    {detail.duplicate_count} similar complaints merged (Cluster #{detail.cluster_id}) • Inspect
                  </button>
                )}

                {detail.urgency_score && (
                  <UrgencyBadge
                    level={
                      Math.min(
                        5,
                        Math.max(1, detail.urgency_score)
                      ) as UrgencyLevel
                    }
                  />
                )}
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  onClick={() => setShowTracker(true)}
                >
                  {t("शिकायत का सफ़र देखें", "Track Live Journey")}
                </Button>
                <StatusChip status={detail.status} />
              </div>
            </div>

            <div
              style={{
                padding: 14,
                backgroundColor: "var(--bg-canvas)",
                borderRadius: "var(--radius-sm)",
                border: "1px solid var(--border-subtle)",
                fontSize: "0.9375rem",
                lineHeight: 1.55,
              }}
            >
              {detail.raw_text_redacted}
            </div>
            <TranslateComplaint grievanceId={detail.id} />

            <div
              style={{
                padding: 14,
                backgroundColor: "var(--bg-elevated)",
                borderRadius: "var(--radius-sm)",
                border: "1px solid var(--border-strong)",
                display: "grid",
                gap: 6,
              }}
            >
              <div
                style={{
                  fontSize: "0.75rem",
                  fontWeight: 700,
                  color: "var(--accent-primary)",
                  textTransform: "uppercase",
                }}
              >
                {t("विभाग चुनने का कारण", "Routing / Abstention Explanation")}
              </div>
              <div style={{ fontSize: "0.875rem", lineHeight: 1.45 }}>
                {detail.routing_reason ?? "Pending AI routing decision."}
              </div>
            </div>

            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
                gap: 12,
                fontSize: "0.8125rem",
              }}
            >
              <div>
                <span style={{ color: "var(--text-muted)" }}>{t("विभाग", "Department")}: </span>
                <strong>{detail.department_name ?? "Unassigned"}</strong>
              </div>
              <div>
                <span style={{ color: "var(--text-muted)" }}>{t("श्रेणी", "Category")}: </span>
                <strong>{detail.category ?? "—"}</strong>
              </div>
              <div>
                <span style={{ color: "var(--text-muted)" }}>{t("ज़िला", "District")}: </span>
                <strong>{displayDistrict(detail.district_name) ?? "Unassigned"}</strong>
              </div>
              <div>
                <span style={{ color: "var(--text-muted)" }}>{t("ब्लॉक", "Block")}: </span>
                <strong>{detail.block_name ?? "—"}</strong>
              </div>
              <div>
                <span style={{ color: "var(--text-muted)" }}>{t("समय-सीमा", "SLA")}: </span>
                <strong>
                  {detail.sla_days !== null ? `${detail.sla_days} days` : "—"}
                </strong>
              </div>
              <div>
                <span style={{ color: "var(--text-muted)" }}>{t("माध्यम / भाषा", "Mode / Lang")}: </span>
                <strong style={{ fontFamily: "var(--font-mono)" }}>
                  {detail.input_mode} / {detail.language}
                </strong>
              </div>
            </div>

            {detail.field_confidences &&
              Object.keys(detail.field_confidences).length > 0 && (
                <div style={{ display: "grid", gap: 8 }}>
                  <div
                    style={{
                      fontSize: "0.8125rem",
                      fontWeight: 600,
                      color: "var(--text-secondary)",
                    }}
                  >
                    {t("हर फ़ील्ड का भरोसा", "Per-Field Confidence Scores")}
                  </div>
                  <div
                    style={{
                      display: "grid",
                      gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
                      gap: 12,
                    }}
                  >
                    {detail.overall_confidence !== null &&
                      detail.overall_confidence !== undefined && (
                        <ConfidenceBar
                          label="overall_routing"
                          value={detail.overall_confidence * 100}
                        />
                      )}
                    {detail.transcription_confidence !== null &&
                      detail.transcription_confidence !== undefined && (
                        <ConfidenceBar
                          label="asr_transcription"
                          value={detail.transcription_confidence * 100}
                        />
                      )}
                    {detail.tag_confidence !== null &&
                      detail.tag_confidence !== undefined && (
                        <ConfidenceBar
                          label="vision_tags"
                          value={detail.tag_confidence * 100}
                        />
                      )}
                    {Object.entries(detail.field_confidences).map(
                      ([field, val]) => (
                        <ConfidenceBar
                          key={field}
                          label={field}
                          value={val * 100}
                        />
                      )
                    )}
                  </div>
                </div>
              )}
          </section>

          <LiveTriagePreview
            text={detail.raw_text_redacted}
            debounceMs={0}
            minChars={3}
            title={t("दूसरी कुंजी · स्वतंत्र विश्लेषण", "Second key · independent explanation")}
            subtitle="How the offline Sentinel model reads the stored (redacted) text, and which words drive it. Use it to sanity-check the routing or an override."
          />

          {meta && (
            <OverrideModal
              departments={meta.departments}
              districts={meta.districts}
              currentDepartmentId={detail.department_id}
              currentDistrictId={detail.district_id}
              verifiedOfficer={verifiedOfficer}
              submitting={overriding}
              onSubmit={handleOverride}
            />
          )}

          <ResolutionPanel
            grievanceId={detail.id}
            ticketId={detail.ticket_id}
            status={detail.status}
            verifiedOfficer={verifiedOfficer}
            onResolved={() => void loadAll()}
          />

          <section
            style={{
              backgroundColor: "var(--bg-surface)",
              border: "1px solid var(--border-subtle)",
              borderRadius: "var(--radius-md)",
              padding: 20,
              display: "grid",
              gap: 12,
            }}
          >
            <h2 style={{ margin: 0, fontSize: "1rem" }}>
              {t("कार्रवाई का स्थायी रिकॉर्ड", "Immutable Audit History")}
            </h2>
            <AuditTimeline entries={auditEntries} />
          </section>
        </>
      )}

      <ClusterDetailModal
        clusterId={activeClusterId}
        onClose={() => setActiveClusterId(null)}
      />

      {showTracker && detail && (
        <ComplaintJourneyTracker
          grievanceId={detail.id}
          initialDetail={detail}
          mode="modal"
          onClose={() => setShowTracker(false)}
          onUpdated={(updated) => {
            setDetail(updated);
            void loadAll();
          }}
        />
      )}
    </div>
  );
}
