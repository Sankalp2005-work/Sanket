"use client";

import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  fetchClusterDetail,
  type ClusterDetailResponse,
} from "@/lib/api";
import { Button } from "./Button";
import { ErrorBanner } from "./ErrorBanner";
import { LoadingSkeleton } from "./LoadingSkeleton";
import { StatusChip, type GrievanceStatus } from "./StatusChip";
import { displayDistrict } from "@/lib/districts";

export interface ClusterDetailModalProps {
  clusterId: number | null;
  onClose: () => void;
}

export function ClusterDetailModal({
  clusterId,
  onClose,
}: ClusterDetailModalProps) {
  const [cluster, setCluster] = useState<ClusterDetailResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (clusterId === null) {
      setCluster(null);
      setError(null);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);

    void fetchClusterDetail(clusterId)
      .then((res) => {
        if (!cancelled) setCluster(res);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : `Unable to load Cluster #${clusterId}.`
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [clusterId]);

  useEffect(() => {
    if (clusterId === null) return;
    const onKeyDown = (ev: KeyboardEvent) => {
      if (ev.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [clusterId, onClose]);

  if (clusterId === null) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`Duplicate Cluster #${clusterId} Explorer`}
      onClick={onClose}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 1000,
        backgroundColor: "rgba(23, 20, 21, 0.56)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 16,
      }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{
          width: "100%",
          maxWidth: 740,
          maxHeight: "85vh",
          overflowY: "auto",
          backgroundColor: "var(--bg-surface)",
          borderRadius: "var(--radius-md)",
          border: "1px solid var(--border-strong)",
          boxShadow: "0 20px 50px rgba(0, 0, 0, 0.25)",
          padding: 20,
          display: "grid",
          gap: 16,
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "flex-start",
            gap: 12,
            borderBottom: "1px solid var(--border-subtle)",
            paddingBottom: 12,
          }}
        >
          <div style={{ display: "grid", gap: 4 }}>
            <span
              style={{
                fontSize: "0.75rem",
                fontWeight: 700,
                textTransform: "uppercase",
                letterSpacing: "0.06em",
                color: "var(--accent-primary)",
              }}
            >
              HDBSCAN + pgvector Duplicate Cluster
            </span>
            <h2 style={{ margin: 0, fontSize: "1.125rem" }}>
              Cluster #{clusterId}
              {cluster ? ` • ${cluster.member_count} Merged Complaints` : ""}
            </h2>
          </div>
          <Button type="button" variant="secondary" size="sm" onClick={onClose}>
            Close
          </Button>
        </div>

        {loading && <LoadingSkeleton variant="card" lines={5} />}

        {error && !loading && (
          <ErrorBanner
            title="Cluster Load Error"
            message={error}
            dismissible
            onDismiss={() => setError(null)}
          />
        )}

        {cluster && !loading && (
          <>
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))",
                gap: 10,
                padding: 12,
                borderRadius: "var(--radius-sm)",
                backgroundColor: "var(--bg-canvas)",
                border: "1px solid var(--border-subtle)",
                fontSize: "0.8125rem",
              }}
            >
              <div>
                <div style={{ color: "var(--text-muted)", fontSize: "0.75rem" }}>
                  Master Ticket
                </div>
                <strong style={{ fontFamily: "var(--font-mono)" }}>
                  {cluster.master_ticket_id}
                </strong>
              </div>
              <div>
                <div style={{ color: "var(--text-muted)", fontSize: "0.75rem" }}>
                  Department
                </div>
                <strong>{cluster.department_name ?? "—"}</strong>
              </div>
              <div>
                <div style={{ color: "var(--text-muted)", fontSize: "0.75rem" }}>
                  District
                </div>
                <strong>{displayDistrict(cluster.district_name) ?? "—"}</strong>
              </div>
              <div>
                <div style={{ color: "var(--text-muted)", fontSize: "0.75rem" }}>
                  Cluster Quality
                </div>
                <strong>{(cluster.cluster_quality_score * 100).toFixed(0)}%</strong>
              </div>
            </div>

            <div style={{ display: "grid", gap: 10 }}>
              <div
                style={{
                  fontSize: "0.8125rem",
                  fontWeight: 700,
                  color: "var(--text-secondary)",
                }}
              >
                Cluster Members ({cluster.members.length})
              </div>

              {cluster.members.map((m) => (
                <div
                  key={m.grievance_id}
                  style={{
                    padding: 12,
                    borderRadius: "var(--radius-sm)",
                    backgroundColor: "var(--bg-canvas)",
                    border: m.is_master
                      ? "1px solid var(--accent-primary)"
                      : "1px solid var(--border-subtle)",
                    display: "grid",
                    gap: 6,
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      gap: 8,
                      flexWrap: "wrap",
                    }}
                  >
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 8,
                        flexWrap: "wrap",
                      }}
                    >
                      <Link
                        to={`/dashboard/${m.grievance_id}`}
                        onClick={onClose}
                        style={{
                          fontFamily: "var(--font-mono)",
                          fontWeight: 700,
                          fontSize: "0.8125rem",
                          color: "var(--accent-primary)",
                          textDecoration: "underline",
                        }}
                      >
                        {m.ticket_id}
                      </Link>
                      {m.is_master && (
                        <span
                          style={{
                            fontSize: "0.6875rem",
                            fontWeight: 700,
                            padding: "2px 7px",
                            borderRadius: "var(--radius-pill)",
                            backgroundColor: "var(--accent-primary)",
                            color: "#FFFFFF",
                          }}
                        >
                          MASTER
                        </span>
                      )}
                      <StatusChip status={m.status as GrievanceStatus} />
                    </div>
                    <span
                      style={{
                        fontFamily: "var(--font-mono)",
                        fontSize: "0.75rem",
                        color: "var(--text-muted)",
                      }}
                    >
                      {(m.similarity_score * 100).toFixed(1)}% similarity
                    </span>
                  </div>
                  <p
                    style={{
                      margin: 0,
                      fontSize: "0.8125rem",
                      color: "var(--text-secondary)",
                      lineHeight: 1.45,
                    }}
                  >
                    {m.snippet}
                  </p>
                </div>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
