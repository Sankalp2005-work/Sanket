import { useEffect, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { Icon, type IconName } from "@/components/Icon";
import { InstallAppButton } from "@/components/InstallAppButton";
import { VideoShowcase } from "@/components/VideoShowcase";
import { useLocale } from "@/lib/locale";
import "./help.css";

/**
 * The user guide: every citizen and officer task, step by step, with a screenshot. The same
 * content is in docs/USER_MANUAL.md for printing (e.g. for CSC operators).
 */
interface Section {
  id: string;
  icon: IconName;
  title: [string, string];
  group: "citizen" | "channels" | "officer";
}

const SECTIONS: Section[] = [
  { id: "start", icon: "sparkle", title: ["शुरुआत", "Getting started"], group: "citizen" },
  { id: "videos", icon: "play", title: ["वीडियो", "Walkthrough videos"], group: "citizen" },
  { id: "file", icon: "pen", title: ["शिकायत दर्ज करें", "File a complaint"], group: "citizen" },
  { id: "receipt", icon: "ticket", title: ["रसीद और टिकट नंबर", "Receipt and ticket number"], group: "citizen" },
  { id: "track", icon: "search", title: ["स्थिति देखें", "Track your complaint"], group: "citizen" },
  { id: "my-complaints", icon: "ticket", title: ["मेरी शिकायतें", "My complaints"], group: "citizen" },
  { id: "verify", icon: "lock", title: ["मोबाइल नंबर सत्यापन", "Verify your number"], group: "citizen" },
  { id: "confirm", icon: "check", title: ["पुष्टि करें या फिर खोलें", "Confirm or reopen"], group: "citizen" },
  { id: "sahayak", icon: "sparkle", title: ["सहायक", "Sahayak"], group: "citizen" },
  { id: "whatsapp", icon: "message", title: ["WhatsApp", "WhatsApp"], group: "channels" },
  { id: "phone", icon: "phone", title: ["फ़ोन 1076", "Phone 1076"], group: "channels" },
  { id: "csc", icon: "store", title: ["जन सेवा केंद्र (CSC)", "Common Service Centres"], group: "channels" },
  { id: "qr", icon: "qr", title: ["QR पोस्टर", "QR posters"], group: "channels" },
  { id: "safety", icon: "shield", title: ["सुरक्षा और गोपनीयता", "Safety and privacy"], group: "channels" },
  { id: "officers", icon: "user", title: ["अधिकारियों के लिए", "For officers"], group: "officer" },
  { id: "troubleshooting", icon: "help", title: ["समस्या आने पर", "Troubleshooting"], group: "officer" },
];

function Figure({ src, alt, caption }: { src: string; alt: string; caption: string }) {
  return (
    <figure className="help-figure">
      <img src={src} alt={alt} loading="lazy" decoding="async" width={780} height={520} />
      <figcaption>{caption}</figcaption>
    </figure>
  );
}

function Steps({ items }: { items: ReactNode[] }) {
  return <ol className="help-steps">{items.map((item, index) => <li key={index}>{item}</li>)}</ol>;
}

function Note({ tone = "info", children }: { tone?: "info" | "warn"; children: ReactNode }) {
  return <p className={`help-note help-note--${tone}`}><Icon name={tone === "warn" ? "alert" : "help"} size={18} /> <span>{children}</span></p>;
}

export default function HelpPage() {
  const { t } = useLocale();
  const { hash, search } = useLocation();
  const videoId = new URLSearchParams(search).get("video") ?? undefined;
  const [wide] = useState(() => typeof window === "undefined" || window.matchMedia("(min-width: 901px)").matches);

  useEffect(() => {
    if (!hash) return;
    const target = document.getElementById(hash.slice(1));
    if (target) requestAnimationFrame(() => target.scrollIntoView({ block: "start" }));
  }, [hash]);

  const groups: [Section["group"], string][] = [
    ["citizen", t("नागरिक", "Citizens")],
    ["channels", t("अन्य रास्ते", "Other channels")],
    ["officer", t("अधिकारी व सहायता", "Officers & help")],
  ];
  const head = (id: string) => {
    const section = SECTIONS.find((item) => item.id === id)!;
    return (
      <h2 className="help-section-title">
        <span className="ui-icon-badge"><Icon name={section.icon} size={20} /></span>
        {t(section.title[0], section.title[1])}
      </h2>
    );
  };

  return (
    <div className="help">
      <header className="ui-page-head help-head">
        <span className="ui-eyebrow"><Icon name="book" size={16} /> {t("उपयोग पुस्तिका", "User guide")}</span>
        <h1>{t("SANKET का उपयोग कैसे करें", "How to use SANKET")}</h1>
        <p>{t("शिकायत दर्ज करने से लेकर समाधान की पुष्टि तक, हर क़दम चित्रों के साथ। जो हिस्सा चाहिए, बाईं सूची से सीधे वहाँ जाएँ।",
              "Every step from filing a complaint to confirming the fix, with pictures. Jump straight to the part you need from the list.")}</p>
      </header>

      <div className="help-layout">
        <nav className="help-toc" aria-label={t("पुस्तिका की सूची", "Guide contents")}>
          <details open={wide}>
            <summary>{t("इस पुस्तिका में", "In this guide")}</summary>
            {groups.map(([group, label]) => (
              <div key={group}>
                <p>{label}</p>
                <ul>
                  {SECTIONS.filter((section) => section.group === group).map((section) => (
                    <li key={section.id}><a href={`#${section.id}`}>{t(section.title[0], section.title[1])}</a></li>
                  ))}
                </ul>
              </div>
            ))}
          </details>
        </nav>

        <div className="help-content">
          <section id="start" className="help-section">
            {head("start")}
            <p>{t("SANKET उत्तर प्रदेश के नागरिकों की शिकायत सही विभाग तक पहुँचाता है, उसकी प्रगति दिखाता है और तभी बंद होने देता है जब आप पुष्टि करें कि समस्या हल हो गई।",
                  "SANKET takes a citizen’s complaint to the right department in Uttar Pradesh, shows its progress, and lets it close only when you confirm the problem is fixed.")}</p>
            <ul className="help-checklist">
              <li>{t("आपको विभाग चुनने की ज़रूरत नहीं।", "You don’t need to pick a department.")}</li>
              <li>{t("हिन्दी, अवधी, भोजपुरी, उर्दू या अंग्रेज़ी में लिखें या बोलें।", "Write or speak in Hindi, Awadhi, Bhojpuri, Urdu or English.")}</li>
              <li>{t("मोबाइल नंबर देना वैकल्पिक है।", "A mobile number is optional.")}</li>
              <li>{t("ऊपर “English / हिन्दी” बटन से भाषा बदलें।", "Switch language with the “English / हिन्दी” button at the top.")}</li>
            </ul>
            <InstallAppButton />
            <Note tone="warn">{t("किसी की जान या सुरक्षा को तुरंत ख़तरा हो, जैसे आग, दुर्घटना या हिंसा, तो यहाँ नहीं, सीधे 112 पर कॉल करें।",
                                  "If someone’s life or safety is at risk right now, such as a fire, accident or violence, call 112 instead of filing here.")}</Note>
          </section>

          <section id="videos" className="help-section">
            {head("videos")}
            <VideoShowcase key={videoId} audience="citizen" initialId={videoId} />
          </section>

          <section id="file" className="help-section">
            {head("file")}
            <p>{t("तीन तरीके हैं: लिखकर, बोलकर या फ़ोटो से। सबसे आसान है टेम्पलेट से शुरू करना।", "There are three ways: text, voice or photo. The easiest is to start from a template.")}</p>
            <Steps items={[
              t("मुखपृष्ठ पर “किस बारे में शिकायत है?” में से समस्या चुनें, या “शिकायत दर्ज करें” दबाएँ।", "On the home page, pick the problem under “What is the problem about?”, or press “File a complaint”."),
              t("टेम्पलेट में [ ] वाली जगहें अपनी जानकारी से भरें। “अगली खाली जगह” बटन अगली जगह चुन देता है।", "Fill the [ ] blanks in the template with your details. The “Next blank” button selects the next one."),
              t("साफ़ लिखें: क्या समस्या है, कहाँ (गाँव/मोहल्ला, ज़िला) और कब से। जितनी ठोस जानकारी, उतनी जल्दी कार्रवाई।", "Be specific: what the problem is, where (village or locality, district) and since when. The more concrete, the faster the action."),
              t("नीचे “आपकी शिकायत कहाँ जाएगी” में देखें कि विभाग और ज़िला सही पहचाने गए।", "Check under “Where it will go” that the department and district were recognised."),
              t("चाहें तो मोबाइल नंबर डालें और सहमति का बॉक्स चुनें, ताकि रसीद और अपडेट WhatsApp या SMS पर मिलें।", "Optionally add your mobile number and tick the consent box to get the receipt and updates on WhatsApp or SMS."),
              t("“शिकायत भेजें” दबाएँ।", "Press “Submit”."),
            ]} />
            <Figure src="/manual/intake.jpg" alt={t("शिकायत फ़ॉर्म, टेम्पलेट भरा हुआ", "The complaint form with a template filled in")}
              caption={t("टेम्पलेट से भरी शिकायत और नीचे विभाग का अनुमान।", "A complaint started from a template, with the department preview below.")} />
            <div className="help-cards">
              <div><strong><Icon name="mic" size={18} /> {t("बोलकर", "By voice")}</strong><span>{t("“बोलकर” चुनें, माइक्रोफ़ोन की अनुमति दें और अपनी बोली में बोलें। भेजने से पहले लिखा हुआ पढ़कर सुधार सकते हैं।", "Choose “Voice”, allow the microphone and speak in your dialect. You can read and correct the text before sending.")}</span></div>
              <div><strong><Icon name="camera" size={18} /> {t("फ़ोटो से", "By photo")}</strong><span>{t("“फ़ोटो” चुनें, समस्या की साफ़ फ़ोटो लें और एक लाइन में जगह लिखें।", "Choose “Photo”, take a clear picture of the problem and add one line with the place.")}</span></div>
            </div>
          </section>

          <section id="receipt" className="help-section">
            {head("receipt")}
            <p>{t("भेजते ही रसीद दिखती है। उसमें टिकट नंबर (जैसे SANKET-2026-A3F9C1), विभाग, समय-सीमा और अंकों वाला फ़ोन कोड होता है (1076 पर काम आता है)।",
                  "A receipt appears as soon as you submit. It has the ticket number (like SANKET-2026-A3F9C1), the department, the deadline and a numeric phone code (used on 1076).")}</p>
            <Figure src="/manual/receipt.jpg" alt={t("रसीद में टिकट नंबर", "The receipt with the ticket number")}
              caption={t("रसीद: टिकट नंबर संभालकर रखें या स्क्रीनशॉट ले लें।", "The receipt: keep the ticket number or take a screenshot.")} />
            <Note>{t("टिकट नंबर से कोई आपकी निजी जानकारी नहीं देख सकता: स्थिति पेज पर नाम, नंबर या शिकायत का पूरा पाठ नहीं दिखता।",
                     "The ticket number does not reveal your personal details: the tracking page never shows your name, number or full complaint text.")}</Note>
          </section>

          <section id="track" className="help-section">
            {head("track")}
            <Steps items={[
              t("ऊपर “स्थिति देखें” खोलें या मुखपृष्ठ पर टिकट नंबर डालें।", "Open “Track” at the top or enter the ticket number on the home page."),
              t("देखें कि शिकायत किस चरण में है, किस विभाग के पास है और समय-सीमा कब तक है।", "See the stage, which department has it, and the deadline."),
              t("“क्या हुआ” में हर बदलाव का समय लिखा होता है।", "“What happened” lists every change with its time."),
            ]} />
            <Figure src="/manual/track.jpg" alt={t("शिकायत की स्थिति का पेज", "The tracking page")}
              caption={t("स्थिति पेज: चरण, विभाग, समय-सीमा और अब तक क्या हुआ।", "Tracking page: stage, department, deadline and history.")} />
            <table className="help-table">
              <caption>{t("चरणों का मतलब", "What the stages mean")}</caption>
              <thead><tr><th scope="col">{t("चरण", "Stage")}</th><th scope="col">{t("मतलब", "Meaning")}</th></tr></thead>
              <tbody>
                <tr><td>{t("विभाग को भेजी गई", "Sent to the department")}</td><td>{t("शिकायत सही विभाग और ज़िले के पास है।", "The right department and district have it.")}</td></tr>
                <tr><td>{t("अधिकारी समीक्षा में", "With an officer for review")}</td><td>{t("विभाग पक्का नहीं था, इसलिए एक अधिकारी जाँच रहे हैं। यह सामान्य है।", "The department was not certain, so an officer is checking. This is normal.")}</td></tr>
                <tr><td>{t("आपकी पुष्टि की प्रतीक्षा", "Awaiting your confirmation")}</td><td>{t("विभाग ने समाधान बताया है। अब आप बताएँ कि हल हुआ या नहीं।", "The department reports a fix. Now you say whether it is solved.")}</td></tr>
                <tr><td>{t("फिर से खोली गई", "Reopened")}</td><td>{t("आपने बताया कि हल नहीं हुआ; शिकायत फिर विभाग के पास है।", "You said it was not fixed; it is back with the department.")}</td></tr>
                <tr><td>{t("बंद", "Closed")}</td><td>{t("आपकी पुष्टि के बाद बंद हुई।", "Closed after your confirmation.")}</td></tr>
              </tbody>
            </table>
          </section>

          <section id="my-complaints" className="help-section">
            {head("my-complaints")}
            <Steps items={[
              t("शिकायत की रसीद या स्थिति पेज से टिकट इस डिवाइस पर सेव कर सकते हैं।", "Save a ticket to this device from the receipt or tracking page."),
              t("‘मेरी शिकायतें’ में एक टिकट डालें और उस शिकायत पर अपना मोबाइल सत्यापित करें।", "In ‘My complaints’, enter one ticket and verify your mobile on that complaint."),
              t("उसी नंबर पर सत्यापित शिकायतें दिखेंगी। साझा फ़ोन पर सत्र समाप्त करें और सेव टिकट हटा दें।", "Complaints verified under that number will appear. On a shared phone, sign out and remove any saved tickets."),
            ]} />
            <Link className="ui-link-arrow" to="/my-complaints">{t("मेरी शिकायतें खोलें", "Open My complaints")} <Icon name="arrow" size={16} /></Link>
          </section>

          <section id="verify" className="help-section">
            {head("verify")}
            <p>{t("पुष्टि करने, शिकायत दोबारा खोलने या नई जानकारी जोड़ने से पहले यह जाँचना ज़रूरी है कि आप ही शिकायतकर्ता हैं।",
                  "Before confirming, reopening or adding details, SANKET checks that you are the person who filed.")}</p>
            <Steps items={[
              t("स्थिति पेज पर “मोबाइल नंबर सत्यापन” में अपना नंबर डालें।", "On the tracking page, enter your number under “Verify your mobile number”."),
              t("चुनें कि कोड WhatsApp पर चाहिए या SMS पर, और सहमति का बॉक्स चुनें।", "Choose WhatsApp or SMS for the code and tick the consent box."),
              t("“कोड भेजें” दबाएँ, आया हुआ 6 अंकों का कोड डालें और “सत्यापित करें” दबाएँ।", "Press “Send code”, enter the 6-digit code you receive and press “Verify”."),
            ]} />
            <Note tone="warn">{t("यह कोड केवल इसी पेज पर डालें। कोई अधिकारी, सहायक या कॉल करने वाला कभी कोड नहीं माँगेगा।",
                                  "Enter this code only on this page. No officer, assistant or caller will ever ask you for it.")}</Note>
          </section>

          <section id="confirm" className="help-section">
            {head("confirm")}
            <Steps items={[
              t("जब स्थिति “आपकी पुष्टि की प्रतीक्षा” हो, विभाग का जवाब पढ़ें।", "When the stage is “Awaiting your confirmation”, read the department’s reply."),
              t("समस्या हल हो गई हो तो “हाँ, हल हो गई” दबाएँ: शिकायत बंद हो जाएगी।", "If it is fixed, press “Yes, solved”: the complaint closes."),
              t("हल न हुई हो तो “नहीं” दबाएँ, कारण चुनें (जैसे “मौके पर कोई नहीं आया”) और “शिकायत फिर से खोलें” दबाएँ।", "If not, press “No”, pick a reason (like “No one visited the site”) and press “Reopen complaint”."),
            ]} />
            <Figure src="/manual/confirm.jpg" alt={t("पुष्टि का सवाल", "The confirmation question")}
              caption={t("“क्या आपकी समस्या हल हो गई?” हाँ या नहीं।", "“Is your problem solved?” Yes or no.")} />
            <Note>{t("दोबारा खोली गई शिकायत बार-बार खुलने पर ऊपर के अधिकारी तक पहुँचती है।", "A complaint that is reopened again escalates to a senior officer.")}</Note>
          </section>

          <section id="sahayak" className="help-section">
            {head("sahayak")}
            <p>{t("सहायक आपकी शिकायत की स्थिति बताता है। आप हिन्दी या अंग्रेज़ी में लिखकर पूछ सकते हैं।", "Ask Sahayak about the status of your complaint. You can type in Hindi or English.")}</p>
            <Steps items={[
              t("“सहायक” खोलें और टिकट नंबर डालें।", "Open “Sahayak” and enter your ticket number."),
              t("“सहायक से बात करें” दबाएँ। बोलें या लिखें, जैसे “कब तक हल होगी?” या “आगे क्या होगा?”", "Press “Talk to Sahayak”. Speak or type, e.g. “When will it be fixed?” or “What happens next?”"),
              t("कोई नई जानकारी बताएँ (जैसे “अब पानी गंदा भी आ रहा है”), तो वह अधिकारी तक जुड़ जाती है।", "If you share a new detail (like “the water is also dirty now”), it is added for the officer."),
            ]} />
            <Figure src="/manual/sahayak.jpg" alt={t("सहायक पेज", "The Sahayak page")}
              caption={t("सहायक: अपनी शिकायत के बारे में बोलकर पूछें।", "Sahayak: ask about your complaint by voice.")} />
          </section>

          <section id="whatsapp" className="help-section">
            {head("whatsapp")}
            <p>{t("जहाँ संकेत की व्हाट्सऐप सेवा उपलब्ध है, वहाँ स्थिति पेज से उसे खोलें। मोबाइल नंबर जोड़कर और सहमति देकर अपडेट पा सकते हैं।",
                  "If SANKET's WhatsApp service is available, open it from your tracking page. Link your mobile number and opt in to receive updates.")}</p>
            <table className="help-table help-table--commands">
              <thead><tr><th scope="col">{t("भेजें", "Send")}</th><th scope="col">{t("क्या होगा", "What it does")}</th></tr></thead>
              <tbody>
                <tr><td><code>START SANKET-2026-…</code></td><td>{t("पुरानी शिकायत इस नंबर से जोड़ें", "Link an existing complaint to this number")}</td></tr>
                <tr><td><code>STATUS</code> / <code>स्थिति</code></td><td>{t("अभी की स्थिति", "Current stage")}</td></tr>
                <tr><td><code>1</code> / <code>2</code></td><td>{t("समाधान के बाद: 1 = हल हुई, 2 = नहीं हुई", "After a fix: 1 = solved, 2 = not solved")}</td></tr>
                <tr><td><code>CODE</code></td><td>{t("वेब पेज के लिए सत्यापन कोड", "A verification code for the web page")}</td></tr>
                <tr><td><code>STOP</code></td><td>{t("अपडेट बंद करें", "Stop updates")}</td></tr>
                <tr><td><code>DELETE</code></td><td>{t("अपना नंबर हटाएँ", "Erase your number")}</td></tr>
              </tbody>
            </table>
          </section>

          <section id="phone" className="help-section">
            {head("phone")}
            <p>{t("जनसुनवाई सहायता के लिए 1076 पर कॉल करें। नीचे दिए फ़ोन विकल्प संकेत के परीक्षण नंबर पर उपलब्ध हैं।",
                  "Call 1076 for public grievance assistance. The menu below is available on the SANKET test phone line.")}</p>
            <Steps items={[
              t("नई शिकायत के लिए 1 दबाएँ और हैश (#), फिर अपनी समस्या बोलें।", "For a new complaint press 1 then hash (#), and speak your problem."),
              t("पुरानी शिकायत के लिए रसीद पर लिखा फ़ोन कोड डायल करें और हैश दबाएँ।", "For an existing complaint, dial the phone code from your receipt and press hash."),
              t("समाधान के बाद: हल हुई तो 1, नहीं हुई तो 2, कुछ पूछना हो तो 3 दबाएँ।", "After a fix: press 1 if solved, 2 if not, 3 to ask something."),
            ]} />
          </section>

          <section id="csc" className="help-section">
            {head("csc")}
            <p>{t("जिनके पास स्मार्टफ़ोन या इंटरनेट नहीं है, उनके लिए CSC संचालक शिकायत भर सकते हैं।", "CSC operators can file for people without a smartphone or internet.")}</p>
            <Steps items={[
              t("नागरिक से समस्या, जगह और कब से, उसी की भाषा में पूछें और वैसे ही लिखें।", "Ask the citizen what, where and since when, in their language, and write it as they say it."),
              t("मोबाइल नंबर वाले हिस्से में “CSC / सहायक द्वारा भरी गई” चुनें और नागरिक का नंबर डालें, उनकी सहमति से।", "In the mobile number section, tick “Filed by a CSC operator” and enter the citizen’s number, with their consent."),
              t("रसीद का टिकट नंबर और फ़ोन कोड लिखकर नागरिक को दें।", "Write the ticket number and phone code on paper for the citizen."),
            ]} />
            <Note>{t("टिकट नंबर से नागरिक ऑनलाइन स्थिति देख सकते हैं। फ़ोन कोड संकेत की फ़ोन सेवा के लिए है।", "Citizens can track online with the ticket number. The phone code is for SANKET's phone service.")}</Note>
          </section>

          <section id="qr" className="help-section">
            {head("qr")}
            <p>{t("पंचायत भवन, वार्ड कार्यालय या स्कूल पर लगे SANKET पोस्टर का QR कोड फ़ोन के कैमरे से स्कैन करें। फ़ॉर्म खुलेगा जिसमें ज़िला और वार्ड पहले से भरे होंगे।",
                  "Scan the QR code on a SANKET poster at a panchayat building, ward office or school with your phone camera. The form opens with the district and ward already filled in.")}</p>
          </section>

          <section id="safety" className="help-section">
            {head("safety")}
            <ul className="help-checklist">
              <li>{t("आधार नंबर, बैंक जानकारी या OTP शिकायत में न लिखें। गलती से लिख दें तो भी SANKET उसे अपने आप छिपा देता है।", "Do not write Aadhaar, bank details or an OTP in the complaint. If you do by mistake, SANKET hides it automatically.")}</li>
              <li>{t("आपका मोबाइल नंबर एन्क्रिप्ट करके रखा जाता है। इसका उपयोग सत्यापन, जुड़ी शिकायतें दिखाने और आपकी सहमति से संदेश भेजने के लिए होता है।", "Your mobile number is encrypted. It is used for verification, showing linked complaints and sending messages with your consent.")}</li>
              <li>{t("WhatsApp पर DELETE भेजकर या स्थिति पेज से अपना नंबर कभी भी हटा सकते हैं।", "You can erase your number at any time by sending DELETE on WhatsApp or from the tracking page.")}</li>
            </ul>
            <Link className="ui-link-arrow" to="/privacy">{t("पूरी गोपनीयता सूचना", "Full privacy notice")} <Icon name="arrow" size={16} /></Link>
          </section>

          <section id="officers" className="help-section">
            {head("officers")}
            <p>{t("अधिकारी कार्यक्षेत्र में प्रवेश के लिए विभाग से मिली अधिकारी कुंजी चाहिए। हर कार्रवाई आपके नाम से ऑडिट में दर्ज होती है।",
                  "The officer workspace needs the officer key issued by your department. Every action is recorded in the audit log under your name.")}</p>
            <div className="help-video"><VideoShowcase audience="officer" /></div>
            <Steps items={[
              t("शिकायत सूची: “अधिकारी समीक्षा वाली शिकायतें पहले दिखाएँ” चालू रखें। फ़िल्टर से विभाग, ज़िला, स्थिति या तात्कालिकता चुनें।", "Complaint queue: keep “Show review cases first” on. Filter by department, district, status or urgency."),
              t("शिकायत खोलें: AI ने कौन-सा विभाग क्यों सुझाया, कितना भरोसा है, और दूसरी कुंजी (Sentinel) क्या कहती है, यह देखें।", "Open a complaint: see which department the AI suggested, why, how confident it is, and what the second key (Sentinel) says."),
              t("विभाग गलत हो तो सही विभाग और कारण चुनकर सहेजें। पुराना AI रिकॉर्ड मिटता नहीं।", "If the department is wrong, choose the right one and a reason, and save. The original AI record is kept."),
              t("समाधान दर्ज करें: क्या किया, कब, किसने। ठोस जवाब हरा दिखता है; “resolved” जैसा अधूरा जवाब लाल।", "Record the resolution: what was done, when and by whom. A specific reply shows green; a vague “resolved” shows red."),
              t("“अनुवर्ती कार्रवाई” पेज पर समय-सीमा पार, बढ़ाई गई और नागरिक की पुष्टि बाकी शिकायतें देखें।", "On “Follow-ups”, see complaints past the deadline, escalated, or awaiting the citizen."),
            ]} />
            <Figure src="/manual/officer-queue.jpg" alt={t("अधिकारी शिकायत सूची", "The officer complaint queue")}
              caption={t("शिकायत सूची: समीक्षा वाली शिकायतें सबसे ऊपर।", "Complaint queue: review cases first.")} />
            <Figure src="/manual/officer-detail.jpg" alt={t("शिकायत का विवरण", "A complaint’s detail page")}
              caption={t("विवरण: AI का तर्क, विभाग बदलना और समाधान।", "Detail: the AI’s reasoning, changing the department and the resolution.")} />
            <Note>{t("अधिकारी शिकायत बंद नहीं कर सकते। केवल नागरिक की पुष्टि से शिकायत बंद होती है।", "Officers cannot close a complaint. Only the citizen’s confirmation closes it.")}</Note>
          </section>

          <section id="troubleshooting" className="help-section">
            {head("troubleshooting")}
            <dl className="help-faq">
              <dt>{t("“यह टिकट नंबर नहीं मिला”", "“Ticket not found”")}</dt>
              <dd>{t("नंबर में अक्षर और अंक दोबारा जाँचें (O और 0 का फ़र्क)। फिर भी न मिले तो 1076 पर पूछें।", "Re-check letters and digits (O versus 0). If it still fails, ask on 1076.")}</dd>
              <dt>{t("माइक्रोफ़ोन काम नहीं कर रहा", "The microphone does not work")}</dt>
              <dd>{t("ब्राउज़र को माइक्रोफ़ोन की अनुमति दें, या “लिखकर” चुनें।", "Allow microphone access in the browser, or choose “Text”.")}</dd>
              <dt>{t("कोड नहीं आया", "The code did not arrive")}</dt>
              <dd>{t("एक मिनट रुककर फिर भेजें, या WhatsApp की जगह SMS चुनें।", "Wait a minute and resend, or choose SMS instead of WhatsApp.")}</dd>
              <dt>{t("इंटरनेट नहीं है", "No internet")}</dt>
              <dd>{t("1076 पर कॉल करें या नज़दीकी जन सेवा केंद्र जाएँ।", "Call 1076 or visit a nearby Common Service Centre.")}</dd>
            </dl>
          </section>
        </div>
      </div>
    </div>
  );
}
