import { useEffect, useState, type CSSProperties } from "react";
import { Link } from "react-router-dom";
import { ApiError, fetchPrivacyNotice, type PrivacyNotice } from "@/lib/api";
import { useLocale } from "@/lib/locale";

const card: CSSProperties = {
  backgroundColor: "var(--bg-surface)",
  border: "1px solid var(--border-subtle)",
  borderRadius: "var(--radius-md)",
  padding: 16,
  display: "grid",
  gap: 10,
};

const muted: CSSProperties = { fontSize: "0.8125rem", color: "var(--text-secondary)" };

/**
 * DPDP Act 2023 notice, itemised and bilingual: what SANKET keeps, why, for how long,
 * how it is protected, and how the citizen withdraws consent or deletes their number.
 * Served by the API so the text the citizen sees is the version the consent records.
 */
export default function PrivacyNoticePage() {
  const { t, locale } = useLocale();
  const [notice, setNotice] = useState<PrivacyNotice | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchPrivacyNotice()
      .then(setNotice)
      .catch((e: unknown) => setError(e instanceof ApiError ? e.message : "Could not load the notice"));
  }, []);

  if (error) {
    return <p role="alert">{error}</p>;
  }
  if (!notice) {
    return <p role="status" style={muted}>{t("लोड हो रहा है…", "Loading…")}</p>;
  }

  return (
    <div style={{ display: "grid", gap: 16, maxWidth: 860 }} data-testid="privacy-notice">
      <header style={{ display: "grid", gap: 4 }}>
        <h1 style={{ margin: 0, fontSize: "1.375rem" }}>{t("गोपनीयता सूचना", "Privacy notice")}</h1>
        <span style={muted}>
          {notice.law} · {notice.version} · {notice.data_fiduciary}
        </span>
      </header>

      {notice.items.map((item) => (
        <section key={item.data_en} style={card}>
          <h2 style={{ margin: 0, fontSize: "1rem" }}>
            {t(item.data_hi, item.data_en)}
          </h2>
          <Row label={t("किसलिए", "Why")} value={t(item.purpose_hi, item.purpose_en)} />
          <Row label={t("कब तक", "How long")} value={t(item.kept_hi, item.kept_en)} />
          <Row label={t("कैसे सुरक्षित", "How it is protected")} value={t(item.how_hi, item.how_en)} />
        </section>
      ))}

      <section style={card}>
        <h2 style={{ margin: 0, fontSize: "1rem" }}>{t("किसके साथ साझा", "Who else processes it")}</h2>
        <p style={{ ...muted, margin: 0 }} lang={locale === "hi" && !notice.processors_hi ? "en" : undefined}>
          {t(notice.processors_hi ?? notice.processors_en, notice.processors_en)}
        </p>
      </section>

      <section style={card}>
        <h2 style={{ margin: 0, fontSize: "1rem" }}>{t("आपके अधिकार", "Your rights")}</h2>
        <ul style={{ margin: 0, paddingLeft: 18, display: "grid", gap: 6 }}>
          {(locale === "hi" ? notice.rights_hi : notice.rights_en).map((right) => (
            <li key={right} style={{ fontSize: "0.875rem" }}>{right}</li>
          ))}
        </ul>
      </section>

      <p style={muted}>
        <Link to="/track">{t("अपनी शिकायत देखें या नंबर हटाएँ", "Track a complaint or delete your number")}</Link>
      </p>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div style={{ display: "grid", gap: 2 }}>
      <span style={{ fontSize: "0.6875rem", fontWeight: 700, color: "var(--text-muted)", textTransform: "uppercase" }}>
        {label}
      </span>
      <span style={{ fontSize: "0.875rem" }}>{value}</span>
    </div>
  );
}
