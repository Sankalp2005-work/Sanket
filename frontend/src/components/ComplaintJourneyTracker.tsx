"use client";

import { AnimatePresence, motion } from "framer-motion";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  fetchGrievanceAudit,
  fetchGrievanceById,
  verifyGrievanceResolution,
  type AuditLogEntry,
  type GrievanceDetail,
} from "@/lib/api";
import { Button } from "./Button";
import { ErrorBanner } from "./ErrorBanner";
import { LoadingSkeleton } from "./LoadingSkeleton";

export interface ComplaintJourneyTrackerProps {
  grievanceId: number;
  initialDetail?: GrievanceDetail | null;
  mode?: "modal" | "inline";
  onClose?: () => void;
  onUpdated?: (updated: GrievanceDetail) => void;
}

interface OfficerAssignment {
  dept: string;
  officer: string;
  designation: string;
  contact: string;
}

const TOTAL_STAGES = 14;
const POLL_INTERVAL_MS = 4000;

function getUpOfficerDetails(detail: GrievanceDetail): OfficerAssignment {
  const code = (detail.department_code ?? "").toUpperCase();
  const dist = detail.district_name ?? "Uttar Pradesh";

  if (code.includes("JAL")) {
    return {
      dept: detail.department_name ?? "जल निगम (पानी विभाग)",
      officer: "राजीव कुमार वर्मा (Er. Rajeev Verma)",
      designation: `जल अधिकारी • ${dist}`,
      contact: "+91 522 262 0140",
    };
  }
  if (code.includes("PWD")) {
    return {
      dept: detail.department_name ?? "लोक निर्माण विभाग (सड़क / PWD)",
      officer: "हरीश चंद्र तिवारी (Er. Harish Tiwari)",
      designation: `सड़क इंजीनियर • ${dist}`,
      contact: "+91 522 223 7418",
    };
  }
  if (code.includes("UPPCL") || code.includes("POWER")) {
    return {
      dept: detail.department_name ?? "बिजली विभाग (UPPCL)",
      officer: "आनंद प्रकाश मिश्रा (Er. Anand Mishra)",
      designation: `बिजली अधिकारी (SDO) • ${dist}`,
      contact: "1912 / +91 522 228 7525",
    };
  }
  if (code.includes("HEALTH")) {
    return {
      dept: detail.department_name ?? "स्वास्थ्य विभाग (अस्पताल / CMO)",
      officer: "डॉ. सुनीता श्रीवास्तव (Dr. Sunita)",
      designation: `चिकित्सा अधिकारी • ${dist}`,
      contact: "104 / +91 522 261 4820",
    };
  }
  if (code.includes("EDU")) {
    return {
      dept: detail.department_name ?? "शिक्षा विभाग (स्कूल / BSA)",
      officer: "मनोज कुमार पांडेय (Manoj Pandey)",
      designation: `शिक्षा अधिकारी • ${dist}`,
      contact: "+91 522 278 0312",
    };
  }
  if (code.includes("REV")) {
    return {
      dept: detail.department_name ?? "राजस्व एवं तहसील विभाग",
      officer: "पंकज सिंह (Pankaj Singh)",
      designation: `तहसीलदार • ${dist}`,
      contact: "+91 522 262 9104",
    };
  }
  if (detail.domain === "up_tourism" || code.includes("TOUR")) {
    return {
      dept: detail.department_name ?? "उत्तर प्रदेश पर्यटन विभाग",
      officer: "कविता शुक्ला (Kavita Shukla)",
      designation: `पर्यटन अधिकारी • ${dist}`,
      contact: "1363 / +91 522 230 8916",
    };
  }
  return {
    dept: detail.department_name ?? "जनसुनवाई 1076 सहायता केंद्र",
    officer: "आलोक त्रिपाठी (Alok Tripathi)",
    designation: `जिला नोडल अधिकारी • ${dist}`,
    contact: "1076 / +91 522 223 5100",
  };
}

function getFriendlyStatusLabel(status: GrievanceDetail["status"]): {
  label: string;
  bg: string;
  color: string;
  border: string;
} {
  switch (status) {
    case "closed":
      return {
        label: "समाधान पूरा • Closed",
        bg: "var(--status-auto-routed-bg)",
        color: "var(--status-auto-routed)",
        border: "var(--status-auto-routed)",
      };
    case "abstained":
      return {
        label: "अधिकारी जाँच में • Under Officer Check",
        bg: "var(--urgency-3-bg)",
        color: "var(--urgency-3)",
        border: "var(--urgency-3)",
      };
    case "pending":
      return {
        label: "शुरुआती जाँच • Starting",
        bg: "var(--bg-elevated)",
        color: "var(--text-secondary)",
        border: "var(--border-strong)",
      };
    default:
      return {
        label: "काम जारी है • In Progress",
        bg: "var(--bg-surface)",
        color: "var(--accent-primary)",
        border: "var(--accent-primary)",
      };
  }
}

function computeCurrentStepIndex(
  detail: GrievanceDetail,
  verificationChoice: "yes" | "partially" | "no" | null
): number {
  if (detail.status === "closed") {
    return 13;
  }
  if (verificationChoice === "yes" || verificationChoice === "partially") {
    return 13;
  }
  if (detail.status === "pending" || detail.processing_stage === "processing") {
    return 1;
  }
  if (detail.status === "abstained") {
    return 4;
  }

  const createdMs = new Date(detail.created_at).getTime();
  const ageHours = Math.max(0, (Date.now() - createdMs) / 3_600_000);

  if (detail.status === "overridden") {
    if (ageHours >= 72) return 12;
    if (ageHours >= 24) return 10;
    return 5;
  }

  if (ageHours >= 60) return 12;
  if (ageHours >= 24) return 10;
  if (ageHours >= 2) return 5;
  return 3;
}

function StageGlyph({
  completed,
  active,
  index,
}: {
  completed: boolean;
  active: boolean;
  index: number;
}) {
  const color = completed || active ? "#FFFFFF" : "var(--text-muted)";
  const common = {
    width: 14,
    height: 14,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: color,
    strokeWidth: 2.2,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
  };

  if (completed || index === 13) {
    return (
      <svg {...common}>
        <polyline points="20 6 9 17 4 12" />
      </svg>
    );
  }
  if (index === 0 || index === 1) {
    return (
      <svg {...common}>
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
        <polyline points="14 2 14 8 20 8" />
      </svg>
    );
  }
  if (index === 3 || index === 9) {
    return (
      <svg {...common}>
        <circle cx="12" cy="8" r="4" />
        <path d="M4 20c2-4 14-4 16 0" />
      </svg>
    );
  }
  if (index === 10) {
    return (
      <svg {...common}>
        <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z" />
      </svg>
    );
  }
  return (
    <svg {...common}>
      <circle cx="12" cy="12" r="8" />
      <polyline points="12 8 12 12 14.5 13.5" />
    </svg>
  );
}

export function ComplaintJourneyTracker({
  grievanceId,
  initialDetail = null,
  mode = "modal",
  onClose,
  onUpdated,
}: ComplaintJourneyTrackerProps) {
  const [detail, setDetail] = useState<GrievanceDetail | null>(initialDetail);
  const [auditEntries, setAuditEntries] = useState<AuditLogEntry[]>([]);
  const [loading, setLoading] = useState<boolean>(!initialDetail);
  const [error, setError] = useState<string | null>(null);
  const [notification, setNotification] = useState<string | null>(null);
  const [lastSyncedAt, setLastSyncedAt] = useState<Date | null>(null);
  const [liveProgress, setLiveProgress] = useState<number>(70);
  const [activeMobileTab, setActiveMobileTab] = useState<"overview" | "journey">(
    "journey"
  );
  const [verificationNote, setVerificationNote] = useState<string>("");
  const [verifying, setVerifying] = useState<boolean>(false);
  const [verificationSelection, setVerificationSelection] = useState<
    "yes" | "partially" | "no" | null
  >(() => {
    try {
      const saved = localStorage.getItem(`sanket_verification_${grievanceId}`);
      if (saved === "yes" || saved === "partially" || saved === "no") {
        return saved;
      }
    } catch {
      // ignore storage errors
    }
    return null;
  });

  const prevSnapshotRef = useRef<{
    status: string;
    deptId: number | null;
    auditCount: number;
  } | null>(null);

  const onUpdatedRef = useRef(onUpdated);
  onUpdatedRef.current = onUpdated;

  const syncTracker = useCallback(
    async (silent = false) => {
      if (!silent) setLoading(true);
      try {
        const [fetchedDetail, fetchedAudit] = await Promise.all([
          fetchGrievanceById(grievanceId),
          fetchGrievanceAudit(grievanceId),
        ]);
        setDetail(fetchedDetail);
        setAuditEntries(fetchedAudit);
        setError(null);
        setLastSyncedAt(new Date());

        const prev = prevSnapshotRef.current;
        if (prev) {
          if (
            prev.status !== fetchedDetail.status ||
            prev.deptId !== fetchedDetail.department_id
          ) {
            setNotification(
              `नया अपडेट: आपकी शिकायत अब "${getFriendlyStatusLabel(fetchedDetail.status).label}" चरण में है।`
            );
            onUpdatedRef.current?.(fetchedDetail);
          } else if (fetchedAudit.length > prev.auditCount) {
            setNotification("नया अपडेट: शिकायत की स्थिति अभी अपडेट हुई है।");
          }
        } else {
          if (fetchedDetail.status === "abstained") {
            setNotification(
              "अधिकारी अभी आपकी शिकायत देख रहे हैं और सही विभाग तय कर रहे हैं।"
            );
          } else if (fetchedDetail.status === "closed") {
            setNotification("आपकी पुष्टि के बाद यह शिकायत सफलतापूर्वक बंद हो चुकी है।");
          } else if (fetchedDetail.department_name) {
            setNotification(
              `आपकी शिकायत ${fetchedDetail.department_name} को भेज दी गई है।`
            );
          }
        }

        prevSnapshotRef.current = {
          status: fetchedDetail.status,
          deptId: fetchedDetail.department_id,
          auditCount: fetchedAudit.length,
        };
      } catch (err) {
        if (!silent) {
          setError(
            err instanceof Error
              ? err.message
              : `शिकायत की जानकारी लोड नहीं हो सकी (#${grievanceId})।`
          );
        }
      } finally {
        if (!silent) setLoading(false);
      }
    },
    [grievanceId]
  );

  useEffect(() => {
    prevSnapshotRef.current = null;
    void syncTracker(Boolean(initialDetail));

    const timer = window.setInterval(() => {
      void syncTracker(true);
    }, POLL_INTERVAL_MS);

    return () => window.clearInterval(timer);
  }, [grievanceId, initialDetail, syncTracker]);

  useEffect(() => {
    if (mode !== "modal" || !onClose) return;
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [mode, onClose]);

  const currentStepIndex = useMemo(() => {
    if (!detail) return 0;
    return computeCurrentStepIndex(detail, verificationSelection);
  }, [detail, verificationSelection]);

  useEffect(() => {
    if (currentStepIndex === 10) {
      const interval = window.setInterval(() => {
        setLiveProgress((prev) => (prev >= 95 ? 70 : prev + 5));
      }, 4500);
      return () => window.clearInterval(interval);
    }
  }, [currentStepIndex]);

  const handleVerifyResolution = async (choice: "yes" | "partially" | "no") => {
    if (!detail || verifying) return;
    setVerifying(true);
    setError(null);
    try {
      const updated = await verifyGrievanceResolution(
        detail.id,
        choice,
        verificationNote
      );
      setVerificationSelection(choice);
      try {
        localStorage.setItem(`sanket_verification_${detail.id}`, choice);
      } catch {
        // ignore storage errors
      }
      setDetail(updated);
      onUpdatedRef.current?.(updated);
      const freshAudit = await fetchGrievanceAudit(detail.id);
      setAuditEntries(freshAudit);
      setNotification(
        choice === "no"
          ? "शिकायत दोबारा खोल दी गई है — टीम को फिर से जाँच के लिए भेज दिया गया है।"
          : "धन्यवाद! आपकी पुष्टि दर्ज कर ली गई है।"
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "आपकी राय सेव नहीं हो सकी। कृपया दोबारा कोशिश करें।"
      );
    } finally {
      setVerifying(false);
    }
  };

  const overallProgressPercent = Math.round(
    ((currentStepIndex + 1) / TOTAL_STAGES) * 100
  );

  const contactDetails = useMemo(
    () => (detail ? getUpOfficerDetails(detail) : null),
    [detail]
  );

  const auditByAction = useMemo(() => {
    const map = new Map<string, AuditLogEntry>();
    for (const entry of auditEntries) {
      map.set(entry.action, entry);
    }
    return map;
  }, [auditEntries]);

  const getStepTimestamp = (index: number) => {
    if (!detail || index > currentStepIndex) {
      return { text: "आगे होगा • Upcoming", timeStr: "", isEstimated: true };
    }

    const actionMap: Record<number, string[]> = {
      0: ["created"],
      1: ["pii_redacted", "created"],
      2: ["routed", "overridden", "canonicalised"],
      3: ["routed", "overridden"],
      4: ["abstained", "routed", "overridden"],
      12: ["citizen_verified_closed", "citizen_reopened"],
      13: ["citizen_verified_closed"],
    };

    const candidateActions = actionMap[index] ?? [];
    let matchedEntry: AuditLogEntry | undefined;
    for (const act of candidateActions) {
      const hit = auditByAction.get(act);
      if (hit) {
        matchedEntry = hit;
        break;
      }
    }

    const startMs = new Date(detail.created_at).getTime();
    const offsetsMs = [
      0,
      10 * 60_000,
      45 * 60_000,
      2 * 3_600_000,
      4 * 3_600_000,
      24 * 3_600_000,
      26 * 3_600_000,
      28 * 3_600_000,
      32 * 3_600_000,
      48 * 3_600_000,
      52 * 3_600_000,
      72 * 3_600_000,
      74 * 3_600_000,
      76 * 3_600_000,
    ];

    const rawTime = matchedEntry
      ? new Date(matchedEntry.created_at).getTime()
      : Math.min(startMs + offsetsMs[index], Date.now());
    const dateObj = new Date(rawTime);

    return {
      text: dateObj.toLocaleDateString("en-IN", {
        day: "numeric",
        month: "short",
      }),
      timeStr: dateObj.toLocaleTimeString("en-IN", {
        hour: "2-digit",
        minute: "2-digit",
      }),
      isEstimated: !matchedEntry && index === currentStepIndex && index < 12,
    };
  };

  const getEstCompletionText = () => {
    if (!detail) return "—";
    if (detail.status === "closed") return "काम पूरा हो चुका है";
    const startMs = new Date(detail.created_at).getTime();
    const slaDays =
      detail.sla_days ??
      (detail.urgency_score && detail.urgency_score >= 4 ? 2 : 5);
    const estDate = new Date(startMs + slaDays * 24 * 3_600_000);
    return estDate.toLocaleDateString("en-IN", {
      day: "numeric",
      month: "long",
      year: "numeric",
    });
  };

  const stages = useMemo(() => {
    if (!detail || !contactDetails) return [];
    const createdMs = new Date(detail.created_at).getTime();
    const inspectionDateStr = new Date(
      createdMs + 24 * 3_600_000
    ).toLocaleDateString("en-IN", {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
    const estRepairStr = new Date(
      createdMs + (detail.sla_days ?? 3) * 24 * 3_600_000
    ).toLocaleDateString("en-IN", { day: "numeric", month: "short" });

    return [
      {
        title: "शिकायत दर्ज हुई • Complaint Filed",
        description: "आपकी शिकायत सिस्टम में दर्ज हो गई है।",
        renderDetails: () => (
          <div
            style={{
              marginTop: 8,
              padding: "10px 12px",
              borderRadius: "var(--radius-sm)",
              backgroundColor: "var(--bg-canvas)",
              border: "1px solid var(--border-subtle)",
              fontSize: "0.8125rem",
              display: "grid",
              gap: 6,
            }}
          >
            <div style={{ color: "var(--text-primary)", fontWeight: 600 }}>
              जिला: {detail.district_name ?? "तय हो रहा है"}
              {detail.block_name ? ` • ${detail.block_name}` : ""}
            </div>
            <div style={{ color: "var(--text-secondary)", lineHeight: 1.5 }}>
              {detail.raw_text_redacted.slice(0, 160)}
              {detail.raw_text_redacted.length > 160 ? "…" : ""}
            </div>
          </div>
        ),
      },
      {
        title: "रसीद नंबर मिला • Ticket Received",
        description: "आपका शिकायत नंबर बन गया है और आपकी निजी जानकारी सुरक्षित रखी गई है।",
        renderDetails: () => (
          <div
            style={{
              marginTop: 6,
              fontSize: "0.8125rem",
              color: "var(--text-secondary)",
            }}
          >
            शिकायत नंबर:{" "}
            <strong
              style={{
                fontFamily: "var(--font-mono)",
                color: "var(--accent-primary)",
              }}
            >
              {detail.ticket_id}
            </strong>
          </div>
        ),
      },
      {
        title: "विभाग को भेजी गई • Sent to Department",
        description: "आपकी समस्या से जुड़े सही सरकारी विभाग को शिकायत भेज दी गई है।",
        renderDetails: () => (
          <div
            style={{
              marginTop: 6,
              fontSize: "0.8125rem",
              color: "var(--text-secondary)",
              display: "flex",
              gap: 8,
              alignItems: "center",
              flexWrap: "wrap",
            }}
          >
            <span>
              विभाग:{" "}
              <strong style={{ color: "var(--accent-primary)" }}>
                {contactDetails.dept}
              </strong>
            </span>
            {detail.duplicate_count && detail.duplicate_count > 1 && (
              <span
                style={{
                  fontSize: "0.75rem",
                  fontWeight: 600,
                  padding: "2px 10px",
                  borderRadius: "var(--radius-pill)",
                  backgroundColor: "var(--urgency-3-bg)",
                  color: "var(--urgency-3)",
                  border: "1px solid var(--urgency-3)",
                }}
              >
                इस इलाके से {detail.duplicate_count} मिलती-जुलती शिकायतें एक साथ जुड़ी हैं
              </span>
            )}
          </div>
        ),
      },
      {
        title: "अधिकारी तय हुए • Officer Assigned",
        description: "आपकी शिकायत देखने के लिए एक ज़िम्मेदार अधिकारी नियुक्त किए गए हैं।",
        renderDetails: () => (
          <div
            style={{
              marginTop: 8,
              padding: "10px 12px",
              borderRadius: "var(--radius-sm)",
              backgroundColor: "var(--bg-canvas)",
              border: "1px solid var(--border-subtle)",
              fontSize: "0.8125rem",
              display: "grid",
              gap: 3,
            }}
          >
            <strong style={{ color: "var(--text-primary)" }}>
              {contactDetails.officer}
            </strong>
            <span style={{ color: "var(--text-muted)" }}>
              {contactDetails.designation}
            </span>
            <span
              style={{
                fontFamily: "var(--font-mono)",
                color: "var(--status-auto-routed)",
                fontWeight: 600,
              }}
            >
              संपर्क / हेल्पलाइन: {contactDetails.contact}
            </span>
          </div>
        ),
      },
      {
        title: "जाँच चल रही है • Checking Details",
        description: "अधिकारी समस्या की गंभीरता और ज़रूरत की जाँच कर रहे हैं।",
        renderDetails: () => (
          <div
            style={{
              marginTop: 6,
              fontSize: "0.8125rem",
              color: "var(--text-secondary)",
              display: "grid",
              gap: 4,
            }}
          >
            <div>
              समस्या का प्रकार:{" "}
              <strong>{detail.category ?? "सामान्य जाँच"}</strong> • तय समय:{" "}
              <strong>{detail.sla_days ?? 3} दिन</strong>
            </div>
          </div>
        ),
      },
      {
        title: "मौके की जाँच तय • Site Visit Planned",
        description: "अधिकारी/टीम द्वारा जगह देखने की तारीख तय कर दी गई है।",
        renderDetails: () => (
          <div
            style={{
              marginTop: 6,
              fontSize: "0.8125rem",
              fontWeight: 600,
              color: "var(--urgency-3)",
            }}
          >
            संभावित जाँच तिथि: {inspectionDateStr} (सुबह 10:00 – दोपहर 12:30)
          </div>
        ),
      },
      {
        title: "टीम रास्ते में है • Team On The Way",
        description: "जाँच टीम आपके बताए स्थान के लिए निकल चुकी है।",
        renderDetails: () => (
          <div
            style={{
              marginTop: 6,
              display: "flex",
              alignItems: "center",
              gap: 8,
              fontSize: "0.8125rem",
              color: "var(--text-secondary)",
            }}
          >
            <span
              style={{
                width: 8,
                height: 8,
                borderRadius: "50%",
                backgroundColor: "var(--accent-primary)",
                display: "inline-block",
              }}
            />
            <span>
              टीम{" "}
              <strong style={{ color: "var(--accent-primary)" }}>
                {detail.district_name ?? "आपके क्षेत्र"}
              </strong>{" "}
              की ओर रवाना है
            </span>
          </div>
        ),
      },
      {
        title: "मौके की जाँच पूरी • Site Checked",
        description: "टीम ने जगह पर पहुँचकर स्थिति का जायज़ा ले लिया है।",
        renderDetails: () => (
          <div
            style={{
              marginTop: 6,
              fontSize: "0.8125rem",
              color: "var(--text-muted)",
            }}
          >
            जगह की स्थिति की पुष्टि हो चुकी है — अब मरम्मत/समाधान की तैयारी है।
          </div>
        ),
      },
      {
        title: "काम की मंज़ूरी मिली • Repair Approved",
        description: "समस्या ठीक करने की अनुमति और समय-सीमा पास हो गई है।",
        renderDetails: () => (
          <div
            style={{
              marginTop: 6,
              fontSize: "0.8125rem",
              color: "var(--text-secondary)",
            }}
          >
            अनुमानित समाधान तिथि:{" "}
            <strong style={{ color: "var(--status-auto-routed)" }}>
              {estRepairStr}
            </strong>
          </div>
        ),
      },
      {
        title: "काम करने वाली टीम तय • Work Team Assigned",
        description: "मौके पर काम करने वाली टीम को ज़िम्मेदारी दे दी गई है।",
        renderDetails: () => (
          <div
            style={{
              marginTop: 6,
              fontSize: "0.8125rem",
              color: "var(--text-secondary)",
            }}
          >
            टीम: <strong>{detail.district_name ?? "जिला"} फील्ड टीम</strong>
          </div>
        ),
      },
      {
        title: "काम शुरू हो गया • Work Started",
        description: "ज़मीन पर समस्या ठीक करने का काम चल रहा है।",
        renderDetails: () => {
          const pct = detail.status === "closed" ? 100 : liveProgress;
          return (
            <div style={{ marginTop: 8, display: "grid", gap: 6 }}>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  fontSize: "0.8125rem",
                }}
              >
                <span style={{ color: "var(--text-muted)" }}>
                  काम कितना पूरा हुआ:
                </span>
                <strong
                  style={{
                    fontFamily: "var(--font-mono)",
                    color: "var(--accent-primary)",
                  }}
                >
                  {pct}%
                </strong>
              </div>
              <div
                style={{
                  width: "100%",
                  height: 8,
                  borderRadius: "var(--radius-pill)",
                  backgroundColor: "var(--bg-canvas)",
                  border: "1px solid var(--border-subtle)",
                  overflow: "hidden",
                }}
              >
                <div
                  style={{
                    width: `${pct}%`,
                    height: "100%",
                    backgroundColor: "var(--accent-primary)",
                    transition: "width 0.6s ease",
                  }}
                />
              </div>
            </div>
          );
        },
      },
      {
        title: "काम पूरा हुआ • Work Done",
        description: "विभाग ने काम पूरा कर दिया है — अब आपकी हाँ/ना बाकी है।",
        renderDetails: () => (
          <div
            style={{
              marginTop: 6,
              fontSize: "0.8125rem",
              color: "var(--text-secondary)",
            }}
          >
            काम पूरा हो चुका है। कृपया नीचे अपना जवाब चुनें।
          </div>
        ),
      },
      {
        title: "आपकी पुष्टि • Your Confirmation",
        description: "जब तक आप हाँ नहीं कहेंगे, तब तक शिकायत बंद नहीं मानी जाएगी।",
        renderDetails: () => {
          if (currentStepIndex < 12) {
            return (
              <span
                style={{
                  display: "block",
                  marginTop: 6,
                  fontSize: "0.75rem",
                  color: "var(--text-muted)",
                }}
              >
                काम पूरा होने के बाद यहाँ आपका बटन खुलेगा।
              </span>
            );
          }

          return (
            <div
              style={{
                marginTop: 10,
                padding: 14,
                borderRadius: "var(--radius-sm)",
                backgroundColor: "var(--bg-canvas)",
                border: "1px solid var(--accent-primary)",
                display: "grid",
                gap: 10,
              }}
            >
              <div style={{ fontSize: "0.9375rem", fontWeight: 700 }}>
                क्या आपकी समस्या ठीक हो गई? (Has your issue been fixed?)
              </div>
              <input
                type="text"
                value={verificationNote}
                onChange={(e) => setVerificationNote(e.target.value)}
                disabled={verifying}
                placeholder="कोई टिप्पणी लिखनी हो तो यहाँ लिखें (ज़रूरी नहीं)..."
                style={{
                  width: "100%",
                  padding: "8px 12px",
                  borderRadius: "var(--radius-sm)",
                  border: "1px solid var(--border-strong)",
                  backgroundColor: "var(--bg-surface)",
                  color: "var(--text-primary)",
                  fontSize: "0.8125rem",
                }}
              />
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <Button
                  type="button"
                  size="sm"
                  variant={
                    verificationSelection === "yes" ? "primary" : "secondary"
                  }
                  disabled={verifying}
                  onClick={() => void handleVerifyResolution("yes")}
                >
                  ✓ हाँ, ठीक हो गई (Yes)
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant={
                    verificationSelection === "partially"
                      ? "primary"
                      : "secondary"
                  }
                  disabled={verifying}
                  onClick={() => void handleVerifyResolution("partially")}
                >
                  थोड़ी ठीक हुई (Partially)
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="destructive"
                  disabled={verifying}
                  onClick={() => void handleVerifyResolution("no")}
                >
                  ✕ नहीं हुई, फिर से खोलें (Reopen)
                </Button>
              </div>
            </div>
          );
        },
      },
      {
        title: "शिकायत बंद हुई • Case Closed",
        description: "आपकी पुष्टि के साथ शिकायत सफलतापूर्वक बंद कर दी गई है।",
        renderDetails: () => {
          if (currentStepIndex < 13) return null;
          const closedMs = new Date(detail.updated_at).getTime();
          const totalHours = Math.max(
            1,
            Math.round((closedMs - createdMs) / 3_600_000)
          );
          const days = Math.floor(totalHours / 24);
          const hours = totalHours % 24;
          return (
            <div
              style={{
                marginTop: 8,
                padding: 12,
                borderRadius: "var(--radius-sm)",
                backgroundColor: "var(--status-auto-routed-bg)",
                border: "1px solid var(--status-auto-routed)",
                fontSize: "0.8125rem",
                display: "grid",
                gap: 4,
              }}
            >
              <strong style={{ color: "var(--status-auto-routed)" }}>
                ✓ नागरिक पुष्टि पूर्ण • शिकायत बंद
              </strong>
              <span style={{ color: "var(--text-secondary)" }}>
                कुल समय लगा:{" "}
                <strong style={{ fontFamily: "var(--font-mono)" }}>
                  {days > 0 ? `${days} दिन ` : ""}
                  {hours} घंटे
                </strong>
              </span>
            </div>
          );
        },
      },
    ];
  }, [
    contactDetails,
    currentStepIndex,
    detail,
    liveProgress,
    verificationNote,
    verificationSelection,
    verifying,
  ]);

  const friendlyStatus = detail ? getFriendlyStatusLabel(detail.status) : null;

  const cardContent = (
    <div
      onClick={(e) => e.stopPropagation()}
      style={{
        width: "100%",
        maxWidth: mode === "modal" ? 960 : "100%",
        maxHeight: mode === "modal" ? "90vh" : undefined,
        overflow: mode === "modal" ? "hidden" : "visible",
        backgroundColor: "var(--bg-surface)",
        border: "1px solid var(--border-strong)",
        borderRadius: "var(--radius-md)",
        boxShadow:
          mode === "modal"
            ? "0 24px 60px rgba(23, 20, 21, 0.28)"
            : "var(--shadow-card)",
        display: "grid",
        gridTemplateRows: "auto 1fr",
      }}
    >
      {/* Top Bar */}
      <div
        style={{
          padding: "14px 20px",
          borderBottom: "1px solid var(--border-subtle)",
          backgroundColor: "var(--bg-canvas)",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 12,
          flexWrap: "wrap",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
          <span
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 6,
              fontSize: "0.75rem",
              fontWeight: 700,
              color: "var(--status-auto-routed)",
              padding: "3px 10px",
              borderRadius: "var(--radius-pill)",
              backgroundColor: "var(--status-auto-routed-bg)",
              border: "1px solid var(--status-auto-routed)",
            }}
          >
            <span
              style={{
                width: 7,
                height: 7,
                borderRadius: "50%",
                backgroundColor: "var(--status-auto-routed)",
              }}
            />
            Live Auto-Update
          </span>
          <span
            style={{
              fontFamily: "var(--font-serif)",
              fontSize: "1.1875rem",
              fontWeight: 700,
            }}
          >
            शिकायत की स्थिति • Complaint Tracker
          </span>
          {detail && (
            <span
              style={{
                fontFamily: "var(--font-mono)",
                fontSize: "0.8125rem",
                fontWeight: 600,
                color: "var(--accent-primary)",
                backgroundColor: "var(--bg-surface)",
                padding: "3px 9px",
                borderRadius: "var(--radius-pill)",
                border: "1px solid var(--border-subtle)",
              }}
            >
              {detail.ticket_id}
            </span>
          )}
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          {lastSyncedAt && (
            <span
              style={{
                fontSize: "0.75rem",
                color: "var(--text-muted)",
              }}
            >
              ताज़ा अपडेट:{" "}
              {lastSyncedAt.toLocaleTimeString("en-IN", {
                hour: "2-digit",
                minute: "2-digit",
              })}
            </span>
          )}
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => void syncTracker(false)}
          >
            Refresh
          </Button>
          {mode === "modal" && onClose && (
            <Button type="button" variant="secondary" size="sm" onClick={onClose}>
              बंद करें (Close)
            </Button>
          )}
        </div>
      </div>

      {/* Body */}
      {loading && !detail ? (
        <div style={{ padding: 20 }}>
          <LoadingSkeleton variant="card" lines={7} />
        </div>
      ) : error && !detail ? (
        <div style={{ padding: 20 }}>
          <ErrorBanner
            title="जानकारी लोड नहीं हो सकी"
            message={error}
            onRetry={() => void syncTracker(false)}
          />
        </div>
      ) : detail && friendlyStatus ? (
        <div
          style={{
            display: "grid",
            gridTemplateColumns:
              "repeat(auto-fit, minmax(min(300px, 100%), 1fr))",
            overflow: mode === "modal" ? "auto" : "visible",
          }}
        >
          {/* Mobile Tab Bar */}
          <div
            className="sanket-tracker-mobile-tabs"
            style={{
              gridColumn: "1 / -1",
              display: "flex",
              gap: 8,
              padding: "10px 16px",
              borderBottom: "1px solid var(--border-subtle)",
              backgroundColor: "var(--bg-canvas)",
            }}
          >
            <Button
              type="button"
              size="sm"
              variant={activeMobileTab === "overview" ? "primary" : "secondary"}
              onClick={() => setActiveMobileTab("overview")}
            >
              सारांश (Summary)
            </Button>
            <Button
              type="button"
              size="sm"
              variant={activeMobileTab === "journey" ? "primary" : "secondary"}
              onClick={() => setActiveMobileTab("journey")}
            >
              14 कदम (Steps)
            </Button>
          </div>

          {/* LEFT COLUMN: Simple Citizen-Friendly Summary */}
          <aside
            className={
              activeMobileTab === "overview"
                ? "sanket-tracker-col-active"
                : "sanket-tracker-col"
            }
            style={{
              padding: 20,
              borderRight: "1px solid var(--border-subtle)",
              backgroundColor: "var(--bg-canvas)",
              display: "grid",
              gap: 14,
              alignContent: "start",
            }}
          >
            {/* Big Clear Current Stage Card */}
            <div
              style={{
                padding: 16,
                borderRadius: "var(--radius-sm)",
                backgroundColor: "var(--bg-surface)",
                border: "1px solid var(--accent-primary)",
                display: "grid",
                gap: 10,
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
                <span
                  style={{
                    fontSize: "0.75rem",
                    fontWeight: 700,
                    padding: "3px 10px",
                    borderRadius: "var(--radius-pill)",
                    backgroundColor: friendlyStatus.bg,
                    color: friendlyStatus.color,
                    border: `1px solid ${friendlyStatus.border}`,
                  }}
                >
                  {friendlyStatus.label}
                </span>
                <strong
                  style={{
                    fontFamily: "var(--font-mono)",
                    fontSize: "1rem",
                    color: "var(--accent-primary)",
                  }}
                >
                  {overallProgressPercent}%
                </strong>
              </div>

              <div
                style={{
                  width: "100%",
                  height: 10,
                  borderRadius: "var(--radius-pill)",
                  backgroundColor: "var(--bg-canvas)",
                  border: "1px solid var(--border-subtle)",
                  overflow: "hidden",
                }}
              >
                <div
                  style={{
                    width: `${overallProgressPercent}%`,
                    height: "100%",
                    backgroundColor: "var(--accent-primary)",
                    transition: "width 0.5s ease",
                  }}
                />
              </div>

              <div style={{ fontSize: "0.875rem", lineHeight: 1.45 }}>
                <div style={{ color: "var(--text-muted)", fontSize: "0.75rem" }}>
                  अभी काम यहाँ पहुँचा है (कदम {currentStepIndex + 1} / {TOTAL_STAGES}):
                </div>
                <strong style={{ color: "var(--text-primary)" }}>
                  {stages[currentStepIndex]?.title}
                </strong>
              </div>
            </div>

            {/* Who & Where */}
            <div
              style={{
                padding: 14,
                borderRadius: "var(--radius-sm)",
                backgroundColor: "var(--bg-surface)",
                border: "1px solid var(--border-subtle)",
                display: "grid",
                gap: 8,
                fontSize: "0.8125rem",
              }}
            >
              <div style={{ fontWeight: 700, color: "var(--accent-primary)" }}>
                किसके पास है आपकी शिकायत?
              </div>
              <div>
                <span style={{ color: "var(--text-muted)" }}>विभाग: </span>
                <strong>{contactDetails?.dept}</strong>
              </div>
              <div>
                <span style={{ color: "var(--text-muted)" }}>अधिकारी: </span>
                <strong>{contactDetails?.officer}</strong>
              </div>
              <div>
                <span style={{ color: "var(--text-muted)" }}>संपर्क नंबर: </span>
                <strong style={{ fontFamily: "var(--font-mono)" }}>
                  {contactDetails?.contact}
                </strong>
              </div>
              <div>
                <span style={{ color: "var(--text-muted)" }}>जिला: </span>
                <strong>{detail.district_name ?? "तय हो रहा है"}</strong>
              </div>
              <div>
                <span style={{ color: "var(--text-muted)" }}>
                  पूरा होने की संभावित तिथि:{" "}
                </span>
                <strong>{getEstCompletionText()}</strong>
              </div>
            </div>

            {/* Plain-language reassurance */}
            <div
              style={{
                padding: 14,
                borderRadius: "var(--radius-sm)",
                backgroundColor: "var(--bg-surface)",
                border: "1px solid var(--border-subtle)",
                fontSize: "0.8125rem",
                color: "var(--text-secondary)",
                lineHeight: 1.55,
              }}
            >
              {detail.status === "pending"
                ? "आपकी शिकायत दर्ज हो चुकी है। कुछ ही सेकंड में सही विभाग तय हो जाएगा।"
                : detail.status === "abstained"
                  ? "अधिकारी आपकी शिकायत खुद पढ़कर सही विभाग में भेज रहे हैं।"
                  : detail.status === "closed"
                    ? "आपकी पुष्टि के साथ यह शिकायत पूरी तरह बंद हो चुकी है।"
                    : "आपकी शिकायत पर काम चल रहा है। हर नया बदलाव यहाँ अपने आप दिखेगा।"}
            </div>
          </aside>

          {/* RIGHT COLUMN: Clean 14-Step Timeline */}
          <section
            className={
              activeMobileTab === "journey"
                ? "sanket-tracker-col-active"
                : "sanket-tracker-col"
            }
            style={{
              padding: 20,
              display: "grid",
              gap: 14,
              alignContent: "start",
            }}
          >
            {error && (
              <ErrorBanner
                title="सूचना"
                message={error}
                dismissible
                onDismiss={() => setError(null)}
              />
            )}

            <AnimatePresence>
              {notification && (
                <motion.div
                  initial={{ opacity: 0, y: -10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -10 }}
                  style={{
                    padding: "10px 14px",
                    borderRadius: "var(--radius-sm)",
                    backgroundColor: "var(--status-auto-routed-bg)",
                    border: "1px solid var(--status-auto-routed)",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: 10,
                    fontSize: "0.8125rem",
                    fontWeight: 600,
                    color: "var(--text-primary)",
                  }}
                >
                  <span>{notification}</span>
                  <button
                    type="button"
                    onClick={() => setNotification(null)}
                    style={{
                      background: "transparent",
                      border: "none",
                      color: "var(--text-muted)",
                      cursor: "pointer",
                      fontWeight: 700,
                    }}
                  >
                    ✕
                  </button>
                </motion.div>
              )}
            </AnimatePresence>

            <div
              style={{
                position: "relative",
                paddingLeft: 30,
                borderLeft: "2px solid var(--border-strong)",
                display: "grid",
                gap: 10,
              }}
            >
              {stages.map((stage, idx) => {
                const isCompleted = idx < currentStepIndex;
                const isActive = idx === currentStepIndex;
                const isUpcoming = idx > currentStepIndex;
                const ts = getStepTimestamp(idx);

                const dotBg = isCompleted
                  ? "var(--status-auto-routed)"
                  : isActive
                    ? "var(--accent-primary)"
                    : "var(--bg-canvas)";
                const dotBorder = isCompleted
                  ? "var(--status-auto-routed)"
                  : isActive
                    ? "var(--accent-primary)"
                    : "var(--border-strong)";

                return (
                  <div
                    key={stage.title}
                    style={{
                      position: "relative",
                      opacity: isUpcoming ? 0.55 : 1,
                    }}
                  >
                    {/* Node Dot */}
                    <div
                      style={{
                        position: "absolute",
                        left: -43,
                        top: 10,
                        width: 24,
                        height: 24,
                        borderRadius: "50%",
                        backgroundColor: dotBg,
                        border: `2px solid ${dotBorder}`,
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        boxShadow: isActive
                          ? "0 0 0 4px rgba(110, 13, 37, 0.16)"
                          : undefined,
                      }}
                    >
                      <StageGlyph
                        completed={isCompleted}
                        active={isActive}
                        index={idx}
                      />
                    </div>

                    {/* Step Box */}
                    <div
                      style={{
                        padding: isActive ? "14px 16px" : "10px 14px",
                        borderRadius: "var(--radius-sm)",
                        backgroundColor: isActive
                          ? "var(--bg-canvas)"
                          : "var(--bg-surface)",
                        border: isActive
                          ? "2px solid var(--accent-primary)"
                          : "1px solid var(--border-subtle)",
                        display: "grid",
                        gap: 4,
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
                          <span
                            style={{
                              fontFamily: "var(--font-mono)",
                              fontSize: "0.75rem",
                              fontWeight: 700,
                              color: isCompleted
                                ? "var(--status-auto-routed)"
                                : isActive
                                  ? "var(--accent-primary)"
                                  : "var(--text-muted)",
                            }}
                          >
                            {idx + 1}.
                          </span>
                          <strong
                            style={{
                              fontSize: isActive ? "0.9375rem" : "0.875rem",
                              color: isActive
                                ? "var(--accent-primary)"
                                : "var(--text-primary)",
                            }}
                          >
                            {stage.title}
                          </strong>
                          {isActive && (
                            <span
                              style={{
                                fontSize: "0.6875rem",
                                fontWeight: 700,
                                padding: "2px 8px",
                                borderRadius: "var(--radius-pill)",
                                backgroundColor: "var(--accent-primary)",
                                color: "#FFFFFF",
                              }}
                            >
                              अभी यहाँ है
                            </span>
                          )}
                        </div>

                        <div
                          style={{
                            display: "flex",
                            alignItems: "center",
                            gap: 6,
                            fontSize: "0.75rem",
                            color: "var(--text-muted)",
                          }}
                        >
                          <span>{ts.text}</span>
                          {ts.timeStr && <span>• {ts.timeStr}</span>}
                        </div>
                      </div>

                      <p
                        style={{
                          margin: 0,
                          fontSize: "0.8125rem",
                          color: "var(--text-secondary)",
                          lineHeight: 1.45,
                        }}
                      >
                        {stage.description}
                      </p>

                      {!isUpcoming && stage.renderDetails()}
                    </div>
                  </div>
                );
              })}
            </div>
          </section>
        </div>
      ) : null}

      <style>{`
        .sanket-tracker-mobile-tabs { display: none !important; }
        @media (max-width: 720px) {
          .sanket-tracker-mobile-tabs { display: flex !important; }
          .sanket-tracker-col { display: none !important; }
          .sanket-tracker-col-active { display: grid !important; }
        }
      `}</style>
    </div>
  );

  if (mode === "inline") {
    return cardContent;
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="शिकायत की स्थिति • Complaint Tracker"
      onClick={onClose}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 1100,
        backgroundColor: "rgba(23, 20, 21, 0.56)",
        backdropFilter: "blur(4px)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 16,
      }}
    >
      {cardContent}
    </div>
  );
}
