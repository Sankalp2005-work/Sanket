import { Link } from "react-router-dom";
import { useLocale } from "@/lib/locale";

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
      <Link className="workspace-text-link" to="/dashboard">{t("अधिकारी शिकायत सूची पर जाएँ", "Go to the officer queue")}</Link>
    </div>
  );
}
