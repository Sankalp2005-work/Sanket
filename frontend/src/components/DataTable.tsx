"use client";

import type { ReactNode } from "react";
import { useLocale } from "@/lib/locale";
import { Button } from "./Button";
import { EmptyState } from "./EmptyState";
import { ErrorBanner } from "./ErrorBanner";
import { LoadingSkeleton } from "./LoadingSkeleton";

export interface DataTableColumn<T> {
  key: string;
  header: string;
  render: (row: T) => ReactNode;
  width?: string;
}

export interface DataTableProps<T> {
  caption: string;
  columns: DataTableColumn<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  emptyTitle?: string;
  emptyDescription?: string;
  page?: number;
  pageSize?: number;
  totalItems?: number;
  onPageChange?: (nextPage: number) => void;
}

export function DataTable<T>({
  caption,
  columns,
  rows,
  rowKey,
  loading = false,
  error = null,
  onRetry,
  emptyTitle,
  emptyDescription,
  page = 1,
  pageSize = 10,
  totalItems,
  onPageChange,
}: DataTableProps<T>) {
  const { t } = useLocale();
  if (error) {
    return (
      <ErrorBanner
        title={t("सूची लोड नहीं हुई", "Unable to load table")}
        message={error}
        onRetry={onRetry}
      />
    );
  }

  if (loading) {
    return (
      <div
        style={{
          backgroundColor: "var(--bg-surface)",
          border: "1px solid var(--border-subtle)",
          borderRadius: "var(--radius-md)",
          padding: 16,
        }}
      >
        <LoadingSkeleton variant="row" />
        <LoadingSkeleton variant="row" />
        <LoadingSkeleton variant="row" />
      </div>
    );
  }

  if (rows.length === 0) {
    return <EmptyState title={emptyTitle ?? t("कोई रिकॉर्ड नहीं मिला", "No records found")} description={emptyDescription ?? t("डेटा आने पर रिकॉर्ड यहाँ दिखेंगे।", "Records will appear here once data is available.")} />;
  }

  const total = totalItems ?? rows.length;
  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div style={{ display: "grid", gap: 12 }}>
      <div
        tabIndex={0}
        role="region"
        aria-label={caption}
        className="sanket-table-wrapper"
      >
        <table className="sanket-table sanket-table--stack">
          <caption
            style={{
              textAlign: "left",
              padding: "10px 14px",
              fontSize: "0.75rem",
              color: "var(--text-muted)",
              borderBottom: "1px solid var(--border-subtle)",
            }}
          >
            {caption}
          </caption>
          <thead>
            <tr>
              {columns.map((col) => (
                <th key={col.key} scope="col" style={{ width: col.width }}>
                  {col.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={rowKey(row)}>
                {columns.map((col) => (
                  <td key={col.key} data-label={col.header}>{col.render(row)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {onPageChange && (
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            fontSize: "0.8125rem",
            color: "var(--text-muted)",
          }}
        >
          <span>
            {t(`पेज ${page} / ${totalPages} (कुल ${total})`, `Page ${page} of ${totalPages} (${total} total)`)}
          </span>
          <div style={{ display: "flex", gap: 8 }}>
            <Button
              variant="secondary"
              size="sm"
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
            >
              {t("पिछला", "Previous")}
            </Button>
            <Button
              variant="secondary"
              size="sm"
              disabled={page >= totalPages}
              onClick={() => onPageChange(page + 1)}
            >
              {t("अगला", "Next")}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
