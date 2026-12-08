import { LoadingSkeleton } from "./LoadingSkeleton";
import { useLocale } from "@/lib/locale";

import type { GrievanceStatusValue } from "@/lib/api";

export type GrievanceStatus = GrievanceStatusValue;

export interface StatusChipProps {
  status: GrievanceStatus;
  loading?: boolean;
  audience?: "citizen" | "officer";
}

const STATUS_META: Record<
  GrievanceStatus,
  { label: string; color: string; bg: string }
> = {
  pending: {
    label: "Pending Processing",
    color: "var(--urgency-2)",
    bg: "var(--urgency-2-bg)",
  },
  auto_routed: {
    label: "Auto-Routed",
    color: "var(--status-auto-routed)",
    bg: "var(--status-auto-routed-bg)",
  },
  abstained: {
    label: "Human Review",
    color: "var(--status-abstained)",
    bg: "var(--status-abstained-bg)",
  },
  overridden: {
    label: "Overridden",
    color: "var(--status-overridden)",
    bg: "var(--status-overridden-bg)",
  },
  resolved: {
    label: "Awaiting Citizen",
    color: "var(--status-resolved)",
    bg: "var(--status-resolved-bg)",
  },
  reopened: {
    label: "Reopened",
    color: "var(--status-reopened)",
    bg: "var(--status-reopened-bg)",
  },
  closed: {
    label: "Closed",
    color: "var(--status-closed)",
    bg: "var(--status-closed-bg)",
  },
};

const STATUS_HI: Record<GrievanceStatus, string> = {
  pending: "प्रक्रिया जारी",
  auto_routed: "विभाग को भेजी गई",
  abstained: "अधिकारी समीक्षा",
  overridden: "विभाग बदला गया",
  resolved: "नागरिक की पुष्टि बाकी",
  reopened: "फिर खुली",
  closed: "बंद",
};

const CITIZEN_STATUS: Record<GrievanceStatus, string> = {
  pending: "Being processed",
  auto_routed: "Sent to department",
  abstained: "Officer review",
  overridden: "Department updated",
  resolved: "Your response needed",
  reopened: "Reopened",
  closed: "Closed",
};

export function StatusChip({ status, loading = false, audience = "officer" }: StatusChipProps) {
  const { t } = useLocale();
  if (loading) {
    return <LoadingSkeleton variant="block" lines={1} height={22} />;
  }

  const meta = STATUS_META[status];

  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 6,
        padding: "3px 10px",
        borderRadius: "var(--radius-pill)",
        backgroundColor: meta.bg,
        color: meta.color,
        border: `1px solid ${meta.color}`,
        fontSize: "0.75rem",
        fontWeight: 600,
        whiteSpace: "nowrap",
      }}
    >
      <span
        aria-hidden="true"
        style={{
          width: 6,
          height: 6,
          borderRadius: "var(--radius-pill)",
          backgroundColor: meta.color,
        }}
      />
      {t(STATUS_HI[status], audience === "citizen" ? CITIZEN_STATUS[status] : meta.label)}
    </span>
  );
}
