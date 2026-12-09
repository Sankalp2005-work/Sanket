import { Link } from "react-router-dom";
import { useLocale } from "@/lib/locale";

export default function DemoToolsPage() {
  const { t } = useLocale();
  const links = [
    ["/demo/whatsapp", t("व्हाट्सऐप अभ्यास", "WhatsApp simulator")],
    ["/demo/phone", t("फ़ोन अभ्यास", "Phone simulator")],
    ["/poster", t("शिकायत का क्यूआर पोस्टर", "Filing QR poster")],
    ["/future", t("सारी सुविधाएँ और आगे की योजना", "All features and future plans")],
  ];
  return (
    <div className="sanket-journey">
      <header className="sanket-journey-heading">
        <h1>{t("प्रदर्शन उपकरण", "Demo tools")}</h1>
        <p>{t("व्हाट्सऐप और फ़ोन की प्रक्रिया काल्पनिक शिकायतों से जाँचें।",
              "Try the WhatsApp and phone workflows using synthetic complaints.")}</p>
      </header>
      <div className="citizen-help-grid workspace-tool-grid">
        {links.map(([href, label]) => <Link key={href} to={href}>{label} <span aria-hidden="true">↗</span></Link>)}
      </div>
    </div>
  );
}
