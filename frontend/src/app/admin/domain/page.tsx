"use client";
import { useLocale } from "@/lib/locale";


import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Button,
  EmptyState,
  ErrorBanner,
  LoadingSkeleton,
} from "@/components";
import {
  activateDomainConfig,
  createDomainConfig,
  fetchDomainConfigs,
  type DomainConfigSummary,
} from "@/lib/api";

export default function DomainAdminPage() {
  const { t } = useLocale();
  const [configs, setConfigs] = useState<DomainConfigSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [switchingId, setSwitchingId] = useState<number | null>(null);
  const [confirmTarget, setConfirmTarget] =
    useState<DomainConfigSummary | null>(null);
  const [yamlDraft, setYamlDraft] = useState("");
  const [uploading, setUploading] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const loadConfigs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await fetchDomainConfigs();
      setConfigs(list);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to load domain configurations."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadConfigs();
  }, [loadConfigs]);

  const activeConfig = configs.find((c) => c.is_active) ?? null;

  const handleConfirmActivate = async () => {
    if (!confirmTarget) return;
    setSwitchingId(confirmTarget.id);
    setError(null);
    setSuccessMsg(null);
    try {
      const activated = await activateDomainConfig(confirmTarget.id);
      setConfirmTarget(null);
      setSuccessMsg(
        `Switched active domain to '${activated.domain_name}' (${activated.display_name}) with zero restart. Pre-switch grievances retain their original labels.`
      );
      await loadConfigs();
      window.dispatchEvent(new CustomEvent("sanket:domain-switched"));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to activate domain."
      );
    } finally {
      setSwitchingId(null);
    }
  };

  const handleUploadYaml = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccessMsg(null);
    if (!yamlDraft.trim()) {
      setError("Please paste YAML configuration content before uploading.");
      return;
    }
    setUploading(true);
    try {
      const created = await createDomainConfig(yamlDraft);
      setYamlDraft("");
      setSuccessMsg(
        `Validated and saved domain '${created.domain_name}' (inactive). Click Activate when ready to switch.`
      );
      await loadConfigs();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "YAML validation failed."
      );
    } finally {
      setUploading(false);
    }
  };

  return (
    <div style={{ display: "grid", gap: 20, maxWidth: 960 }}>
      <header>
        <div
          style={{
            fontSize: "0.75rem",
            color: "var(--text-muted)",
            textTransform: "uppercase",
            letterSpacing: "0.05em",
          }}
        >{t("आंतरिक प्रशासन", "Internal Operations Administration")}</div>
        <h1 style={{ margin: "4px 0 0", fontSize: "1.375rem" }}>{t("शिकायत वर्गीकरण की सेटिंग", "Zero-Code YAML Domain Adapter")}</h1>
        <p
          style={{
            margin: "4px 0 0",
            fontSize: "0.875rem",
            color: "var(--text-muted)",
          }}
        >
          Switch SANKET&apos;s active department taxonomy, categories, SLA
          priors, and abstention thresholds at runtime with zero code deploy.
          Historical tickets remain permanently anchored to their original
          domain.
        </p>
      </header>

      {error && (
        <ErrorBanner
          title={t("वर्गीकरण सेटिंग में समस्या", "Domain Adapter Error")}
          message={error}
          dismissible
          onDismiss={() => setError(null)}
        />
      )}

      {successMsg && (
        <div
          role="status"
          style={{
            padding: "12px 16px",
            borderRadius: "var(--radius-md)",
            backgroundColor: "var(--status-auto-routed-bg)",
            border: "1px solid var(--status-auto-routed)",
            color: "var(--status-auto-routed)",
            fontSize: "0.875rem",
            fontWeight: 600,
          }}
        >
          {successMsg}
        </div>
      )}

      {/* Confirmation Gate */}
      {confirmTarget && (
        <section
          role="dialog"
          aria-label={t("सेटिंग बदलने की पुष्टि", "Confirm Domain Switch")}
          style={{
            padding: 18,
            borderRadius: "var(--radius-md)",
            backgroundColor: "var(--urgency-3-bg)",
            border: "1px solid var(--urgency-3)",
            display: "grid",
            gap: 12,
          }}
        >
          <div style={{ fontWeight: 700, fontSize: "1rem" }}>{t("लागू सेटिंग बदलें →", "Confirm Live Domain Switch →")}{confirmTarget.domain_name}
          </div>
          <p style={{ margin: 0, fontSize: "0.875rem" }}>
            Activating <strong>{confirmTarget.display_name}</strong> will
            immediately route all new submissions against its{" "}
            {confirmTarget.departments.length} departments (threshold{" "}
            {Math.round(confirmTarget.abstention_threshold * 100)}%). Existing
            tickets from prior domains will NOT be relabeled.
          </p>
          <div style={{ display: "flex", gap: 10 }}>
            <Button
              variant="primary"
              size="sm"
              loading={switchingId === confirmTarget.id}
              onClick={() => void handleConfirmActivate()}
            >{t("पुष्टि कर लागू करें", "Confirm & Switch Now")}</Button>
            <Button
              variant="secondary"
              size="sm"
              disabled={switchingId !== null}
              onClick={() => setConfirmTarget(null)}
            >{t("रद्द करें", "Cancel")}</Button>
          </div>
        </section>
      )}

      {loading && <LoadingSkeleton variant="card" lines={5} />}

      {!loading && configs.length === 0 && (
        <EmptyState
          title={t("कोई वर्गीकरण सेटिंग नहीं मिली", "No domain configurations found")}
          description={t("सेटिंग जोड़ने के लिए नीचे मान्य YAML फ़ाइल अपलोड करें।", "Upload a valid domain YAML below to configure SANKET.")}
        />
      )}

      {!loading && activeConfig && (
        <div
          style={{
            padding: 16,
            borderRadius: "var(--radius-md)",
            backgroundColor: "var(--bg-surface)",
            border: "1px solid var(--accent-primary)",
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
                color: "var(--accent-primary)",
                fontWeight: 700,
                textTransform: "uppercase",
              }}
            >{t("लागू वर्गीकरण सेटिंग", "Currently Active Domain")}</div>
            <div style={{ fontSize: "1.125rem", fontWeight: 700, marginTop: 2 }}>
              {activeConfig.display_name}{" "}
              <span
                style={{
                  fontFamily: "var(--font-mono)",
                  fontSize: "0.875rem",
                  color: "var(--text-muted)",
                }}
              >
                ({activeConfig.domain_name})
              </span>
            </div>
          </div>
          <div
            style={{
              fontFamily: "var(--font-mono)",
              fontSize: "0.8125rem",
              color: "var(--text-secondary)",
            }}
          >{t("मानव समीक्षा की सीमा", "Abstention Threshold:")}{" "}
            {Math.round(activeConfig.abstention_threshold * 100)}% |{" "}
            {activeConfig.departments.length}{t("विभाग", "Departments")}</div>
        </div>
      )}

      {!loading && configs.length > 0 && (
        <div style={{ display: "grid", gap: 14 }}>
          {configs.map((cfg) => (
            <section
              key={cfg.id}
              style={{
                backgroundColor: "var(--bg-surface)",
                border: cfg.is_active
                  ? "1px solid var(--status-auto-routed)"
                  : "1px solid var(--border-subtle)",
                borderRadius: "var(--radius-md)",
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
                  gap: 10,
                }}
              >
                <div>
                  <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                    <h2 style={{ margin: 0, fontSize: "1.0625rem" }}>
                      {cfg.display_name}
                    </h2>
                    <span
                      style={{
                        fontFamily: "var(--font-mono)",
                        fontSize: "0.75rem",
                        padding: "2px 8px",
                        borderRadius: "var(--radius-pill)",
                        backgroundColor: cfg.is_active
                          ? "var(--status-auto-routed-bg)"
                          : "var(--bg-elevated)",
                        color: cfg.is_active
                          ? "var(--status-auto-routed)"
                          : "var(--text-muted)",
                        border: "1px solid var(--border-strong)",
                      }}
                    >
                      {cfg.is_active ? "ACTIVE" : "INACTIVE"}
                    </span>
                  </div>
                  <div
                    style={{
                      fontSize: "0.75rem",
                      fontFamily: "var(--font-mono)",
                      color: "var(--text-muted)",
                      marginTop: 4,
                    }}
                  >
                    domain_name={cfg.domain_name} | threshold=
                    {cfg.abstention_threshold}
                  </div>
                </div>

                {!cfg.is_active && (
                  <Button
                    variant="primary"
                    size="sm"
                    disabled={switchingId !== null}
                    onClick={() => setConfirmTarget(cfg)}
                  >{t("सेटिंग लागू करें", "Activate Domain")}</Button>
                )}
              </div>

              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
                  gap: 10,
                }}
              >
                {cfg.departments.map((dept) => (
                  <div
                    key={dept.code}
                    style={{
                      padding: 10,
                      borderRadius: "var(--radius-sm)",
                      backgroundColor: "var(--bg-canvas)",
                      border: "1px solid var(--border-subtle)",
                      fontSize: "0.8125rem",
                    }}
                  >
                    <div style={{ fontWeight: 600 }}>{dept.name}</div>
                    <div
                      style={{
                        fontFamily: "var(--font-mono)",
                        fontSize: "0.75rem",
                        color: "var(--accent-primary)",
                      }}
                    >
                      {dept.code} (SLA {dept.default_sla_days}d)
                    </div>
                    <div
                      style={{
                        fontSize: "0.75rem",
                        color: "var(--text-muted)",
                        marginTop: 4,
                      }}
                    >
                      {dept.categories.join(" • ")}
                    </div>
                  </div>
                ))}
              </div>
            </section>
          ))}
        </div>
      )}

      {/* Upload New YAML Config */}
      <form
        onSubmit={(e) => void handleUploadYaml(e)}
        style={{
          backgroundColor: "var(--bg-surface)",
          border: "1px solid var(--border-subtle)",
          borderRadius: "var(--radius-md)",
          padding: 18,
          display: "grid",
          gap: 12,
        }}
      >
        <h2 style={{ margin: 0, fontSize: "1rem" }}>{t("नई सेटिंग की YAML फ़ाइल जोड़ें", "Register New Domain YAML (Validated Before Storage)")}</h2>
        <textarea
          aria-label="Domain YAML"
          rows={6}
          value={yamlDraft}
          onChange={(e) => setYamlDraft(e.target.value)}
          disabled={uploading}
          placeholder="Paste valid SANKET domain YAML (domain_name, display_name, abstention_threshold, departments)..."
          style={{
            width: "100%",
            backgroundColor: "var(--bg-canvas)",
            color: "var(--text-primary)",
            border: "1px solid var(--border-strong)",
            borderRadius: "var(--radius-sm)",
            padding: 12,
            fontFamily: "var(--font-mono)",
            fontSize: "0.8125rem",
          }}
        />
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            gap: 10,
            flexWrap: "wrap",
          }}
        >
          <label
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 8,
              padding: "7px 12px",
              borderRadius: "var(--radius-sm)",
              backgroundColor: "var(--bg-canvas)",
              border: "1px solid var(--border-strong)",
              fontSize: "0.8125rem",
              color: "var(--text-secondary)",
              cursor: uploading ? "not-allowed" : "pointer",
            }}
          >
            <span>{t("YAML फ़ाइल अपलोड करें", "Upload .yaml / .yml File")}</span>
            <input
              type="file"
              accept=".yaml,.yml,text/yaml,application/x-yaml"
              disabled={uploading}
              style={{ display: "none" }}
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) {
                  void file.text().then((content) => setYamlDraft(content));
                }
                e.target.value = "";
              }}
            />
          </label>
          <Button type="submit" variant="secondary" size="sm" loading={uploading}>{t("YAML जाँचकर सहेजें", "Validate & Save YAML")}</Button>
        </div>
      </form>
    </div>
  );
}
