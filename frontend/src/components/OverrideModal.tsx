"use client";

import { useLocale } from "@/lib/locale";
import { useEffect, useState, type FormEvent } from "react";
import type { DepartmentOption, DistrictOption } from "@/lib/api";
import { Button } from "./Button";
import { ErrorBanner } from "./ErrorBanner";

const PRESET_REASONS = [
  "Wrong Department",
  "Multi-Department Split",
  "Wrong District/Block",
  "Insufficient Info",
  "Other",
] as const;

const REASON_HI: Record<(typeof PRESET_REASONS)[number], string> = {
  "Wrong Department": "गलत विभाग",
  "Multi-Department Split": "कई विभागों की शिकायत",
  "Wrong District/Block": "गलत ज़िला/ब्लॉक",
  "Insufficient Info": "जानकारी अधूरी",
  Other: "अन्य",
};

export interface OverrideModalProps {
  departments: DepartmentOption[];
  districts: DistrictOption[];
  currentDepartmentId: number | null;
  currentDistrictId: number | null;
  verifiedOfficer?: string | null;
  submitting?: boolean;
  onSubmit: (payload: {
    new_department_id: number;
    new_district_id?: number | null;
    reason: string;
    officer_id: string;
  }) => Promise<void>;
}

export function OverrideModal({
  departments,
  districts,
  currentDepartmentId,
  currentDistrictId,
  verifiedOfficer,
  submitting = false,
  onSubmit,
}: OverrideModalProps) {
  const { t } = useLocale();
  const [selectedDeptId, setSelectedDeptId] = useState<string>(
    currentDepartmentId !== null ? String(currentDepartmentId) : ""
  );
  const [selectedDistId, setSelectedDistId] = useState<string>(
    currentDistrictId !== null ? String(currentDistrictId) : ""
  );
  const [reasonCategory, setReasonCategory] = useState<string>("");
  const [customReason, setCustomReason] = useState<string>("");
  const [officerId, setOfficerId] = useState<string>("officer_1076_mvp");
  const [validationError, setValidationError] = useState<string | null>(null);

  useEffect(() => {
    setSelectedDeptId(
      currentDepartmentId !== null ? String(currentDepartmentId) : ""
    );
    setSelectedDistId(
      currentDistrictId !== null ? String(currentDistrictId) : ""
    );
    setReasonCategory("");
    setCustomReason("");
    setValidationError(null);
  }, [currentDepartmentId, currentDistrictId]);

  const combinedReason = (() => {
    const trimmedCustom = customReason.trim();
    if (!reasonCategory && !trimmedCustom) return "";
    if (reasonCategory && trimmedCustom) {
      return `${reasonCategory}: ${trimmedCustom}`;
    }
    return reasonCategory === "Other" ? trimmedCustom : reasonCategory || trimmedCustom;
  })();

  const isReasonValid =
    Boolean(reasonCategory) &&
    (reasonCategory !== "Other" || customReason.trim().length >= 5) &&
    combinedReason.trim().length >= 5;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setValidationError(null);

    if (!selectedDeptId) {
      setValidationError("Please select a target department.");
      return;
    }
    if (!reasonCategory) {
      setValidationError("Please select a mandatory override reason.");
      return;
    }
    if (reasonCategory === "Other" && customReason.trim().length < 5) {
      setValidationError(
        "When selecting 'Other', please provide at least 5 characters explaining the override."
      );
      return;
    }
    if (combinedReason.trim().length < 5) {
      setValidationError("Override reason must be at least 5 characters.");
      return;
    }

    await onSubmit({
      new_department_id: Number(selectedDeptId),
      new_district_id: selectedDistId ? Number(selectedDistId) : null,
      reason: combinedReason,
      officer_id: verifiedOfficer || officerId.trim() || "officer_1076_mvp",
    });
    setReasonCategory("");
    setCustomReason("");
  };

  return (
    <form
      onSubmit={(e) => void handleSubmit(e)}
      style={{
        backgroundColor: "var(--bg-elevated)",
        border: "1px solid var(--border-strong)",
        borderRadius: "var(--radius-md)",
        padding: 16,
        display: "grid",
        gap: 12,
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
        <h3 style={{ margin: 0, fontSize: "0.9375rem" }}>
          {t("विभाग बदलें", "Human Override & Re-Routing")}
        </h3>
        <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
          {t("बदलाव ऑडिट में जुड़ता है; पुराना AI रिकॉर्ड बना रहता है", "Appends to the audit log (the prior AI record is kept)")}
        </span>
      </div>

      {validationError && (
        <ErrorBanner
          title={t("जानकारी अधूरी है", "Override Validation")}
          message={validationError}
          dismissible
          onDismiss={() => setValidationError(null)}
        />
      )}

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))",
          gap: 12,
        }}
      >
        <div style={{ display: "grid", gap: 6 }}>
          <label
            htmlFor="override-department"
            style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}
          >
            {t("नया विभाग *", "Target Department *")}
          </label>
          <select
            id="override-department"
            value={selectedDeptId}
            onChange={(e) => setSelectedDeptId(e.target.value)}
            disabled={submitting}
            style={{
              backgroundColor: "var(--bg-canvas)",
              color: "var(--text-primary)",
              border: "1px solid var(--border-strong)",
              borderRadius: "var(--radius-sm)",
              padding: "8px 10px",
              fontSize: "0.875rem",
            }}
          >
            <option value="">{t("विभाग चुनें…", "Select department…")}</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} ({d.code})
              </option>
            ))}
          </select>
        </div>

        <div style={{ display: "grid", gap: 6 }}>
          <label
            htmlFor="override-district"
            style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}
          >
            District (optional update)
          </label>
          <select
            id="override-district"
            value={selectedDistId}
            onChange={(e) => setSelectedDistId(e.target.value)}
            disabled={submitting}
            style={{
              backgroundColor: "var(--bg-canvas)",
              color: "var(--text-primary)",
              border: "1px solid var(--border-strong)",
              borderRadius: "var(--radius-sm)",
              padding: "8px 10px",
              fontSize: "0.875rem",
            }}
          >
            <option value="">{t("जैसा है वैसा रखें", "Keep current / unassigned")}</option>
            {districts.map((dist) => (
              <option key={dist.id} value={dist.id}>
                {dist.name}
              </option>
            ))}
          </select>
        </div>

        <div style={{ display: "grid", gap: 6 }}>
          <label
            htmlFor="override-officer"
            style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}
          >
            {verifiedOfficer ? t("अधिकारी (कुंजी से सत्यापित)", "Officer (verified by key)") : t("अधिकारी आईडी", "Officer ID")}
          </label>
          <input
            id="override-officer"
            type="text"
            value={verifiedOfficer || officerId}
            readOnly={Boolean(verifiedOfficer)}
            onChange={(e) => setOfficerId(e.target.value)}
            disabled={submitting}
            style={{
              backgroundColor: "var(--bg-canvas)",
              color: "var(--text-primary)",
              border: "1px solid var(--border-strong)",
              borderRadius: "var(--radius-sm)",
              padding: "8px 10px",
              fontSize: "0.875rem",
              fontFamily: "var(--font-mono)",
            }}
          />
        </div>
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
          gap: 12,
        }}
      >
        <div style={{ display: "grid", gap: 6 }}>
          <label
            htmlFor="override-reason-select"
            style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}
          >
            {t("कारण *", "Mandatory Reason *")}
          </label>
          <select
            id="override-reason-select"
            value={reasonCategory}
            onChange={(e) => setReasonCategory(e.target.value)}
            disabled={submitting}
            style={{
              backgroundColor: "var(--bg-canvas)",
              color: "var(--text-primary)",
              border: "1px solid var(--border-strong)",
              borderRadius: "var(--radius-sm)",
              padding: "8px 10px",
              fontSize: "0.875rem",
            }}
          >
            <option value="">{t("कारण चुनें…", "Select a reason…")}</option>
            {PRESET_REASONS.map((reason) => (
              <option key={reason} value={reason}>
                {t(REASON_HI[reason], reason)}
              </option>
            ))}
          </select>
        </div>

        <div style={{ display: "grid", gap: 6 }}>
          <label
            htmlFor="override-reason-detail"
            style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}
          >
            {t("टिप्पणी", "Officer Note")} {reasonCategory === "Other" ? "*" : t("(वैकल्पिक)", "(optional detail)")}
          </label>
          <input
            id="override-reason-detail"
            type="text"
            value={customReason}
            onChange={(e) => setCustomReason(e.target.value)}
            disabled={submitting}
            placeholder={t("विभाग या ज़िला क्यों बदला जा रहा है…", "Explain why the department or district is being reassigned…")}
            style={{
              backgroundColor: "var(--bg-canvas)",
              color: "var(--text-primary)",
              border: "1px solid var(--border-strong)",
              borderRadius: "var(--radius-sm)",
              padding: "8px 10px",
              fontSize: "0.875rem",
            }}
          />
        </div>
      </div>

      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 12,
          flexWrap: "wrap",
        }}
      >
        <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
          {t("नियम: शिकायत अपने आप बंद नहीं होती; केवल नागरिक की पुष्टि से बंद होती है।", "Policy: grievances never close automatically; only the citizen’s confirmation closes them.")}
        </span>
        <Button
          type="submit"
          variant="primary"
          size="sm"
          loading={submitting}
          disabled={!selectedDeptId || !isReasonValid || submitting}
        >
          {t("बदलाव सहेजें (ऑडिट में दर्ज)", "Save Override (Logs to Audit Trail)")}
        </Button>
      </div>
    </form>
  );
}
