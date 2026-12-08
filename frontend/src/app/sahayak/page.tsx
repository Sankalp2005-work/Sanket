"use client";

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
  const params = useParams<{ ticketId?: string }>();
  const location = useLocation();
  const navigate = useNavigate();
  const [query, setQuery] = useState(params.ticketId ?? "");
  // Speech may only start after a click: auto-start only when we arrived from a button.
  const autoStart = Boolean((location.state as { autoStart?: boolean } | null)?.autoStart);

  useEffect(() => {
    if (params.ticketId) setQuery(params.ticketId);
  }, [params.ticketId]);

  const onOpen = (e: FormEvent) => {
    e.preventDefault();
    const t = query.trim().toUpperCase();
    if (t) navigate(`/sahayak/${t}`, { state: { autoStart: true } });
  };

  const ticket = params.ticketId?.trim().toUpperCase();

  return (
    <div style={{ display: "grid", gap: 18, maxWidth: 760, margin: "0 auto", width: "100%" }}>
      <header style={{ display: "grid", gap: 4 }}>
        <h1 style={{ margin: 0, fontSize: "1.375rem" }}>SANKET सहायक · 24×7 AI helpline</h1>
        <p style={{ margin: 0, fontSize: "0.875rem", color: "var(--text-muted)" }}>
          शिकायत दर्ज करने के बाद, किसी भी समय अपनी आवाज़ में पूछें: कब तक हल होगी, आगे क्या होगा, तब तक क्या
          करें; और अधिकारी के लिए नई जानकारी जोड़ें। · After filing, ask by voice at any hour what happens next,
          by when, and what you can do meanwhile, or add details for the officer.
        </p>
      </header>

      <form onSubmit={onOpen} style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        <input
          aria-label="Ticket number"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="SANKET-2026-XXXXXX"
          style={{
            flex: "1 1 260px",
            backgroundColor: "var(--bg-canvas)",
            color: "var(--text-primary)",
            border: "1px solid var(--border-strong)",
            borderRadius: "var(--radius-sm)",
            padding: "10px 12px",
            fontFamily: "var(--font-mono)",
            fontSize: "0.9375rem",
          }}
        />
        <Button type="submit" variant={ticket ? "secondary" : "primary"}>
          📞 कॉल करें · Call
        </Button>
      </form>

      {ticket ? (
        <>
          <SahayakAgent key={ticket} ticketId={ticket} autoStart={autoStart} />
          <p style={{ margin: 0, fontSize: "0.8125rem", color: "var(--text-muted)" }}>
            पूरी स्थिति और पुष्टि/दोबारा खोलने के लिए:{" "}
            <Link to={`/track/${ticket}`} style={{ color: "var(--accent-primary)" }}>
              ट्रैकिंग पेज · Tracking page
            </Link>
          </p>
        </>
      ) : (
        <section style={how} aria-label="How it works">
          <div style={step}>
            <strong style={{ color: "var(--text-primary)" }}>1 · टिकट नंबर</strong>
            Enter the ticket number from your receipt. No login, no phone number.
          </div>
          <div style={step}>
            <strong style={{ color: "var(--text-primary)" }}>2 · बोलें या लिखें</strong>
            Speak in Hindi or English (Edge or Chrome), or type. The assistant answers aloud.
          </div>
          <div style={step}>
            <strong style={{ color: "var(--text-primary)" }}>3 · जानकारी जोड़ें</strong>
            New details (landmark, since when, how many affected) are redacted and added for the officer.
          </div>
        </section>
      )}
    </div>
  );
}
