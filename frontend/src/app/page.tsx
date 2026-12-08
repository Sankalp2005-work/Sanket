import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Icon, type IconName } from "@/components/Icon";
import { useLocale } from "@/lib/locale";
import { ComplaintJourney } from "./ComplaintJourney";
import { HomeWalkthroughs } from "./HomeWalkthroughs";
import "./desk-home.css";

const SERVICES: [string, IconName, string, string, string, string, string, string][] = [
  ["water", "droplet", "पेयजल", "Water supply", "नल में पानी नहीं, खराब हैंडपंप", "Dry taps, broken hand pumps", "#dcebee", "#26647b"],
  ["power", "zap", "बिजली", "Electricity", "बिजली कटौती, खराब ट्रांसफॉर्मर", "Outages, faulty transformers", "#f7e7c5", "#946017"],
  ["road", "road", "सड़कें", "Roads", "गड्ढे, टूटी हुई सड़कें", "Potholes, damaged roads", "#e4e8f0", "#556785"],
  ["drain", "trash", "साफ़-सफ़ाई", "Sanitation", "बंद नालियाँ, कूड़ा न उठना", "Blocked drains, missed collections", "#e4ead8", "#4d663d"],
  ["streetlight", "lightbulb", "स्ट्रीट लाइट", "Street lighting", "खराब लाइटें, अँधेरी गलियाँ", "Broken lamps, unlit streets", "#f7e7c5", "#946017"],
  ["health", "health", "स्वास्थ्य", "Healthcare", "दवाओं की कमी, कर्मचारी उपलब्ध नहीं", "Missing medicines, staff shortages", "#f2dfd9", "#9f513c"],
  ["school", "school", "शिक्षा", "Education", "स्कूल सुविधाएँ, मध्याह्न भोजन", "School facilities, midday meals", "#e4e8f0", "#556785"],
  ["pension", "wallet", "पेंशन", "Pensions", "भुगतान में देरी या पेंशन न मिलना", "Delayed or missing payments", "#dcebee", "#26647b"],
  ["land", "document", "भूमि अभिलेख", "Land records", "गलत प्रविष्टि, लंबित नामांतरण", "Incorrect entries, pending changes", "#f1e5d1", "#78603a"],
  ["housing", "home", "आवास और मनरेगा", "Housing & MGNREGA", "आवास की किस्त, बकाया मज़दूरी", "Housing instalments, unpaid wages", "#e4ead8", "#4d663d"],
  ["", "help", "अन्य समस्या", "Something else", "किसी और सार्वजनिक सेवा की समस्या", "Describe another public-service issue", "#eee1da", "#92533d"],
];

const FEATURED_SERVICES = SERVICES.slice(0, 4);

function filingLink(template: string) {
  return template ? `/intake?template=${template}` : "/intake";
}

export default function HomePage() {
  const { t } = useLocale();
  const { hash } = useLocation();
  const navigate = useNavigate();
  const [ticket, setTicket] = useState("");
  const [missingTicket, setMissingTicket] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [cardsRevealed, setCardsRevealed] = useState(false);
  const ticketInput = useRef<HTMLInputElement>(null);
  const postcards = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!postcards.current || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.intersectionRatio < 0.2) return;
      setCardsRevealed(true);
      observer.disconnect();
    }, { threshold: 0.2 });
    observer.observe(postcards.current);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!hash) return;
    const target = document.getElementById(hash.slice(1));
    if (!target) return;
    const scroll = requestAnimationFrame(() => {
      target.focus({ preventScroll: true });
      target.scrollIntoView({ block: "start" });
    });
    return () => cancelAnimationFrame(scroll);
  }, [hash]);

  function track(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const number = ticket.trim().toUpperCase();
    if (!number) {
      setMissingTicket(true);
      ticketInput.current?.focus();
      return;
    }
    navigate(`/track/${encodeURIComponent(number)}`);
  }

  return (
    <div className="desk-home">
      <section className="hero" aria-labelledby="hero-title">
        <div className="wrap hero-grid">
          <div className="intro">
            <div className="eyebrow"><span className="dash" />{t("जन शिकायत सहायता", "Public grievance desk")}</div>
            <h1 id="hero-title">
              {t("आपकी शिकायत", "Tell us what")}<br />
              <em>{t("क्या है", "needs fixing")}</em><span className="end-dot">{t("?", ".")}</span>
            </h1>
            <p className="intro-copy">{t("उत्तर प्रदेश में पानी, सड़क या किसी भी सार्वजनिक सेवा की समस्या बताएँ। अपनी शिकायत की प्रगति देखें और समाधान की पुष्टि करें।", "Report a problem with water, roads or any public service in Uttar Pradesh. Follow its progress and confirm the fix.")}</p>
            <div className="hero-actions">
              <Link className="button primary" to="/intake" data-testid="home-file"><Icon name="pen" />{t("शिकायत दर्ज करें", "File a complaint")}</Link>
              <Link className="guide-link" to="#journey"><Icon name="book" />{t("कैसे काम करता है", "How it works")}</Link>
            </div>
          </div>
          <figure className="hero-art">
            <img src="/desk/lucknow.jpg" srcSet="/desk/lucknow-768.webp 768w, /desk/lucknow-1280.webp 1280w"
              sizes="(max-width: 640px) 91vw, (max-width: 1440px) 45vw, 650px" width={1536} height={1024} fetchPriority="high"
              alt={t("लखनऊ के रूमी दरवाज़े का चित्र", "Illustration of Lucknow’s Rumi Darwaza beside the river")} />
            <figcaption><Icon name="pin" />{t("लखनऊ, उत्तर प्रदेश", "Lucknow, Uttar Pradesh")}</figcaption>
          </figure>
        </div>
      </section>

      <section id="services" className="wrap desk-service-panel" tabIndex={-1} aria-labelledby="services-title">
        <div className="desk-service-heading">
          <div className="eyebrow"><span className="dash" />{t("शिकायत शुरू करें", "Start a complaint")}</div>
          <h2 id="services-title">{t("समस्या किससे जुड़ी है?", "What needs attention?")}</h2>
          <p>{t("अपनी समस्या चुनें। हम ज़रूरी जानकारी भरने में मदद करेंगे।", "Choose a service and we’ll help you describe the problem.")}</p>
        </div>
        <div className="desk-postcards" ref={postcards} data-revealed={cardsRevealed}>
          {FEATURED_SERVICES.map(([id, icon, hi, en, , , tint, color]) => (
            <Link key={id} className="desk-postcard" to={filingLink(id)}>
              <span className="desk-postcard-art">
                <img src={`/desk/service-${id}.webp`} width={700} height={467} alt="" decoding="async" />
              </span>
              <span className="desk-postcard-label">
                <span className="desk-service-icon" style={{ backgroundColor: tint, color }}><Icon name={icon} /></span>
                <span>{t(hi, en)}</span>
              </span>
            </Link>
          ))}
        </div>
        <button className="desk-more-services" type="button" aria-expanded={expanded} aria-controls="service-grid" onClick={() => setExpanded(!expanded)}>
          {expanded ? t("अन्य सेवाएँ छिपाएँ", "Hide other services") : t("और सेवाएँ देखें", "More services")}
          <span aria-hidden="true">{expanded ? "−" : "+"}</span>
        </button>
        <ul className="desk-service-extra" id="service-grid" hidden={!expanded}>
          {SERVICES.slice(FEATURED_SERVICES.length).map(([id, icon, hi, en, hintHi, hintEn, tint, color]) => <li key={en}>
            <Link to={filingLink(id)}>
              <span className="desk-service-icon" style={{ backgroundColor: tint, color }}><Icon name={icon} /></span>
              <span><strong>{t(hi, en)}</strong><small>{t(hintHi, hintEn)}</small></span>
            </Link>
          </li>)}
        </ul>
      </section>

      <section id="track" className="track wrap" tabIndex={-1} aria-labelledby="track-title">
        <div className="track-info">
          <span className="ticket-icon"><Icon name="ticket" /></span>
          <div><h2 id="track-title">{t("शिकायत की स्थिति देखें", "Track a complaint")}</h2><p>{t("अपनी रसीद पर दिया गया टिकट नंबर डालें।", "Use the ticket number on your receipt.")}</p></div>
        </div>
        <form id="track-form" onSubmit={track}>
          <div className="lookup">
            <label htmlFor="home-ticket">{t("टिकट नंबर", "Ticket number")}</label>
            <input id="home-ticket" ref={ticketInput} value={ticket} onChange={(event) => { setTicket(event.target.value); setMissingTicket(false); }}
              placeholder="SANKET-2026-000001" spellCheck={false} autoCapitalize="characters" autoComplete="off" maxLength={64}
              aria-invalid={missingTicket} aria-describedby="track-error" />
          </div>
          <button className="button light" type="submit" data-testid="home-track">{t("स्थिति देखें", "Check status")}</button>
          <p className="track-error" id="track-error" aria-live="polite">{missingTicket ? t("अपना टिकट नंबर डालें।", "Enter your ticket number.") : ""}</p>
        </form>
      </section>

      <ComplaintJourney />
      <HomeWalkthroughs />

      <section className="wrap faq-grid block" aria-labelledby="faq-title">
        <div className="desk-faq-intro">
          <div className="eyebrow"><span className="dash" />{t("सहायता", "Help & support")}</div>
          <h2 id="faq-title">{t("दर्ज करने से पहले", "Before you file.")}</h2>
          <Link className="guide-link" to="/sahayak"><Icon name="message" />{t("सहायक से पूछें", "Ask Sahayak")}</Link>
          <img className="desk-skyline" src="/desk/lucknow-skyline.webp" width={720} height={160} alt="" loading="lazy" decoding="async" />
        </div>
        <div id="faq">
          <details><summary>{t("मैं किन समस्याओं की शिकायत कर सकता हूँ?", "What can I report?")}</summary><p>{t("पानी, बिजली, सड़क या सफ़ाई की समस्या चुनें। दूसरी सार्वजनिक सेवा के लिए ‘अन्य समस्या’ चुनें।", "Start with water, electricity, roads or sanitation. Choose ‘Something else’ for another public service.")}</p></details>
          <details><summary>{t("क्या मुझे विभाग का नाम पता होना चाहिए?", "Do I need to know the department?")}</summary><p>{t("प्रभावित सेवा चुनें। समस्या कहाँ है और कब से है, यह बताएँ।", "Choose the service affected. Describe where the issue is and how long it has been happening.")}</p></details>
          <details><summary>{t("इंटरनेट न होने पर क्या करें?", "What if I don’t have internet access?")}</summary><p>{t("जन शिकायत में मदद के लिए 1076 पर कॉल करें या जन सेवा केंद्र जाएँ।", "Call 1076 or visit a Common Service Centre for help with a public grievance.")}</p></details>
          <details><summary>{t("मेरी जानकारी कैसे इस्तेमाल होगी?", "How will my information be used?")}</summary><p><Link className="guide-link" to="/privacy">{t("गोपनीयता सूचना पढ़ें", "Read the privacy notice")}</Link></p></details>
        </div>
      </section>
    </div>
  );
}
