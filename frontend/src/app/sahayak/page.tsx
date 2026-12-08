"use client";
import { useLocale } from "@/lib/locale";


import { useEffect, useState, type CSSProperties, type FormEvent } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { Button, SahayakAgent } from "@/components";

const how: CSSProperties = {
  display: "grid",
  gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
  gap: 10,
};

const step: CSSProperties = {
  backgroundColor: "var(--bg-surface)",
  border: "1px solid var(--border-subtle)",
  borderRadius: "var(--radius-md)",
  padding: 12,
  display: "grid",
  gap: 4,
  fontSize: "0.8125rem",
  color: "var(--text-secondary)",
};

/**
 * SANKET Sahayak 24x7: the citizen opens a voice call about their complaint with the
 * ticket number from their receipt. No login and no phone number: the ticket is the key,
 * as on the public tracking page.
 */
export default function SahayakPage() {
  const { t } = useLocale();
  const params = useParams<{ ticketId?: string }>();
  const location = useLocation();
  const navigate = useNavigate();
  const [query, setQuery] = useState(params.ticketId ?? "");
  // Speech may only start after a click: auto-start only when we arrived from a button.
  const autoStart = Boolean((location.state as { autoStart?: boolean } | null)?.autoStart);

  useEffect(() => {
    setQuery(params.ticketId ?? "");
  }, [params.ticketId]);

  const onOpen = (e: FormEvent) => {
    e.preventDefault();
    const t = query.trim().toUpperCase();
    if (t) navigate(`/sahayak/${encodeURIComponent(t)}`, { state: { autoStart: true } });
  };

  const ticket = params.ticketId?.trim().toUpperCase();

  return (
    <div className="sanket-journey">
      <header className="sanket-journey-heading">
        <h1>{t("SANKET सहायक", "Ask Sahayak")}</h1>
        <p>{t("शिकायत दर्ज करने के बाद, किसी भी समय अपनी आवाज़ में पूछें: कब तक हल होगी, आगे क्या होगा, तब तक क्या करें; और अधिकारी के लिए नई जानकारी जोड़ें।", "After filing, ask by voice at any hour what happens next, by when, and what you can do meanwhile, or add details for the officer.")}</p>
      </header>

      <form className="sanket-track-form" onSubmit={onOpen}>
        <label htmlFor="sahayak-ticket">{t("टिकट नंबर", "Ticket number")}</label>
        <div className="sanket-track-fields">
          <input
            className="citizen-ticket-input"
            id="sahayak-ticket"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="SANKET-2026-XXXXXX"
            autoComplete="off"
            autoCapitalize="characters"
            spellCheck={false}
            required
          />
          <Button type="submit" variant={ticket ? "secondary" : "primary"} disabled={!query.trim()}>{t("कॉल करें", "Call")}</Button>
        </div>
      </form>

      {ticket ? (
        <>
          <SahayakAgent key={ticket} ticketId={ticket} autoStart={autoStart} />
          <section className="sahayak-ideas" aria-labelledby="sahayak-ideas-title">
            <h2 id="sahayak-ideas-title">{t("आप ऐसे पूछ सकते हैं", "Things you can ask")}</h2>
            <ul>
              <li>“{t("मेरी शिकायत कब तक हल होगी?", "When will my complaint be fixed?")}”</li>
              <li>“{t("अभी शिकायत किसके पास है?", "Who has my complaint now?")}”</li>
              <li>“{t("तब तक मैं क्या करूँ?", "What should I do meanwhile?")}”</li>
              <li>“{t("हैंडपंप स्कूल के पीछे वाला है", "The hand pump is the one behind the school")}”</li>
            </ul>
            <p>{t("आधार, बैंक जानकारी या OTP कभी न बताएँ।", "Never share Aadhaar, bank details or an OTP.")}</p>
          </section>
          <p style={{ margin: 0, fontSize: "0.8125rem", color: "var(--text-muted)" }}>
            {t("स्थिति देखने, पुष्टि करने या शिकायत फिर खोलने के लिए", "To check status, confirm or reopen, visit")}{" "}
            <Link to={`/track/${encodeURIComponent(ticket)}`} style={{ color: "var(--accent-primary)" }}>{t("ट्रैकिंग पेज", "Tracking page")}</Link>
          </p>
        </>
      ) : (
        <section style={how} aria-label={t("कैसे काम करता है", "How it works")}>
          <div style={step}>
            <strong style={{ color: "var(--text-primary)" }}>{t("टिकट नंबर", "Ticket number")}</strong>
            {t("रसीद पर दिया नंबर डालें। लॉगिन या मोबाइल नंबर की ज़रूरत नहीं है।", "Enter the number from your receipt. You do not need a login or mobile number.")}
          </div>
          <div style={step}>
            <strong style={{ color: "var(--text-primary)" }}>{t("बोलें या लिखें", "Speak or type")}</strong>
            {t("अपना सवाल बोलें या लिखें। सहायक बोलकर जवाब दे सकता है।", "Speak or type your question. Sahayak can read the answer aloud.")}
          </div>
          <div style={step}>
            <strong style={{ color: "var(--text-primary)" }}>{t("जानकारी जोड़ें", "Add details")}</strong>
            {t("जगह की पहचान जैसी अतिरिक्त जानकारी निजी विवरण हटाकर अधिकारी को भेजी जाती है।", "Extra details such as a landmark reach the officer after personal details are removed.")}
          </div>
        </section>
      )}
    </div>
  );
}
