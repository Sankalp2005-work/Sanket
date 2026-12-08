import { useState, type CSSProperties, type FormEvent, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { InstallAppButton } from "@/components/InstallAppButton";

/**
 * The citizen's front door. Hindi first, plain words, big tap targets, no jargon: the four
 * things a citizen comes to do (file, check status, ask, call) are the first thing on the
 * screen. The judges'/officers' explanation of how SANKET works lives at /about.
 */

const card: CSSProperties = {
  display: "grid",
  gap: 6,
  alignContent: "start",
  padding: "18px 18px 16px",
  minHeight: 112,
  borderRadius: "var(--radius-md)",
  border: "1px solid var(--border-subtle)",
  backgroundColor: "var(--bg-surface)",
  color: "var(--text-primary)",
  textDecoration: "none",
  boxShadow: "var(--shadow-soft)",
};

const big: CSSProperties = { fontSize: "1.25rem", fontWeight: 700, lineHeight: 1.3 };
const sub: CSSProperties = { fontSize: "0.875rem", color: "var(--text-secondary)", lineHeight: 1.45 };
const muted: CSSProperties = { fontSize: "0.8125rem", color: "var(--text-muted)" };

function ActionCard({
  to,
  href,
  icon,
  title,
  english,
  hint,
  primary = false,
  testId,
}: {
  to?: string;
  href?: string;
  icon: string;
  title: string;
  english: string;
  hint: string;
  primary?: boolean;
  testId?: string;
}) {
  const style: CSSProperties = primary
    ? {
        ...card,
        backgroundColor: "var(--accent-primary)",
        borderColor: "var(--accent-primary)",
        color: "var(--accent-primary-contrast)",
      }
    : card;
  const body = (
    <>
      <span aria-hidden="true" style={{ fontSize: "1.75rem", lineHeight: 1 }}>
        {icon}
      </span>
      <span style={big}>{title}</span>
      <span style={{ ...sub, color: primary ? "inherit" : sub.color, opacity: primary ? 0.92 : 1 }}>
        {english} · {hint}
      </span>
    </>
  );
  return href ? (
    <a href={href} style={style} data-testid={testId}>
      {body}
    </a>
  ) : (
    <Link to={to ?? "/"} style={style} data-testid={testId}>
      {body}
    </Link>
  );
}

function Step({ n, title, text }: { n: number; title: string; text: ReactNode }) {
  return (
    <li style={{ display: "grid", gridTemplateColumns: "36px 1fr", gap: 12, alignItems: "start" }}>
      <span
        aria-hidden="true"
        style={{
          width: 36,
          height: 36,
          borderRadius: "50%",
          display: "grid",
          placeItems: "center",
          fontWeight: 700,
          backgroundColor: "var(--accent-primary-soft)",
          color: "var(--accent-primary)",
        }}
      >
        {n}
      </span>
      <span style={{ display: "grid", gap: 2 }}>
        <strong style={{ fontSize: "1rem" }}>{title}</strong>
        <span style={sub}>{text}</span>
      </span>
    </li>
  );
}

export default function HomePage() {
  const navigate = useNavigate();
  const [ticket, setTicket] = useState("");

  const track = (e: FormEvent) => {
    e.preventDefault();
    const t = ticket.trim().toUpperCase();
    navigate(t ? `/track/${encodeURIComponent(t)}` : "/track");
  };

  return (
    <div lang="hi" style={{ display: "grid", gap: 28, maxWidth: 960, margin: "0 auto" }}>
      <header style={{ display: "grid", gap: 8 }}>
        <p style={{ ...muted, margin: 0, letterSpacing: "0.04em" }}>
          उत्तर प्रदेश जनसुनवाई · SANKET
        </p>
        <h1 style={{ margin: 0, fontSize: "clamp(1.6rem, 5vw, 2.4rem)", lineHeight: 1.2 }}>
          अपनी समस्या बताइए, हम सही विभाग तक पहुँचाएँगे
        </h1>
        <p style={{ ...sub, fontSize: "1rem", margin: 0 }}>
          Tell us your problem. We send it to the right department and keep it open until{" "}
          <strong>you</strong> say it is fixed.
        </p>
      </header>

      <section aria-label="What do you want to do?" style={{ display: "grid", gap: 12 }}>
        <div
          style={{
            display: "grid",
            gap: 12,
            gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))",
          }}
        >
          <ActionCard
            to="/intake"
            icon="📝"
            title="शिकायत दर्ज करें"
            english="File a complaint"
            hint="लिखकर, बोलकर या फ़ोटो से"
            primary
            testId="home-file"
          />
          <ActionCard
            to="/track"
            icon="🔎"
            title="स्थिति देखें"
            english="Check status"
            hint="टिकट नंबर से"
            testId="home-track"
          />
          <ActionCard
            to="/sahayak"
            icon="🗣️"
            title="सहायक से पूछें"
            english="Ask Sahayak"
            hint="24×7, हिंदी में बात करें"
          />
          <ActionCard
            href="tel:1076"
            icon="📞"
            title="1076 पर कॉल करें"
            english="Call the helpline"
            hint="बिना इंटरनेट, किसी भी फ़ोन से"
          />
        </div>

        <form
          onSubmit={track}
          style={{
            display: "flex",
            gap: 8,
            flexWrap: "wrap",
            alignItems: "center",
            padding: 14,
            borderRadius: "var(--radius-md)",
            border: "1px dashed var(--border-strong)",
          }}
        >
          <label htmlFor="home-ticket" style={{ fontWeight: 600, fontSize: "0.9375rem" }}>
            टिकट नंबर है? · Have a ticket?
          </label>
          <input
            id="home-ticket"
            value={ticket}
            onChange={(e) => setTicket(e.target.value)}
            placeholder="SANKET-2026-…"
            autoComplete="off"
            style={{
              flex: "1 1 200px",
              minHeight: 44,
              padding: "0 12px",
              fontSize: "1rem",
              fontFamily: "var(--font-mono)",
              borderRadius: "var(--radius-sm)",
              border: "1px solid var(--border-strong)",
              backgroundColor: "var(--bg-canvas)",
              color: "var(--text-primary)",
            }}
          />
          <button
            type="submit"
            style={{
              minHeight: 44,
              padding: "0 20px",
              borderRadius: "var(--radius-pill)",
              border: "none",
              fontWeight: 700,
              fontSize: "0.9375rem",
              backgroundColor: "var(--accent-primary)",
              color: "var(--accent-primary-contrast)",
              cursor: "pointer",
            }}
          >
            देखें · Track
          </button>
        </form>

        <p
          role="note"
          style={{
            margin: 0,
            padding: "10px 14px",
            borderRadius: "var(--radius-md)",
            border: "1px solid var(--status-reopened)",
            backgroundColor: "var(--status-reopened-bg)",
            color: "var(--status-reopened)",
            fontWeight: 600,
            fontSize: "0.9375rem",
          }}
        >
          🚨 जान का ख़तरा, आग या दुर्घटना? तुरंत <a href="tel:112">112</a> पर कॉल करें। · Emergency? Call 112 now.
        </p>
      </section>

      <section aria-labelledby="how-title" style={{ display: "grid", gap: 14 }}>
        <h2 id="how-title" style={{ margin: 0, fontSize: "1.25rem" }}>
          आगे क्या होता है? · What happens next
        </h2>
        <ol style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 14 }}>
          <Step
            n={1}
            title="आपको टिकट नंबर मिलता है"
            text="You get a ticket number (and an SMS/WhatsApp if you give your mobile)."
          />
          <Step
            n={2}
            title="शिकायत सही विभाग और ज़िले को जाती है"
            text="It reaches the right department and district automatically; an officer checks unclear cases."
          />
          <Step
            n={3}
            title="विभाग काम करके जवाब देता है"
            text="The department fixes it and writes what was done, within a due date."
          />
          <Step
            n={4}
            title="आपकी “हाँ” के बिना शिकायत बंद नहीं होती"
            text="Only you can close it. Not fixed? Reopen it with one tap or by phone."
          />
        </ol>
      </section>

      <section
        aria-label="Languages and privacy"
        style={{
          display: "grid",
          gap: 12,
          gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))",
        }}
      >
        <div style={{ ...card, minHeight: 0 }}>
          <strong>अपनी भाषा में · In your language</strong>
          <span style={sub}>
            हिन्दी · English · <span lang="ur">اردو</span> · अवधी · भोजपुरी. बोलकर भी शिकायत कर सकते हैं। You can
            also speak your complaint.
          </span>
        </div>
        <div style={{ ...card, minHeight: 0 }}>
          <strong>आपकी जानकारी सुरक्षित · Your details stay private</strong>
          <span style={sub}>
            नाम, नंबर और पता AI को भेजने से पहले हटा दिए जाते हैं। Name, number and address are removed before any AI
            sees the text. <Link to="/privacy">गोपनीयता सूचना · Privacy notice</Link>
          </span>
        </div>
      </section>

      <section style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
        <InstallAppButton />
        <span style={muted}>
          CSC / जन सेवा केंद्र पर भी शिकायत दर्ज करवा सकते हैं। · You can also file at any CSC centre.
        </span>
      </section>

      <p style={{ ...muted, margin: 0 }}>
        <Link to="/about">SANKET कैसे काम करता है · How SANKET works (for officials) →</Link>
      </p>
    </div>
  );
}
