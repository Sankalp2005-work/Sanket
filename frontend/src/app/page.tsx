import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { InstallAppButton } from "@/components/InstallAppButton";
import { useLocale } from "@/lib/locale";

export default function HomePage() {
  const { t } = useLocale();
  const navigate = useNavigate();
  const [ticket, setTicket] = useState("");

  const track = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const number = ticket.trim().toUpperCase();
    navigate(number ? `/track/${encodeURIComponent(number)}` : "/track");
  };

  const steps = [
    [t("समस्या बताएँ", "Describe the problem"), t("क्या हुआ, कहाँ हुआ और कब से समस्या है, यह लिखें।", "Tell us what happened, where it happened and when it started.")],
    [t("टिकट नंबर रखें", "Save your ticket number"), t("स्थिति और विभाग का जवाब देखने के लिए रसीद संभालें।", "Keep the receipt so you can check progress and read the department’s reply.")],
    [t("समाधान की पुष्टि करें", "Confirm the outcome"), t("समस्या हल हो तो पुष्टि करें। मदद बाकी हो तो शिकायत फिर खोलें।", "Confirm when the problem is fixed, or reopen the complaint if you still need help.")],
  ];

  return (
    <div className="citizen-home">
      <section className="citizen-hero" aria-labelledby="home-title">
        <div className="citizen-hero-intro">
          <p className="citizen-hero-label">{t("उत्तर प्रदेश शिकायत सहायता", "Uttar Pradesh grievance assistance")}</p>
          <h1 id="home-title">{t("अपनी समस्या हमें बताइए", "Tell us what needs fixing")}</h1>
          <p>{t("शिकायत दर्ज करें, उसकी प्रगति देखें और समस्या हल होने पर पुष्टि करें।",
                "File a complaint, follow its progress, and confirm when the problem is resolved.")}</p>
          <Link className="citizen-cta" to="/intake" data-testid="home-file">
            {t("शिकायत दर्ज करें", "File a complaint")} <span aria-hidden="true">↗</span>
          </Link>
          <p className="citizen-intake-modes">{t("लिखें, बोलें या फ़ोटो भेजें", "Write, speak, or send a photo")}</p>
        </div>

        <form className="citizen-ticket-card" onSubmit={track}>
          <h2>{t("शिकायत की स्थिति", "Track a complaint")}</h2>
          <p>{t("अपनी रसीद पर दिया टिकट नंबर डालें।", "Enter the ticket number on your receipt.")}</p>
          <label htmlFor="home-ticket">{t("टिकट नंबर", "Ticket number")}</label>
          <input className="citizen-ticket-input" id="home-ticket" value={ticket}
            onChange={(event) => setTicket(event.target.value)} placeholder="SANKET-2026-…"
            autoComplete="off" autoCapitalize="characters" spellCheck={false} required />
          <button className="citizen-cta" type="submit" data-testid="home-track" disabled={!ticket.trim()}>
            {t("स्थिति देखें", "Check status")} <span aria-hidden="true">→</span>
          </button>
        </form>
      </section>

      <section className="citizen-help" aria-labelledby="home-help-title">
        <h2 id="home-help-title">{t("मदद चाहिए?", "Need help?")}</h2>
        <div className="citizen-help-grid">
          <Link to="/sahayak">
            <span><strong>{t("सहायक से पूछें", "Ask Sahayak")}</strong><small>{t("टिकट नंबर से जानें कि आगे क्या होगा।", "Use your ticket number to ask what happens next.")}</small></span>
            <span aria-hidden="true">↗</span>
          </Link>
          <a href="tel:1076">
            <span><strong>{t("1076 पर कॉल करें", "Call 1076")}</strong><small>{t("किसी भी फ़ोन से जनसुनवाई हेल्पलाइन पर बात करें।", "Reach the public grievance helpline from any phone.")}</small></span>
            <span aria-hidden="true">↗</span>
          </a>
          <a className="citizen-emergency" href="tel:112">
            <span><strong>{t("आपात स्थिति में 112", "Emergency? Call 112")}</strong><small>{t("यदि किसी की सुरक्षा को तत्काल खतरा है।", "For an immediate threat to someone’s safety.")}</small></span>
            <span aria-hidden="true">↗</span>
          </a>
        </div>
      </section>

      <section className="citizen-process" aria-labelledby="home-process-title">
        <h2 id="home-process-title">{t("शिकायत का सफ़र", "How a complaint moves")}</h2>
        <ol>
          {steps.map(([title, description]) => <li key={title}><strong>{title}</strong><span>{description}</span></li>)}
        </ol>
      </section>

      <section className="citizen-process" aria-labelledby="home-faq-title">
        <h2 id="home-faq-title">{t("शिकायत करने से पहले", "Before you file")}</h2>
        <div className="citizen-faq">
          <details open>
            <summary>{t("किस तरह की शिकायत दर्ज करूँ?", "What can I report?")}</summary>
            <p>{t("उत्तर प्रदेश में पानी, बिजली, सड़क, सफ़ाई, पेंशन और अन्य सार्वजनिक सेवाओं की समस्या दर्ज करें। विभाग स्पष्ट न हो तो अधिकारी शिकायत की समीक्षा करते हैं।",
                  "Report issues with water, electricity, roads, sanitation, pensions, and other public services in Uttar Pradesh. An officer reviews cases when the responsible department is unclear.")}</p>
          </details>
          <details>
            <summary>{t("क्या मोबाइल नंबर देना ज़रूरी है?", "Do I need a mobile number?")}</summary>
            <p>{t("शिकायत दर्ज करने के लिए नंबर वैकल्पिक है। कुछ कार्रवाइयों के लिए उससे पुष्टि करनी पड़ सकती है।",
                  "A number is optional when filing. You may need to verify it before taking certain actions on the ticket.")}</p>
            <Link to="/privacy">{t("गोपनीयता सूचना पढ़ें", "Read the privacy notice")}</Link>
          </details>
          <details>
            <summary>{t("इंटरनेट या स्मार्टफ़ोन न हो तो?", "What if I don’t have internet or a smartphone?")}</summary>
            <p>{t("1076 पर कॉल करें या नज़दीकी जन सेवा केंद्र से सहायता लें।",
                  "Call 1076 or ask for help at a nearby Common Service Centre.")}</p>
          </details>
        </div>
      </section>

      <div className="citizen-home-links">
        <Link className="sanket-tap-link" to="/privacy">{t("गोपनीयता और आपके अधिकार", "Privacy and your rights")}</Link>
        <InstallAppButton />
      </div>
    </div>
  );
}
