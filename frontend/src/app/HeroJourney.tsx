import { useEffect, useMemo, useRef, useState } from "react";
import { Icon, type IconName } from "@/components/Icon";
import { fetchPublicStats, type PublicStats } from "@/lib/api";
import { useLocale } from "@/lib/locale";
import "./hero-journey.css";

/**
 * Home hero: what SANKET does, in five seconds. A citizen's message arrives (typed, spoken or
 * a photo), SANKET reads it (department, district, urgency, deadline; the phone number is
 * hidden from officers), a ticket is issued and the complaint moves to "you confirm the fix".
 * Three examples rotate; with reduced motion the finished state is shown and nothing moves.
 */

type Bi = [hi: string, en: string];
interface Example {
  id: "text" | "voice" | "photo";
  icon: IconName;
  tab: Bi;
  channel: Bi;
  /** Message text; {PII} marks the phone number that SANKET hides. */
  message: Bi;
  pii?: string;
  chips: { icon: IconName; label: Bi; value: Bi; tone?: "alert" }[];
  urgency: number;
  ticket: string;
}

const EXAMPLES: Example[] = [
  {
    id: "text",
    icon: "pen",
    tab: ["लिखकर", "Text"],
    channel: ["वेबसाइट से लिखी गई शिकायत", "Typed on the website"],
    message: [
      "गोमती नगर में पाँच दिन से नल में पानी नहीं आ रहा। मेरा नंबर {PII} है।",
      "No water in our taps in Gomti Nagar for five days. My number is {PII}.",
    ],
    pii: "98390 41712",
    chips: [
      { icon: "droplet", label: ["विभाग", "Department"], value: ["जल निगम", "Jal Nigam"] },
      { icon: "pin", label: ["ज़िला", "District"], value: ["लखनऊ", "Lucknow"] },
      { icon: "clock", label: ["समय-सीमा", "Deadline"], value: ["3 दिन", "3 days"] },
      { icon: "lock", label: ["निजता", "Privacy"], value: ["नंबर छिपाया गया", "Number hidden"], tone: "alert" },
    ],
    urgency: 4,
    ticket: "SANKET-2026-7C41A2",
  },
  {
    id: "voice",
    icon: "mic",
    tab: ["बोलकर", "Voice"],
    channel: ["भोजपुरी में बोली गई शिकायत", "Spoken in Bhojpuri"],
    message: [
      "बड़हलगंज में ट्रांसफॉर्मर जर गइल बा, तीन दिन से बिजली नाहीं बा।",
      "“Barhalganj ke transformer jar gail ba” — no power for three days.",
    ],
    chips: [
      { icon: "zap", label: ["विभाग", "Department"], value: ["बिजली निगम", "Power Corporation"] },
      { icon: "pin", label: ["ज़िला", "District"], value: ["गोरखपुर", "Gorakhpur"] },
      { icon: "clock", label: ["समय-सीमा", "Deadline"], value: ["2 दिन", "2 days"] },
      { icon: "globe", label: ["भाषा", "Language"], value: ["भोजपुरी → हिन्दी", "Bhojpuri → Hindi"] },
    ],
    urgency: 4,
    ticket: "SANKET-2026-B19E07",
  },
  {
    id: "photo",
    icon: "camera",
    tab: ["फ़ोटो से", "Photo"],
    channel: ["फ़ोटो के साथ शिकायत", "Sent with a photo"],
    message: [
      "सिविल लाइंस के पास सड़क पर गहरा गड्ढा, रात में दुर्घटना का खतरा।",
      "Deep pothole near Civil Lines; risk of accidents at night.",
    ],
    chips: [
      { icon: "road", label: ["विभाग", "Department"], value: ["लोक निर्माण विभाग", "Public Works"] },
      { icon: "pin", label: ["ज़िला", "District"], value: ["प्रयागराज", "Prayagraj"] },
      { icon: "clock", label: ["समय-सीमा", "Deadline"], value: ["7 दिन", "7 days"] },
      { icon: "camera", label: ["फ़ोटो में", "In the photo"], value: ["गड्ढा, टूटी सड़क", "Pothole, broken road"] },
    ],
    urgency: 3,
    ticket: "SANKET-2026-3FD58E",
  },
];

const STEPS: Bi[] = [
  ["दर्ज", "Filed"],
  ["अधिकारी तक", "With officer"],
  ["काम हुआ", "Fixed"],
  ["आपकी पुष्टि", "You confirm"],
];

// Stage timeline (ms after the message finishes typing).
const READ_MS = 900;
const CHIP_MS = 260;
const STEP_MS = 520;
const HOLD_MS = 2600;
const TYPE_MS = 26;

function prefersReducedMotion() {
  return typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

export function HeroJourney() {
  const { t, locale } = useLocale();
  const [index, setIndex] = useState(0);
  const [typed, setTyped] = useState(0);
  const [stage, setStage] = useState(0); // 0 typing, 1 reading, 2+ chips/ticket/steps
  const [visible, setVisible] = useState(true);
  const [stats, setStats] = useState<PublicStats | null>(null);
  const reduced = useMemo(prefersReducedMotion, []);
  const root = useRef<HTMLDivElement>(null);

  const example = EXAMPLES[index];
  const message = locale === "hi" ? example.message[0] : example.message[1];
  const fullText = message.replace("{PII}", example.pii ?? "");
  const chipStages = example.chips.length;
  const ticketStage = 2 + chipStages;
  const lastStage = ticketStage + STEPS.length;

  useEffect(() => {
    void fetchPublicStats().then(setStats).catch(() => setStats(null));
  }, []);

  useEffect(() => {
    const node = root.current;
    if (!node || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), { threshold: 0.15 });
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  // Restart the animation when the example or language changes.
  useEffect(() => {
    if (reduced) {
      setTyped(Number.MAX_SAFE_INTEGER);
      setStage(lastStage);
      return;
    }
    setTyped(0);
    setStage(0);
  }, [index, locale, reduced, lastStage]);

  useEffect(() => {
    if (reduced || !visible) return;
    let timer: number;
    if (stage === 0) {
      if (typed < fullText.length) {
        timer = window.setTimeout(() => setTyped((n) => n + 1), TYPE_MS);
      } else {
        timer = window.setTimeout(() => setStage(1), 200);
      }
    } else if (stage === 1) {
      timer = window.setTimeout(() => setStage(2), READ_MS);
    } else if (stage < lastStage) {
      timer = window.setTimeout(() => setStage((s) => s + 1), stage < ticketStage ? CHIP_MS : STEP_MS);
    } else {
      timer = window.setTimeout(() => setIndex((i) => (i + 1) % EXAMPLES.length), HOLD_MS);
    }
    return () => window.clearTimeout(timer);
  }, [stage, typed, fullText.length, lastStage, ticketStage, reduced, visible]);

  const shownText = fullText.slice(0, typed);
  const piiStart = example.pii ? message.indexOf("{PII}") : -1;
  const hidePii = example.pii && stage >= 2;
  const renderMessage = () => {
    if (piiStart < 0 || !example.pii) return shownText;
    const before = shownText.slice(0, piiStart);
    const pii = shownText.slice(piiStart, piiStart + example.pii.length);
    const after = shownText.slice(piiStart + example.pii.length);
    return <>
      {before}
      {pii && <span className={`hero-journey__pii${hidePii ? " is-hidden" : ""}`}>
        {hidePii ? t("[फ़ोन छिपाया]", "[phone hidden]") : pii}
      </span>}
      {after}
    </>;
  };
  const stepsDone = Math.max(0, stage - ticketStage);
  const number = (n: number) => n.toLocaleString("en-IN");

  return (
    <div className="hero-journey" ref={root} data-stage={stage} data-testid="hero-journey">
      <div className="hero-journey__card">
        <div className="hero-journey__bar">
          <span className="hero-journey__live"><span aria-hidden="true" />{t("उदाहरण", "Example")}</span>
          <div className="hero-journey__tabs" role="tablist" aria-label={t("शिकायत का तरीका", "How the complaint arrives")}>
            {EXAMPLES.map((item, i) => (
              <button key={item.id} type="button" role="tab" aria-selected={i === index}
                onClick={() => setIndex(i)}>
                <Icon name={item.icon} size={15} />{t(...item.tab)}
              </button>
            ))}
          </div>
        </div>

        <div className="hero-journey__message">
          <span className="hero-journey__avatar" aria-hidden="true"><Icon name={example.icon} size={18} /></span>
          <div>
            <small>{t(...example.channel)}</small>
            {example.id === "photo" && (
              <span className="hero-journey__photo" aria-hidden="true">
                <span className="hero-journey__photo-road" />
                <span className="hero-journey__photo-hole" />
              </span>
            )}
            {example.id === "voice" && (
              <span className="hero-journey__wave" aria-hidden="true">
                {Array.from({ length: 22 }, (_, i) => <i key={i} style={{ animationDelay: `${(i % 7) * 90}ms` }} />)}
              </span>
            )}
            <p lang={locale}>{renderMessage()}{stage === 0 && !reduced && <span className="hero-journey__caret" aria-hidden="true" />}</p>
          </div>
        </div>

        <div className="hero-journey__reader" aria-hidden={stage < 1}>
          <span className="hero-journey__scan" />
          <span className="hero-journey__reader-label">
            <img src="/desk/mark.svg" width={18} height={18} alt="" />
            {stage < 2 ? t("SANKET पढ़ रहा है…", "SANKET is reading…") : t("SANKET ने समझा", "SANKET understood")}
          </span>
        </div>

        <ul className="hero-journey__chips">
          {example.chips.map((chip, i) => (
            <li key={chip.label[1]} data-on={stage >= 2 + i} data-tone={chip.tone}>
              <Icon name={chip.icon} size={16} />
              <span><small>{t(...chip.label)}</small>{t(...chip.value)}</span>
            </li>
          ))}
          <li className="hero-journey__urgency" data-on={stage >= 2}>
            <span><small>{t("तात्कालिकता", "Urgency")}</small>
              <span className="hero-journey__meter" aria-label={`${example.urgency}/5`}>
                {[1, 2, 3, 4, 5].map((n) => <i key={n} data-on={n <= example.urgency} />)}
              </span>
            </span>
          </li>
        </ul>

        <div className="hero-journey__ticket" data-on={stage >= ticketStage}>
          <Icon name="ticket" size={18} />
          <span><small>{t("टिकट नंबर", "Ticket number")}</small><b>{example.ticket}</b></span>
          <span className="hero-journey__stamp">{t("SMS/WhatsApp पर भेजा", "Sent by SMS/WhatsApp")}</span>
        </div>

        <ol className="hero-journey__steps" style={{ ["--done" as string]: stepsDone }}>
          {STEPS.map((step, i) => (
            <li key={step[1]} data-on={i < stepsDone}><span aria-hidden="true" />{t(...step)}</li>
          ))}
        </ol>
      </div>

      <p className="hero-journey__promise"><Icon name="check" size={16} />
        {t("आपकी पुष्टि के बिना कोई शिकायत बंद नहीं होती।", "No complaint is closed until you confirm the fix.")}
      </p>

      {stats && stats.total > 0 && (
        <dl className="hero-journey__stats" data-testid="hero-stats">
          <div><dt>{t("शिकायतें", "Complaints")}</dt><dd>{number(stats.total)}</dd></div>
          <div><dt>{t("ज़िले", "Districts")}</dt><dd>{number(stats.districts)}</dd></div>
          <div><dt>{t("नागरिक ने पुष्टि कर बंद कीं", "Closed after citizen confirmed")}</dt><dd>{number(stats.closed_with_citizen_confirmation)}</dd></div>
        </dl>
      )}
    </div>
  );
}
