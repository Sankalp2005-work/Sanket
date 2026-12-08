import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { InstallAppButton } from "@/components/InstallAppButton";

const steps = [
  ["टिकट नंबर पाएँ", "Save your ticket number to follow your complaint."],
  ["विभाग का जवाब देखें", "Track which department is handling it and read its reply."],
  ["समाधान की पुष्टि करें", "Confirm the fix or reopen the complaint if you still need help."],
];

export default function HomePage() {
  const navigate = useNavigate();
  const [ticket, setTicket] = useState("");

  const track = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const number = ticket.trim().toUpperCase();
    navigate(number ? `/track/${encodeURIComponent(number)}` : "/track");
  };

  return (
    <div className="citizen-home">
      <section className="citizen-hero" aria-labelledby="home-title">
        <div className="citizen-hero-intro">
          <p className="citizen-hero-label">उत्तर प्रदेश जनसुनवाई</p>
          <h1 id="home-title">अपनी समस्या<br /> हमें बताइए</h1>
          <p lang="en">File a complaint in your language. Follow its progress and confirm when it’s resolved.</p>
          <Link className="citizen-cta" to="/intake" data-testid="home-file">
            <span>शिकायत दर्ज करें <small lang="en">File a complaint</small></span>
            <span aria-hidden="true">↗</span>
          </Link>
          <p className="citizen-intake-modes">लिखें, बोलें या फ़ोटो भेजें</p>
        </div>

        <form className="citizen-ticket-card" onSubmit={track}>
          <h2>शिकायत की स्थिति</h2>
          <p lang="en">Track a complaint using the ticket number from your receipt.</p>
          <label htmlFor="home-ticket">टिकट नंबर <small lang="en">Ticket number</small></label>
          <input
            className="citizen-ticket-input"
            id="home-ticket"
            value={ticket}
            onChange={(event) => setTicket(event.target.value)}
            placeholder="SANKET-2026-…"
            autoComplete="off"
            autoCapitalize="characters"
            spellCheck={false}
          />
          <button className="citizen-cta" type="submit" data-testid="home-track">
            <span>स्थिति देखें <small lang="en">Track complaint</small></span>
            <span aria-hidden="true">→</span>
          </button>
        </form>
      </section>

      <section className="citizen-help" aria-labelledby="home-help-title">
        <h2 id="home-help-title">मदद चाहिए? <small lang="en">Need help?</small></h2>
        <div className="citizen-help-grid">
          <Link to="/sahayak">
            <span><strong>सहायक से पूछें</strong><small lang="en">Ask about your complaint in Hindi or English.</small></span>
            <span aria-hidden="true">↗</span>
          </Link>
          <a href="tel:1076">
            <span><strong>1076 पर कॉल करें</strong><small lang="en">Call the helpline from any phone.</small></span>
            <span aria-hidden="true">↗</span>
          </a>
          <a className="citizen-emergency" href="tel:112">
            <span><strong>आपात स्थिति में 112</strong><small lang="en">Call 112 for an emergency.</small></span>
            <span aria-hidden="true">↗</span>
          </a>
        </div>
      </section>

      <section className="citizen-process" aria-labelledby="home-process-title">
        <h2 id="home-process-title">आगे क्या होगा? <small lang="en">What happens next?</small></h2>
        <ol>
          {steps.map(([title, description]) => (
            <li key={title}>
              <strong>{title}</strong>
              <span lang="en">{description}</span>
            </li>
          ))}
        </ol>
      </section>

      <div className="citizen-home-links">
        <span>जन सेवा केंद्र पर भी शिकायत दर्ज कर सकते हैं। <small lang="en">You can also file at a CSC.</small></span>
        <Link to="/privacy">गोपनीयता सूचना <small lang="en">Privacy notice</small></Link>
        <InstallAppButton />
      </div>
    </div>
  );
}
