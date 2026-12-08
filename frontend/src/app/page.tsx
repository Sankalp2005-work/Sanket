import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Icon, type IconName } from "@/components/Icon";
import { InstallAppButton } from "@/components/InstallAppButton";
import { VideoShowcase } from "@/components/VideoShowcase";
import { COMPLAINT_TEMPLATES } from "@/content/templates";
import { useLocale } from "@/lib/locale";
import "./home.css";

const DEPARTMENTS: [IconName, string, string, string][] = [
  ["droplet", "var(--tint-water)", "जल निगम / पानी", "Water supply"],
  ["zap", "var(--tint-power)", "बिजली (UPPCL)", "Electricity (UPPCL)"],
  ["road", "var(--tint-road)", "लोक निर्माण (सड़क)", "Public Works (roads)"],
  ["health", "var(--tint-health)", "स्वास्थ्य", "Health"],
  ["school", "var(--tint-school)", "शिक्षा", "Education"],
  ["document", "var(--tint-land)", "राजस्व व भूमि", "Revenue & land"],
  ["shield", "var(--tint-police)", "पुलिस", "Police"],
  ["wallet", "var(--tint-welfare)", "समाज कल्याण (पेंशन)", "Social welfare (pensions)"],
  ["building", "var(--tint-city)", "नगर निगम / पालिका", "Urban local bodies"],
  ["home", "var(--tint-village)", "ग्राम्य विकास", "Rural development"],
];

export default function HomePage() {
  const { t } = useLocale();
  const navigate = useNavigate();
  const [ticket, setTicket] = useState("");

  const track = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const number = ticket.trim().toUpperCase();
    navigate(number ? `/track/${encodeURIComponent(number)}` : "/track");
  };

  const journey: [IconName, string, string][] = [
    ["pen", t("आप बताते हैं", "You tell us"), t("लिखकर, बोलकर या फ़ोटो से। हिन्दी, अवधी, भोजपुरी या अंग्रेज़ी में।", "By text, voice or photo, in Hindi, Awadhi, Bhojpuri or English.")],
    ["route", t("सही विभाग तक", "It reaches the right desk"), t("शिकायत अपने आप सही विभाग और ज़िले को जाती है। संदेह हो तो अधिकारी जाँचते हैं।", "It is routed to the right department and district. When unsure, an officer checks it.")],
    ["clock", t("समय-सीमा में कार्रवाई", "Action on a deadline"), t("हर शिकायत की समय-सीमा तय है। देर होने पर मामला ऊपर के अधिकारी तक जाता है।", "Every complaint has a deadline. Delays escalate to senior officers.")],
    ["check", t("आप पुष्टि करते हैं", "You confirm the fix"), t("विभाग का जवाब आने पर आप बताते हैं कि समस्या हल हुई या नहीं।", "When the department replies, you say whether the problem is fixed.")],
  ];

  const channels: [IconName, string, string, string][] = [
    ["globe", t("वेबसाइट या ऐप", "Website or app"), t("इसी साइट से। फ़ोन की होम स्क्रीन पर ऐप की तरह जोड़ सकते हैं।", "Right here. You can add it to your phone’s home screen like an app."), "/intake"],
    ["message", "WhatsApp", t("रसीद, अपडेट और पुष्टि WhatsApp पर। टिकट नंबर भेजकर स्थिति जानें।", "Receipt, updates and confirmation on WhatsApp. Send your ticket number to check status."), "/help#whatsapp"],
    ["phone", t("फ़ोन 1076", "Phone 1076"), t("किसी भी फ़ोन से कॉल करें। बटन दबाकर स्थिति सुनें।", "Call from any phone. Press keys to hear the status."), "tel:1076"],
    ["store", t("जन सेवा केंद्र", "Common Service Centre"), t("स्मार्टफ़ोन न हो तो नज़दीकी CSC संचालक आपकी ओर से शिकायत भरेंगे।", "No smartphone? A nearby CSC operator files it for you."), "/help#csc"],
    ["qr", t("QR पोस्टर", "QR poster"), t("पंचायत भवन या वार्ड कार्यालय पर लगा QR स्कैन करें: जगह पहले से भरी मिलेगी।", "Scan the QR at your panchayat or ward office: the place is filled in for you."), "/help#qr"],
  ];

  const facts: [string, string][] = [
    ["10", t("विभाग", "departments")],
    ["75", t("ज़िले", "districts")],
    ["4", t("भाषाएँ-बोलियाँ", "languages")],
    ["24×7", t("सहायक", "assistant")],
  ];

  return (
    <div className="home">
      {/* ---------- Hero ---------- */}
      <section className="home-hero ui-on-dark" aria-labelledby="home-title">
        <div className="home-hero-copy">
          <p className="home-pill"><Icon name="pin" size={16} /> {t("उत्तर प्रदेश · जनसुनवाई सहायता", "Uttar Pradesh · grievance assistance")}</p>
          <h1 id="home-title">{t("अपनी समस्या हमें बताइए", "Tell us what needs fixing")}</h1>
          <p className="home-hero-lead">
            {t("पानी, बिजली, सड़क, पेंशन या कोई भी सरकारी सेवा: शिकायत दर्ज करें, उसकी प्रगति देखें और समस्या हल होने पर खुद पुष्टि करें।",
               "Water, electricity, roads, pensions or any public service: file a complaint, follow it, and confirm yourself when it is fixed.")}
          </p>
          <div className="home-hero-actions">
            <Link className="ui-btn ui-btn--light ui-btn--lg" to="/intake" data-testid="home-file">
              <Icon name="pen" size={20} /> {t("शिकायत दर्ज करें", "File a complaint")}
            </Link>
            <a className="ui-btn ui-btn--ghost-dark ui-btn--lg" href="#how">
              <Icon name="play" size={16} /> {t("देखें कैसे करें", "Watch how")}
            </a>
          </div>
          <ul className="home-modes" aria-label={t("शिकायत करने के तरीके", "Ways to file")}>
            <li><Link to="/intake"><Icon name="pen" size={18} /> {t("लिखकर", "Write")}</Link></li>
            <li><Link to="/intake?mode=voice"><Icon name="mic" size={18} /> {t("बोलकर", "Speak")}</Link></li>
            <li><Link to="/intake?mode=photo"><Icon name="camera" size={18} /> {t("फ़ोटो से", "Photo")}</Link></li>
          </ul>
        </div>

        <form className="home-track" onSubmit={track} aria-labelledby="home-track-title">
          <span className="ui-icon-badge" aria-hidden="true"><Icon name="ticket" size={22} /></span>
          <h2 id="home-track-title">{t("शिकायत की स्थिति", "Track a complaint")}</h2>
          <p>{t("रसीद, SMS या WhatsApp पर मिला टिकट नंबर डालें।", "Enter the ticket number from your receipt, SMS or WhatsApp.")}</p>
          <label htmlFor="home-ticket">{t("टिकट नंबर", "Ticket number")}</label>
          <input className="citizen-ticket-input" id="home-ticket" value={ticket}
            onChange={(event) => setTicket(event.target.value)} placeholder="SANKET-2026-…"
            autoComplete="off" autoCapitalize="characters" spellCheck={false} required />
          <button className="ui-btn ui-btn--block" type="submit" data-testid="home-track" disabled={!ticket.trim()}>
            {t("स्थिति देखें", "Check status")} <Icon name="arrow" size={18} />
          </button>
          <p className="home-track-foot">
            {t("नंबर नहीं मिल रहा?", "Lost the number?")} <a href="tel:1076">{t("1076 पर पूछें", "Ask on 1076")}</a>
          </p>
        </form>

        <dl className="home-facts">
          {facts.map(([value, label]) => (
            <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
          ))}
        </dl>
      </section>

      <a className="home-emergency" href="tel:112">
        <Icon name="alert" size={20} />
        <span><strong>{t("आपात स्थिति में 112", "Emergency? Call 112")}</strong> {t("किसी की जान या सुरक्षा को तुरंत ख़तरा हो तो यहाँ शिकायत न लिखें, 112 पर कॉल करें।", "If someone’s life or safety is at risk right now, do not file here: call 112.")}</span>
        <Icon name="phone" size={18} />
      </a>

      {/* ---------- Templates ---------- */}
      <section className="ui-section" aria-labelledby="home-templates-title">
        <div className="ui-section-head">
          <span className="ui-eyebrow">{t("शुरुआत आसान", "A quick start")}</span>
          <h2 id="home-templates-title">{t("किस बारे में शिकायत है?", "What is the problem about?")}</h2>
          <p>{t("एक चुनें। हम शुरुआत लिख देंगे, आप बस [ ] वाली जगहें भरें।", "Pick one. We write the start; you fill in the [ ] blanks.")}</p>
        </div>
        <ul className="home-templates">
          {COMPLAINT_TEMPLATES.map((template) => (
            <li key={template.id}>
              <Link className="home-template" to={`/intake?template=${template.id}`} style={{ ["--badge" as string]: template.tint }}>
                <span className="ui-icon-badge"><Icon name={template.icon} size={22} /></span>
                <strong>{t(template.title[0], template.title[1])}</strong>
                <small>{t(template.hint[0], template.hint[1])}</small>
              </Link>
            </li>
          ))}
          <li>
            <Link className="home-template home-template--free" to="/intake">
              <span className="ui-icon-badge"><Icon name="pen" size={22} /></span>
              <strong>{t("कुछ और", "Something else")}</strong>
              <small>{t("अपने शब्दों में लिखें", "Write in your own words")}</small>
            </Link>
          </li>
        </ul>
      </section>

      {/* ---------- How it works: videos ---------- */}
      <section id="how" className="ui-section home-how" aria-labelledby="home-how-title">
        <div className="ui-section-head ui-section-head--split">
          <div>
            <span className="ui-eyebrow">{t("वीडियो गाइड", "Video guide")}</span>
            <h2 id="home-how-title">{t("देखें, कैसे काम करता है", "See how it works")}</h2>
            <p>{t("छोटे वीडियो, हर एक 40 सेकंड से कम। आवाज़ की ज़रूरत नहीं: हर क़दम स्क्रीन पर लिखा है।", "Short videos, each under 40 seconds. No sound needed: every step is written on screen.")}</p>
          </div>
          <Link className="ui-btn ui-btn--secondary" to="/help"><Icon name="book" size={18} /> {t("पूरी उपयोग पुस्तिका", "Full user guide")}</Link>
        </div>
        <VideoShowcase />
      </section>

      {/* ---------- Journey ---------- */}
      <section className="ui-section" aria-labelledby="home-journey-title">
        <div className="ui-section-head">
          <span className="ui-eyebrow">{t("शिकायत का सफ़र", "How a complaint moves")}</span>
          <h2 id="home-journey-title">{t("दर्ज करने से समाधान तक", "From filing to a fix")}</h2>
        </div>
        <ol className="home-journey">
          {journey.map(([icon, title, body], index) => (
            <li key={title}>
              <span className="home-journey-step" aria-hidden="true">{index + 1}</span>
              <span className="ui-icon-badge"><Icon name={icon} size={22} /></span>
              <strong>{title}</strong>
              <span>{body}</span>
            </li>
          ))}
        </ol>
        <p className="home-promise"><Icon name="shield" size={20} /> {t("आपकी पुष्टि के बिना कोई शिकायत बंद नहीं होती। हल न हो तो एक क्लिक में फिर खोलें।", "No complaint closes without your confirmation. If it is not fixed, reopen it in one tap.")}</p>
      </section>

      {/* ---------- Channels ---------- */}
      <section className="ui-section" aria-labelledby="home-channels-title">
        <div className="ui-section-head">
          <span className="ui-eyebrow">{t("हर किसी के लिए", "For everyone")}</span>
          <h2 id="home-channels-title">{t("जैसे सुविधा हो, वैसे शिकायत करें", "File the way that suits you")}</h2>
          <p>{t("हर रास्ते से शिकायत एक ही जगह पहुँचती है और एक ही टिकट नंबर से चलती है।", "Every channel lands in the same place and runs on the same ticket number.")}</p>
        </div>
        <ul className="home-channels">
          {channels.map(([icon, title, body, href]) => {
            const content = <>
              <span className="ui-icon-badge"><Icon name={icon} size={22} /></span>
              <strong>{title}</strong>
              <span>{body}</span>
            </>;
            return (
              <li key={title}>
                {href.startsWith("/") ? <Link to={href}>{content}</Link> : <a href={href}>{content}</a>}
              </li>
            );
          })}
        </ul>
      </section>

      {/* ---------- Departments ---------- */}
      <section className="ui-section home-departments" aria-labelledby="home-dept-title">
        <div className="ui-section-head">
          <span className="ui-eyebrow">{t("कौन सुनेगा", "Who handles it")}</span>
          <h2 id="home-dept-title">{t("ये विभाग सीधे जुड़े हैं", "Departments connected")}</h2>
          <p>{t("विभाग आपको नहीं चुनना है। कोई और सरकारी सेवा हो तो भी लिखें: अधिकारी उसे सही जगह भेजेंगे।", "You don’t have to pick the department. For any other public service, still write in: an officer will send it to the right place.")}</p>
        </div>
        <ul className="home-dept-list">
          {DEPARTMENTS.map(([icon, tint, hi, en]) => (
            <li key={en} style={{ ["--badge" as string]: tint }}>
              <span className="ui-icon-badge"><Icon name={icon} size={20} /></span>{t(hi, en)}
            </li>
          ))}
        </ul>
      </section>

      {/* ---------- Help band ---------- */}
      <section className="home-help ui-on-dark" aria-labelledby="home-help-title">
        <div>
          <h2 id="home-help-title">{t("पहली बार? हम साथ हैं।", "First time? We’ll help.")}</h2>
          <p>{t("उपयोग पुस्तिका में हर क़दम चित्रों के साथ है। अटकें तो सहायक से पूछें या 1076 पर कॉल करें।", "The user guide shows every step with pictures. If you get stuck, ask Sahayak or call 1076.")}</p>
        </div>
        <div className="home-help-actions">
          <Link className="ui-btn ui-btn--light" to="/help"><Icon name="book" size={18} /> {t("उपयोग पुस्तिका", "User guide")}</Link>
          <Link className="ui-btn ui-btn--ghost-dark" to="/sahayak"><Icon name="sparkle" size={18} /> {t("सहायक से पूछें", "Ask Sahayak")}</Link>
          <a className="ui-btn ui-btn--ghost-dark" href="tel:1076"><Icon name="phone" size={18} /> {t("1076 पर कॉल करें", "Call 1076")}</a>
        </div>
      </section>

      {/* ---------- FAQ ---------- */}
      <section className="ui-section" aria-labelledby="home-faq-title">
        <div className="ui-section-head">
          <span className="ui-eyebrow">{t("सवाल-जवाब", "Questions")}</span>
          <h2 id="home-faq-title">{t("शिकायत करने से पहले", "Before you file")}</h2>
        </div>
        <div className="citizen-faq home-faq">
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
            <summary>{t("शिकायत कितने दिन में हल होगी?", "How long will it take?")}</summary>
            <p>{t("हर श्रेणी की अपनी समय-सीमा है, जो आपकी रसीद और स्थिति पेज पर दिखती है। गंभीर मामलों की समय-सीमा एक दिन तक हो सकती है।",
                  "Each kind of complaint has its own deadline, shown on your receipt and on the tracking page. Serious cases can have a one-day deadline.")}</p>
          </details>
          <details>
            <summary>{t("इंटरनेट या स्मार्टफ़ोन न हो तो?", "What if I don’t have internet or a smartphone?")}</summary>
            <p>{t("1076 पर कॉल करें या नज़दीकी जन सेवा केंद्र से सहायता लें।",
                  "Call 1076 or ask for help at a nearby Common Service Centre.")}</p>
          </details>
        </div>
        <div className="citizen-home-links">
          <Link className="sanket-tap-link" to="/privacy">{t("गोपनीयता और आपके अधिकार", "Privacy and your rights")}</Link>
          <InstallAppButton />
        </div>
      </section>
    </div>
  );
}
