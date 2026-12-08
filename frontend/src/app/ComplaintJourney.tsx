import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Icon, type IconName } from "@/components/Icon";
import { FILING_FEATURES } from "@/content/citizen-features";
import { useLocale } from "@/lib/locale";

function FlowStep({ icon, id, title, description, children }: {
  icon: IconName;
  id?: string;
  title: string;
  description: string;
  children?: ReactNode;
}) {
  return (
    <li className="desk-flow-step" id={id} tabIndex={id ? -1 : undefined}>
      <span className="desk-step-icon"><Icon name={icon} /></span>
      <div className="desk-flow-copy">
        <h3>{title}</h3>
        <p>{description}</p>
        {children}
      </div>
    </li>
  );
}

export function ComplaintJourney() {
  const { t } = useLocale();
  const [example, setExample] = useState<"direct" | "review">("direct");

  return (
    <section className="wrap desk-journey" id="journey" tabIndex={-1} aria-labelledby="journey-title">
      <div className="desk-journey-heading">
        <h2 id="journey-title">{t("शिकायत से समाधान तक", "From complaint to resolution")}</h2>
        <p>{t("देखें आपकी शिकायत किसके पास जाती है और हर चरण में आप क्या कर सकते हैं।",
          "See who handles your complaint at each stage and what you can do next.")}</p>
      </div>

      <div className="desk-journey-layout">
        <ol className="desk-flow" aria-label={t("शिकायत का क्रम", "Complaint flowchart")}>
          <FlowStep icon="ticket" title={t("शिकायत दर्ज होती है", "Your complaint is received")}
            description={t("समस्या और उसकी जगह बताकर शिकायत भेजें। रसीद पर मिला टिकट नंबर संभालकर रखें। इसी से आगे की स्थिति दिखेगी।",
              "Send a description and the location. Keep the ticket number on your receipt to follow its progress.")} />

          <FlowStep icon="route" title={t("सही विभाग तय होता है", "The right department is identified")}
            description={t("संकेत समस्या और जगह की जानकारी से तय करता है कि शिकायत कहाँ भेजनी है।",
              "SANKET checks the issue and location to decide where to send the complaint.")}>
            <ul className="desk-flow-branches">
              <li><h4>{t("सीधे विभाग को", "Sent to the department")}</h4>
                <p>{t("जानकारी से विभाग स्पष्ट है तो शिकायत उसकी सूची में पहुँचती है।", "When the details point to a department, the complaint goes to its queue.")}</p></li>
              <li><h4>{t("पहले अधिकारी की समीक्षा", "Officer review first")}</h4>
                <p>{t("विभाग स्पष्ट न हो या सुरक्षा का संकेत हो, तो अधिकारी पहले शिकायत देखते हैं और विभाग तय करते हैं।",
                  "If the department is unclear or there is a safety concern, an officer reviews the complaint and assigns it.")}</p></li>
            </ul>
          </FlowStep>

          <FlowStep icon="building" id="journey-department" title={t("विभाग शिकायत पर काम करता है", "The department acts on the complaint")}
            description={t("टिकट से ज़िला, विभाग, समय-सीमा और कार्रवाई का क्रम देखें। समय-सीमा पार होने पर शिकायत वरिष्ठ अधिकारी तक भेजी जा सकती है।",
              "Use your ticket to see the district, department, deadline and progress. Overdue complaints can be escalated to a senior officer.")} />

          <FlowStep icon="message" title={t("विभाग समाधान की सूचना देता है", "The department reports a fix")}
            description={t("अधिकारी का जवाब स्थिति पेज पर पढ़ें। आपकी पुष्टि आने तक शिकायत खुली रहती है।",
              "Read the officer’s reply on the tracking page. The complaint stays open while it is awaiting your confirmation.")} />

          <FlowStep icon="check" title={t("आप समाधान पर जवाब देते हैं", "You respond to the fix")}
            description={t("बताएँ कि दिक्कत हल हुई या अभी बाकी है। ज़रूरत होने पर पहले मोबाइल नंबर सत्यापित करें।",
              "Tell us whether the issue was fixed. Verify your mobile number first if the tracking page asks you to.")}>
            <ul className="desk-flow-branches desk-flow-outcomes">
              <li><h4>{t("हाँ, हल हो गई", "Yes, the issue is fixed")}</h4>
                <p>{t("आपकी पुष्टि के बाद शिकायत बंद होती है।", "Your confirmation closes the complaint.")}</p></li>
              <li><h4>{t("नहीं, समस्या बाकी है", "No, the issue remains")}</h4>
                <p>{t("कारण बताने पर शिकायत फिर खुलती है और विभाग के पास जाती है।", "Give a reason to reopen the complaint and send it back to the department.")}</p>
                <Link className="guide-link" to="#journey-department"><Icon name="refresh" />{t("वापस विभाग वाले चरण पर", "Back to the department step")}</Link>
              </li>
            </ul>
          </FlowStep>
        </ol>

        <div className="desk-journey-tools">
          <section className="desk-journey-tool" aria-labelledby="journey-example-title">
            <h3 id="journey-example-title">{t("एक उदाहरण देखें", "Follow an example")}</h3>
            <p>{t("मान लें कि आपके इलाके का हैंडपंप बंद है।", "Say the handpump in your neighbourhood has stopped working.")}</p>
            <div className="desk-example-options" role="group" aria-label={t("उदाहरण की जानकारी चुनें", "Choose the details in the example")}>
              <button type="button" aria-pressed={example === "direct"} onClick={() => setExample("direct")}>
                {t("जगह स्पष्ट है", "Location provided")}
              </button>
              <button type="button" aria-pressed={example === "review"} onClick={() => setExample("review")}>
                {t("जानकारी कम है", "Details unclear")}
              </button>
            </div>
            <p className="desk-example-result" aria-live="polite">{example === "direct"
              ? t("गाँव और हैंडपंप की जगह लिखने से शिकायत सही ज़िले के जल विभाग तक पहुँच सकती है।",
                "Naming the village and pump location can help send the complaint to the water department in the right district.")
              : t("अगर उपलब्ध जानकारी से ज़िम्मेदार विभाग तय नहीं हो पाता, तो अधिकारी शिकायत की समीक्षा करते हैं।",
                "If the available information does not identify a responsible department, an officer reviews the complaint.")}</p>
            <Link className="guide-link" to="/intake?template=water"><Icon name="pen" />{t("पानी की शिकायत दर्ज करें", "Report a water issue")}</Link>
          </section>

          <section className="desk-journey-tool" aria-labelledby="journey-filing-title">
            <h3 id="journey-filing-title">{t("शिकायत कैसे दर्ज करें?", "How can I file?")}</h3>
            <ul className="desk-journey-links">
              {FILING_FEATURES.map(({ icon, title, description, to }) => <li key={to}>
                <Link to={to}>
                  <Icon name={icon} /><span><strong>{t(...title)}</strong><span>{t(...description)}</span></span><Icon name="arrow" />
                </Link>
              </li>)}
            </ul>
          </section>

          <section className="desk-journey-tool" aria-labelledby="journey-ticket-title">
            <h3 id="journey-ticket-title">{t("टिकट पहले से है?", "Already have a ticket?")}</h3>
            <p>{t("स्थिति देखें, मेरी शिकायतें खोलें या सहायक से अगला कदम पूछें।",
              "Check progress, open My complaints, or ask Sahayak what happens next.")}</p>
            <div className="desk-journey-actions">
              <Link className="guide-link" to="#track"><Icon name="search" />{t("टिकट की स्थिति", "Track a ticket")}</Link>
              <Link className="guide-link" to="/my-complaints"><Icon name="ticket" />{t("मेरी शिकायतें", "My complaints")}</Link>
              <Link className="guide-link" to="/sahayak"><Icon name="message" />{t("सहायक से पूछें", "Ask Sahayak")}</Link>
            </div>
          </section>
        </div>
      </div>
    </section>
  );
}
