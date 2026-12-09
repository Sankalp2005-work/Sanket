import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, fetchDemoDataStatus, loadDemoData, type DemoDataStatus } from "@/lib/api";
import { useLocale } from "@/lib/locale";

/** Demo servers: fill a fresh database with the synthetic dataset, without a shell on the host. */
function DemoDataCard() {
  const { t } = useLocale();
  const [status, setStatus] = useState<DemoDataStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const refresh = useCallback(() => {
    fetchDemoDataStatus().then((s) => { setStatus(s); setError(null); })
      .catch((err) => setError(err instanceof ApiError ? err.message : t("स्थिति नहीं मिली।", "Could not read the status.")));
  }, [t]);
  useEffect(refresh, [refresh]);
  useEffect(() => {
    if (status?.state !== "running") return;
    const id = window.setInterval(refresh, 4000);
    return () => window.clearInterval(id);
  }, [status?.state, refresh]);
  if (!status || !status.available) return null;
  const load = async () => {
    if (!window.confirm(t(
      "इससे अभी की सारी शिकायतें हटकर 1,500 काल्पनिक डेमो शिकायतें आ जाएँगी। आगे बढ़ें?",
      "This replaces the current complaints with 1,500 synthetic demo complaints. Continue?",
    ))) return;
    try {
      setStatus(await loadDemoData());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("डेटा लोड नहीं हुआ।", "Could not load the data."));
    }
  };
  return (
    <section className="demo-data-card" aria-labelledby="demo-data-title" data-testid="demo-data-card">
      <div>
        <h2 id="demo-data-title">{t("डेमो डेटा", "Demo data")}</h2>
        <p>
          {t(`अभी ${status.complaints} शिकायतें हैं। नया सर्वर खाली शुरू होता है; मानचित्र, सारांश और मूल्यांकन दिखाने के लिए 75 ज़िलों की 1,500 काल्पनिक शिकायतें और मूल्यांकन लोड करें।`,
            `${status.complaints} complaints now. A new server starts empty; load 1,500 synthetic complaints across 75 districts, plus the evaluation run, to show the map, briefing and evaluation.`)}
        </p>
        {status.state === "running" && <p role="status">⏳ {t("लोड हो रहा है… लगभग एक मिनट।", "Loading… about a minute.")}</p>}
        {status.state === "done" && <p role="status">✅ {t("डेमो डेटा लोड हो गया।", "Demo data loaded.")} {status.summary ? `(${status.summary.grievances ?? ""})` : ""}</p>}
        {status.state === "failed" && <p role="alert">⚠️ {status.error}</p>}
        {!status.can_load && status.state !== "running" && status.reason && (
          <p className="demo-data-note">
            {!status.available
              ? t("यह केवल डेमो सर्वर पर चलता है।", "Available on demo servers only.")
              : t("डेटाबेस में पहले से शिकायतें हैं; डेमो डेटा केवल लगभग खाली डेटाबेस में लोड होता है।",
                  "The database already has complaints; demo data loads only into a near-empty database.")}
          </p>
        )}
        {error && <p role="alert">{error}</p>}
      </div>
      <button type="button" className="demo-data-button" onClick={() => void load()} disabled={!status.can_load}>
        {status.state === "running" ? t("लोड हो रहा है…", "Loading…") : t("डेमो डेटा लोड करें", "Load demo data")}
      </button>
    </section>
  );
}

export default function AdministrationPage() {
  const { t } = useLocale();
  const tools = [
    ["/admin/domain", t("शिकायत वर्गीकरण", "Routing configuration"),
      t("विभाग, श्रेणियाँ और शिकायत भेजने के नियम देखें या बदलें।", "Review and manage department categories and routing rules.")],
    ["/eval", t("मॉडल मूल्यांकन", "Model evaluation"),
      t("मॉडल की सटीकता, मानव समीक्षा और आपात संकेतों के परीक्षण देखें।", "Review routing accuracy, human review, and emergency detection tests.")],
    ["/demo", t("प्रदर्शन उपकरण", "Demo tools"),
      t("व्हाट्सऐप और फ़ोन के अभ्यास उपकरण तथा शिकायत के क्यूआर पोस्टर खोलें।", "Open WhatsApp and phone simulators and filing QR posters.")],
  ];
  return (
    <div className="sanket-journey">
      <header className="sanket-journey-heading">
        <h1>{t("प्रशासन", "Administration")}</h1>
        <p>{t("शिकायत भेजने की व्यवस्था, मॉडल की गुणवत्ता और प्रदर्शन उपकरण।",
              "Manage routing, review model quality, and find demo tools.")}</p>
      </header>
      <div className="citizen-help-grid workspace-tool-grid">
        {tools.map(([href, title, description]) => (
          <Link key={href} to={href}>
            <span><strong>{title}</strong><small>{description}</small></span>
            <span aria-hidden="true">↗</span>
          </Link>
        ))}
      </div>
      <DemoDataCard />
      <Link className="workspace-text-link" to="/dashboard">{t("अधिकारी शिकायत सूची पर जाएँ", "Go to the officer queue")}</Link>
    </div>
  );
}
