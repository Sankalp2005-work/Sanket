"use client";

import { Link } from "react-router-dom";
import { useCallback, useEffect, useState } from "react";
import {
  AuditTimeline,
  Button,
  ClusterDetailModal,
  ComplaintJourneyTracker,
  ConfidenceBar,
  DataTable,
  EmptyState,
  ErrorBanner,
  GrievanceQueueRow,
  LoadingSkeleton,
  OverrideModal,
  StatusChip,
  UrgencyBadge,
  type DataTableColumn,
  type UrgencyLevel,
  ResolutionQualityPanel,
} from "@/components";
import {
  fetchFilterMeta,
  fetchGrievanceAudit,
  fetchGrievanceById,
  fetchGrievances,
  overrideGrievance,
  type AuditLogEntry,
  type FilterMetaResponse,
  type GrievanceDetail,
  type GrievanceListItem,
} from "@/lib/api";
import { displayDistrict } from "@/lib/districts";

const PAGE_SIZE = 15;

export default function DashboardPage() {
  const [meta, setMeta] = useState<FilterMetaResponse | null>(null);
  const [items, setItems] = useState<GrievanceListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loadingList, setLoadingList] = useState(true);
  const [listError, setListError] = useState<string | null>(null);

  // Filters
  const [departmentId, setDepartmentId] = useState<string>("");
  const [districtId, setDistrictId] = useState<string>("");
  const [minUrgency, setMinUrgency] = useState<string>("");
  const [maxUrgency, setMaxUrgency] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [dateFrom, setDateFrom] = useState<string>("");
  const [dateTo, setDateTo] = useState<string>("");
  const [abstainedFirst, setAbstainedFirst] = useState<boolean>(true);

  // Selected detail inspector
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<GrievanceDetail | null>(null);
  const [auditEntries, setAuditEntries] = useState<AuditLogEntry[]>([]);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [overriding, setOverriding] = useState(false);
  const [activeClusterId, setActiveClusterId] = useState<number | null>(null);
  const [ticketQuery, setTicketQuery] = useState("");
  const [trackingId, setTrackingId] = useState<number | null>(null);

  useEffect(() => {
    void fetchFilterMeta()
      .then((res) => setMeta(res))
      .catch(() => {
        // Non-fatal; list error banner handles connectivity issues
      });
  }, []);

  const loadList = useCallback(async () => {
    setLoadingList(true);
    setListError(null);
    try {
      const res = await fetchGrievances({
        department_id: departmentId ? Number(departmentId) : undefined,
        district_id: districtId ? Number(districtId) : undefined,
        min_urgency: minUrgency ? Number(minUrgency) : undefined,
        max_urgency: maxUrgency ? Number(maxUrgency) : undefined,
        status: statusFilter || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        abstained_first: abstainedFirst,
        limit: PAGE_SIZE,
        offset: (page - 1) * PAGE_SIZE,
        ticket: ticketQuery.trim() || undefined,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      setListError(
        err instanceof Error ? err.message : "Failed to load officer queue."
      );
    } finally {
      setLoadingList(false);
    }
  }, [
    ticketQuery,
    departmentId,
    districtId,
    minUrgency,
    maxUrgency,
    statusFilter,
    dateFrom,
    dateTo,
    abstainedFirst,
    page,
  ]);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  const loadDetail = useCallback(async (id: number) => {
    setSelectedId(id);
    setLoadingDetail(true);
    setDetailError(null);
    try {
      const [g, audit] = await Promise.all([
        fetchGrievanceById(id),
        fetchGrievanceAudit(id),
      ]);
      setDetail(g);
      setAuditEntries(audit);
    } catch (err) {
      setDetailError(
        err instanceof Error ? err.message : "Unable to load grievance details."
      );
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  const handleOverrideSubmit = async (payload: {
    new_department_id: number;
    new_district_id?: number | null;
    reason: string;
    officer_id: string;
  }) => {
    if (selectedId === null) return;
    setOverriding(true);
    setDetailError(null);
    try {
      const updated = await overrideGrievance(selectedId, payload);
      setDetail(updated);
      const freshAudit = await fetchGrievanceAudit(selectedId);
      setAuditEntries(freshAudit);
      await loadList();
    } catch (err) {
      setDetailError(
        err instanceof Error ? err.message : "Failed to save override."
      );
    } finally {
      setOverriding(false);
    }
  };

  const resetFilters = () => {
    setTicketQuery("");
    setDepartmentId("");
    setDistrictId("");
    setMinUrgency("");
    setMaxUrgency("");
    setStatusFilter("");
    setDateFrom("");
    setDateTo("");
    setAbstainedFirst(true);
    setPage(1);
  };

  const columns: DataTableColumn<GrievanceListItem>[] = [
    {
      key: "ticket",
      header: "Ticket & Summary",
      render: (row) => <GrievanceQueueRow item={row} />,
    },
    {
      key: "dept",
      header: "Department",
      render: (row) => (
        <div style={{ display: "grid", gap: 2 }}>
          <span style={{ fontSize: "0.8125rem", fontWeight: 500 }}>
            {row.department_name ?? "Unassigned"}
          </span>
          <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
            {displayDistrict(row.district_name) ?? "District unassigned"}
          </span>
        </div>
      ),
    },
    {
      key: "urgency",
      header: "Urgency",
      render: (row) =>
        row.urgency_score ? (
          <UrgencyBadge
            level={Math.min(5, Math.max(1, row.urgency_score)) as UrgencyLevel}
            showLabel={false}
          />
        ) : (
          <span style={{ color: "var(--text-muted)", fontSize: "0.75rem" }}>
            —
          </span>
        ),
    },
    {
      key: "confidence",
      header: "Confidence",
      render: (row) =>
        row.overall_confidence !== null ? (
          <ConfidenceBar value={row.overall_confidence * 100} />
        ) : (
          <span style={{ color: "var(--text-muted)", fontSize: "0.75rem" }}>
            Pending
          </span>
        ),
    },
    {
      key: "status",
      header: "Status",
      render: (row) => <StatusChip status={row.status} />,
    },
    {
      key: "actions",
      header: "Actions",
      render: (row) => (
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <Button
            size="sm"
            variant={selectedId === row.id ? "primary" : "secondary"}
            onClick={() => void loadDetail(row.id)}
          >
            Inspect
          </Button>
          <Link
            to={`/dashboard/${row.id}`}
            style={{
              fontSize: "0.75rem",
              color: "var(--accent-primary)",
              fontWeight: 600,
              whiteSpace: "nowrap",
            }}
          >
            Full View
          </Link>
        </div>
      ),
    },
  ];

  return (
    <div style={{ display: "grid", gap: 18 }}>
      <header
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-end",
          gap: 12,
          flexWrap: "wrap",
        }}
      >
        <div>
          <h1 style={{ margin: 0, fontSize: "1.375rem" }}>
            Officer Operations Queue
          </h1>
          <p
            style={{
              margin: "4px 0 0",
              fontSize: "0.875rem",
              color: "var(--text-muted)",
            }}
          >
            Review abstained cases, inspect AI routing reasons & per-field
            confidence, and apply audited human overrides.
          </p>
        </div>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => void loadList()}
          disabled={loadingList}
        >
          Refresh Queue
        </Button>
      </header>

      <ResolutionQualityPanel />

      {/* Filter Bar */}
      <section
        aria-label="Queue Filters"
        style={{
          backgroundColor: "var(--bg-surface)",
          border: "1px solid var(--border-subtle)",
          borderRadius: "var(--radius-md)",
          padding: 16,
          display: "grid",
          gap: 12,
        }}
      >
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(165px, 1fr))",
            gap: 10,
          }}
        >
          <div style={{ display: "grid", gap: 4 }}>
            <label
              htmlFor="filter-department"
              style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}
            >
              Department
            </label>
            <select
              id="filter-department"
              value={departmentId}
              onChange={(e) => {
                setDepartmentId(e.target.value);
                setPage(1);
              }}
              style={{
                backgroundColor: "var(--bg-canvas)",
                color: "var(--text-primary)",
                border: "1px solid var(--border-strong)",
                borderRadius: "var(--radius-sm)",
                padding: "7px 10px",
                fontSize: "0.8125rem",
              }}
            >
              <option value="">All Departments</option>
              {meta?.departments.map((d) => (
                <option key={d.id} value={d.id}>
                  {displayDistrict(d.name)}
                </option>
              ))}
            </select>
          </div>

          <div style={{ display: "grid", gap: 4 }}>
            <label
              htmlFor="filter-district"
              style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}
            >
              District
            </label>
            <select
              id="filter-district"
              value={districtId}
              onChange={(e) => {
                setDistrictId(e.target.value);
                setPage(1);
              }}
              style={{
                backgroundColor: "var(--bg-canvas)",
                color: "var(--text-primary)",
                border: "1px solid var(--border-strong)",
                borderRadius: "var(--radius-sm)",
                padding: "7px 10px",
                fontSize: "0.8125rem",
              }}
            >
              <option value="">All Districts</option>
              {meta?.districts.map((dist) => (
                <option key={dist.id} value={dist.id}>
                  {dist.name}
                </option>
              ))}
            </select>
          </div>

          <div style={{ display: "grid", gap: 4 }}>
            <label
              htmlFor="filter-status"
              style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}
            >
              Status
            </label>
            <select
              id="filter-status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
              style={{
                backgroundColor: "var(--bg-canvas)",
                color: "var(--text-primary)",
                border: "1px solid var(--border-strong)",
                borderRadius: "var(--radius-sm)",
                padding: "7px 10px",
                fontSize: "0.8125rem",
              }}
            >
              <option value="">All Statuses</option>
              <option value="abstained">Human Review (Abstained)</option>
              <option value="auto_routed">Auto-Routed</option>
              <option value="overridden">Overridden</option>
              <option value="resolved">Awaiting citizen</option>
              <option value="reopened">Reopened</option>
              <option value="pending">Pending Processing</option>
              <option value="closed">Closed</option>
            </select>
          </div>

          <div style={{ display: "grid", gap: 4 }}>
            <label
              htmlFor="filter-min-urgency"
              style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}
            >
              Min Urgency
            </label>
            <select
              id="filter-min-urgency"
              value={minUrgency}
              onChange={(e) => {
                setMinUrgency(e.target.value);
                setPage(1);
              }}
              style={{
                backgroundColor: "var(--bg-canvas)",
                color: "var(--text-primary)",
                border: "1px solid var(--border-strong)",
                borderRadius: "var(--radius-sm)",
                padding: "7px 10px",
                fontSize: "0.8125rem",
              }}
            >
              <option value="">Any</option>
              <option value="5">5 - Critical</option>
              <option value="4">4 - High</option>
              <option value="3">3 - Medium</option>
              <option value="2">2 - Routine</option>
              <option value="1">1 - Low</option>
            </select>
          </div>

          <div style={{ display: "grid", gap: 4 }}>
            <label
              htmlFor="filter-max-urgency"
              style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}
            >
              Max Urgency
            </label>
            <select
              id="filter-max-urgency"
              value={maxUrgency}
              onChange={(e) => {
                setMaxUrgency(e.target.value);
                setPage(1);
              }}
              style={{
                backgroundColor: "var(--bg-canvas)",
                color: "var(--text-primary)",
                border: "1px solid var(--border-strong)",
                borderRadius: "var(--radius-sm)",
                padding: "7px 10px",
                fontSize: "0.8125rem",
              }}
            >
              <option value="">Any</option>
              <option value="5">5 - Critical</option>
              <option value="4">4 - High</option>
              <option value="3">3 - Medium</option>
              <option value="2">2 - Routine</option>
              <option value="1">1 - Low</option>
            </select>
          </div>

          <div style={{ display: "grid", gap: 4 }}>
            <label
              htmlFor="filter-ticket"
              style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}
            >
              Ticket or phone code
            </label>
            <input
              id="filter-ticket"
              type="search"
              placeholder="SANKET-2026-… or 13384223"
              value={ticketQuery}
              onChange={(e) => {
                setTicketQuery(e.target.value);
                setPage(1);
              }}
              style={{
                backgroundColor: "var(--bg-canvas)",
                color: "var(--text-primary)",
                border: "1px solid var(--border-strong)",
                borderRadius: "var(--radius-sm)",
                padding: "6px 10px",
                fontSize: "0.8125rem",
                fontFamily: "var(--font-mono)",
              }}
            />
          </div>

          <div style={{ display: "grid", gap: 4 }}>
            <label
              htmlFor="filter-date-from"
              style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}
            >
              From Date
            </label>
            <input
              id="filter-date-from"
              type="date"
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value);
                setPage(1);
              }}
              style={{
                backgroundColor: "var(--bg-canvas)",
                color: "var(--text-primary)",
                border: "1px solid var(--border-strong)",
                borderRadius: "var(--radius-sm)",
                padding: "6px 10px",
                fontSize: "0.8125rem",
              }}
            />
          </div>

          <div style={{ display: "grid", gap: 4 }}>
            <label
              htmlFor="filter-date-to"
              style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}
            >
              To Date
            </label>
            <input
              id="filter-date-to"
              type="date"
              value={dateTo}
              onChange={(e) => {
                setDateTo(e.target.value);
                setPage(1);
              }}
              style={{
                backgroundColor: "var(--bg-canvas)",
                color: "var(--text-primary)",
                border: "1px solid var(--border-strong)",
                borderRadius: "var(--radius-sm)",
                padding: "6px 10px",
                fontSize: "0.8125rem",
              }}
            />
          </div>
        </div>

        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: 10,
          }}
        >
          <label
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 8,
              fontSize: "0.8125rem",
              color: "var(--text-secondary)",
              cursor: "pointer",
            }}
          >
            <input
              type="checkbox"
              checked={abstainedFirst}
              onChange={(e) => {
                setAbstainedFirst(e.target.checked);
                setPage(1);
              }}
            />
            Show Abstained (Needs Human Review) First
          </label>
          <Button variant="secondary" size="sm" onClick={resetFilters}>
            Clear Filters
          </Button>
        </div>
      </section>

      {/* Queue Table */}
      <DataTable
        caption={`Grievance Queue (${total} matching records)`}
        columns={columns}
        rows={items}
        rowKey={(row) => String(row.id)}
        loading={loadingList}
        error={listError}
        onRetry={() => void loadList()}
        emptyTitle="No grievances match these filters"
        emptyDescription="Try clearing or broadening your department, district, urgency, status, or date filters."
        page={page}
        pageSize={PAGE_SIZE}
        totalItems={total}
        onPageChange={setPage}
      />

      {/* Inline Detail Inspector */}
      {selectedId !== null && (
        <section
          aria-label="Selected Grievance Inspector"
          style={{
            backgroundColor: "var(--bg-surface)",
            border: "1px solid var(--border-strong)",
            borderRadius: "var(--radius-md)",
            padding: 20,
            display: "grid",
            gap: 16,
          }}
        >
          {detailError && (
            <ErrorBanner
              title="Inspector Error"
              message={detailError}
              dismissible
              onDismiss={() => setDetailError(null)}
            />
          )}

          {loadingDetail && <LoadingSkeleton variant="card" lines={5} />}

          {!loadingDetail && detail && (
            <>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: 12,
                }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  <span
                    style={{
                      fontFamily: "var(--font-mono)",
                      fontWeight: 700,
                      fontSize: "1.125rem",
                      color: "var(--accent-primary)",
                    }}
                  >
                    {detail.ticket_id}
                  </span>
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
                        padding: "3px 9px",
                        borderRadius: "var(--radius-pill)",
                        backgroundColor: "var(--urgency-3-bg)",
                        color: "var(--urgency-3)",
                        border: "1px solid var(--urgency-3)",
                        cursor: detail.cluster_id ? "pointer" : "default",
                      }}
                    >
                      {detail.duplicate_count} similar merged ? Inspect
                    </button>
                  )}
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    onClick={() => setTrackingId(detail.id)}
                  >
                    Track Live Journey
                  </Button>
                  <StatusChip status={detail.status} />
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
                  {detail.sla_days !== null && (
                    <span
                      style={{
                        fontFamily: "var(--font-mono)",
                        fontSize: "0.75rem",
                        color: "var(--text-muted)",
                      }}
                    >
                      SLA: {detail.sla_days}d
                    </span>
                  )}
                </div>
                <Link
                  to={`/dashboard/${detail.id}`}
                  style={{
                    fontSize: "0.8125rem",
                    color: "var(--accent-primary)",
                    fontWeight: 600,
                  }}
                >
                  Open Dedicated Ticket Page →
                </Link>
              </div>

              <div
                style={{
                  padding: 14,
                  borderRadius: "var(--radius-sm)",
                  backgroundColor: "var(--bg-canvas)",
                  border: "1px solid var(--border-subtle)",
                  display: "grid",
                  gap: 6,
                }}
              >
                <div
                  style={{
                    fontSize: "0.75rem",
                    color: "var(--text-muted)",
                    textTransform: "uppercase",
                    letterSpacing: "0.04em",
                  }}
                >
                  Redacted Grievance Text
                </div>
                <div style={{ fontSize: "0.9375rem", lineHeight: 1.5 }}>
                  {detail.raw_text_redacted}
                </div>
              </div>

              {/* Prominent AI Routing / Abstention Reason */}
              <div
                style={{
                  padding: 14,
                  borderRadius: "var(--radius-sm)",
                  backgroundColor: "var(--bg-elevated)",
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
                  Decision & Routing Reason
                </div>
                <div style={{ fontSize: "0.875rem", lineHeight: 1.45 }}>
                  {detail.routing_reason ?? "Pending AI routing decision."}
                </div>
                <div
                  style={{
                    display: "flex",
                    gap: 16,
                    flexWrap: "wrap",
                    fontSize: "0.75rem",
                    color: "var(--text-muted)",
                    fontFamily: "var(--font-mono)",
                  }}
                >
                  <span>Dept: {detail.department_name ?? "Unassigned"}</span>
                  <span>Category: {detail.category ?? "—"}</span>
                  <span>District: {displayDistrict(detail.district_name) ?? "Unassigned"}</span>
                  <span>Block: {detail.block_name ?? "—"}</span>
                </div>
              </div>

              {/* Per-Field Confidence Breakdown */}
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
                      Per-Field Confidence Breakdown
                    </div>
                    <div
                      style={{
                        display: "grid",
                        gridTemplateColumns:
                          "repeat(auto-fit, minmax(180px, 1fr))",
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

              {meta && (
                <OverrideModal
                  key={detail.id}
                  departments={meta.departments}
                  districts={meta.districts}
                  currentDepartmentId={detail.department_id}
                  currentDistrictId={detail.district_id}
                  submitting={overriding}
                  onSubmit={handleOverrideSubmit}
                />
              )}

              <div style={{ display: "grid", gap: 10 }}>
                <h3 style={{ margin: 0, fontSize: "0.9375rem" }}>
                  Immutable Audit History
                </h3>
                <AuditTimeline entries={auditEntries} />
              </div>
            </>
          )}

          {!loadingDetail && !detail && !detailError && (
            <EmptyState
              title="No ticket selected"
              description="Select a grievance row above to inspect its routing reason and audit trail."
            />
          )}
        </section>
      )}

      <ClusterDetailModal
        clusterId={activeClusterId}
        onClose={() => setActiveClusterId(null)}
      />

      {trackingId !== null && (
        <ComplaintJourneyTracker
          grievanceId={trackingId}
          initialDetail={detail && detail.id === trackingId ? detail : null}
          mode="modal"
          onClose={() => setTrackingId(null)}
          onUpdated={(updated) => {
            if (detail && detail.id === updated.id) setDetail(updated);
            void loadList();
          }}
        />
      )}
    </div>
  );
}
