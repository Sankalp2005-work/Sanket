import { Link } from "react-router-dom";
import { Icon, type IconName } from "@/components/Icon";
import { useLocale } from "@/lib/locale";
import "./future.css";

type Status = "new" | "live" | "demo";
type Bi = readonly [hi: string, en: string];

interface Feature {
  icon: IconName;
  title: Bi;
  body: Bi;
  status: Status;
  to?: string;
  tryIt?: Bi;
}

interface Group {
  id: string;
  title: Bi;
  lead: Bi;
  items: Feature[];
}

const STATUS: Record<Status, Bi> = {
  new: ["नया", "New"],
  live: ["चालू", "Live"],
  demo: ["डेमो में", "In the demo"],
};

/** Everything SANKET offers today, grouped by who it helps. */
const TODAY: Group[] = [
  {
    id: "no-internet",
    title: ["बिना इंटरनेट, किसी भी फ़ोन से", "Any phone, no internet"],
    lead: ["जो लोग वेबसाइट नहीं चलाते, उनके लिए पूरा काम फ़ोन पर।", "For people who do not use websites, everything works on a phone."],
    items: [
      {
        icon: "phone", status: "new", to: "/demo/phone", tryIt: ["कॉल आज़माएँ", "Try the call"],
        title: ["काम पूरा होते ही AI कॉल", "AI call the moment work is done"],
        body: ["अधिकारी के \"हल हुआ\" दबाते ही संकेत नागरिक को कॉल करता है। \"हाँ, ठीक हो गया\" बोलें तो शिकायत बंद, \"नहीं\" बोलें तो फिर खुलेगी।",
          "When the officer clicks Resolved, SANKET calls the citizen. Say \"yes, fixed\" and it closes; say \"no\" and it reopens."],
      },
      {
        icon: "mic", status: "live", to: "/demo/phone", tryIt: ["हेल्पलाइन आज़माएँ", "Try the helpline"],
        title: ["बोलकर शिकायत, फ़ोन कोड", "Speak your complaint, get a phone code"],
        body: ["कॉल करें और अपनी समस्या बोलें। संकेत पढ़कर सुनाता है, 1 दबाने पर दर्ज करता है और अंकों वाला फ़ोन कोड दो बार बताता है।",
          "Call and speak the problem. SANKET reads it back, files it on 1 and says a numeric phone code twice."],
      },
      {
        icon: "phone", status: "demo", to: "/demo/whatsapp?channel=sms", tryIt: ["मिस्ड कॉल दें", "Give a missed call"],
        title: ["मिस्ड कॉल पर वापसी कॉल", "Missed call, we call back"],
        body: ["नागरिक का एक पैसा नहीं लगता। मिस्ड कॉल पर संकेत वापस कॉल करता है या SMS से स्थिति भेजता है।",
          "Costs the citizen nothing. A missed call gets a call back, or the status by SMS."],
      },
      {
        icon: "message", status: "demo", to: "/demo/whatsapp?channel=sms", tryIt: ["SMS आज़माएँ", "Try SMS"],
        title: ["साधारण SMS से सब कुछ", "Everything by plain SMS"],
        body: ["STATUS, 1/2, CODE, STOP जैसे छोटे शब्द। शिकायत दर्ज करना, स्थिति देखना, पुष्टि करना, सब SMS से।",
          "Short words like STATUS, 1/2, CODE, STOP: file, track and confirm by SMS."],
      },
    ],
  },
  {
    id: "whatsapp-web",
    title: ["WhatsApp और वेबसाइट", "WhatsApp and the website"],
    lead: ["लिखकर, बोलकर या फ़ोटो से। हिंदी, अवधी, भोजपुरी और Hinglish।", "By text, voice or photo, in Hindi, Awadhi, Bhojpuri and Hinglish."],
    items: [
      {
        icon: "mic", status: "new", to: "/demo/whatsapp", tryIt: ["वॉइस नोट भेजें", "Send a voice note"],
        title: ["WhatsApp वॉइस संदेश", "WhatsApp voice notes"],
        body: ["लिखना नहीं आता? बोलकर भेजें। संकेत सुनकर लिखता है, \"आपने कहा…\" दिखाता है, फिर आपकी हाँ पर ही दर्ज करता है।",
          "Cannot type? Speak. SANKET writes it down, shows \"You said…\", and files only on your yes."],
      },
      {
        icon: "camera", status: "live", to: "/intake", tryIt: ["शिकायत दर्ज करें", "File a complaint"],
        title: ["लिखकर, बोलकर या फ़ोटो से", "Text, voice or photo"],
        body: ["टूटी सड़क की फ़ोटो भी काफ़ी है। नाम और फ़ोन नंबर AI तक पहुँचने से पहले छिपा दिए जाते हैं।",
          "A photo of the broken road is enough. Names and numbers are hidden before any AI sees the text."],
      },
      {
        icon: "message", status: "live", to: "/sahayak", tryIt: ["सहायक से पूछें", "Ask Sahayak"],
        title: ["सहायक: 24x7 हिंदी में जवाब", "Sahayak: answers in Hindi, 24x7"],
        body: ["\"कब तक ठीक होगा?\" पूछें। जवाब आपकी अपनी शिकायत की जानकारी से आता है, अंदाज़े से नहीं।",
          "Ask \"when will it be fixed?\". Answers come from your own complaint's facts, not guesses."],
      },
      {
        icon: "search", status: "live", to: "/track", tryIt: ["स्थिति देखें", "Track"],
        title: ["टिकट या फ़ोन कोड से स्थिति", "Track by ticket or phone code"],
        body: ["हर कदम दिखता है: दर्ज, विभाग तक, काम हुआ, आपकी पुष्टि।", "Every step is visible: filed, with the department, work done, your confirmation."],
      },
    ],
  },
  {
    id: "officers",
    title: ["अधिकारियों के लिए", "For officers"],
    lead: ["सही विभाग, साफ़ जवाब, और कोई शिकायत न छूटे।", "The right department, honest replies, nothing slips through."],
    items: [
      {
        icon: "route", status: "live", to: "/dashboard", tryIt: ["शिकायत सूची", "Complaint queue"],
        title: ["दो-चाबी AI वर्गीकरण", "Dual-key AI routing"],
        body: ["एक AI विभाग सुझाता है, दूसरा ऑफ़लाइन मॉडल जाँचता है। शक हो तो अधिकारी तय करता है। इंटरनेट न हो तब भी चलता है।",
          "One AI proposes the department, an offline model checks it; when unsure, an officer decides. Works even offline."],
      },
      {
        icon: "check", status: "live", to: "/dashboard", tryIt: ["जवाब जाँच देखें", "See the reply check"],
        title: ["जवाब की ईमानदारी जाँच", "Resolution Integrity Check"],
        body: ["\"काम हो गया\" जैसे गोल-मोल या कॉपी-पेस्ट जवाब नागरिक तक पहुँचने से पहले पकड़े जाते हैं।",
          "Vague or copy-paste \"work done\" replies are caught before they reach the citizen."],
      },
      {
        icon: "clock", status: "live", to: "/loops", tryIt: ["अनुवर्ती कार्रवाई", "Follow-ups"],
        title: ["अपने-आप याद दिलाना और ऊपर भेजना", "Automatic reminders and escalation"],
        body: ["दूसरी बार \"नहीं\" पर शिकायत सीधे वरिष्ठ अधिकारी को। समय-सीमा टूटे तो अगले स्तर पर।",
          "A second \"no\" goes straight to a senior officer; a missed deadline moves it up a level."],
      },
      {
        icon: "pin", status: "live", to: "/heatmap", tryIt: ["ज़िला मानचित्र", "District map"],
        title: ["ज़िला मानचित्र और रोज़ का सारांश", "District map and daily briefing"],
        body: ["कहाँ शिकायतें अचानक बढ़ीं, कौन-सा विभाग पीछे है, हिंदी सारांश में।", "Where complaints spike and which department lags, in a Hindi briefing."],
      },
    ],
  },
  {
    id: "trust",
    title: ["भरोसा और गोपनीयता", "Trust and privacy"],
    lead: ["DPDP अधिनियम 2023 के हिसाब से बनाया गया।", "Built for the DPDP Act 2023."],
    items: [
      {
        icon: "shield", status: "live", to: "/privacy", tryIt: ["आपका डेटा", "Your data"],
        title: ["नंबर ताले में, नाम छिपे", "Numbers locked, names hidden"],
        body: ["फ़ोन नंबर एन्क्रिप्ट होकर रखे जाते हैं। STOP से अपडेट बंद, DELETE से नंबर मिटाएँ।", "Phone numbers are stored encrypted. STOP ends updates; DELETE erases your number."],
      },
      {
        icon: "lock", status: "live", to: "/track", tryIt: ["स्थिति देखें", "Track"],
        title: ["शिकायत सिर्फ़ आप बंद करते हैं", "Only you close a complaint"],
        body: ["अधिकारी के पास \"बंद करें\" का बटन ही नहीं है। हर कदम एक न बदलने वाले रिकॉर्ड में दर्ज होता है।",
          "Officers have no close button. Every step goes into a record that cannot be edited."],
      },
    ],
  },
];

/** The closed loop, step by step: two features joined at each arrow. */
const JOURNEY: { icon: IconName; title: Bi; body: Bi }[] = [
  { icon: "mic", title: ["शिकायत", "Complaint"], body: ["कॉल, SMS, WhatsApp, वॉइस नोट या वेबसाइट", "Call, SMS, WhatsApp, voice note or web"] },
  { icon: "route", title: ["सही विभाग", "Right department"], body: ["दो-चाबी AI, शक हो तो अधिकारी", "Dual-key AI; officer when unsure"] },
  { icon: "check", title: ["ईमानदार जवाब", "Honest reply"], body: ["गोल-मोल जवाब पकड़ा जाता है", "Vague replies are caught"] },
  { icon: "phone", title: ["AI कॉल", "AI call"], body: ["\"क्या सच में ठीक हुआ?\"", "\"Is it really fixed?\""] },
  { icon: "lock", title: ["आपका फ़ैसला", "Your decision"], body: ["हाँ = बंद · नहीं = फिर खुली, दूसरी बार वरिष्ठ अधिकारी", "Yes = closed · No = reopened; twice = senior officer"] },
];

interface Plan {
  title: Bi;
  body: Bi;
  combines?: Bi;
}

interface Phase {
  when: Bi;
  name: Bi;
  goal: Bi;
  plans: Plan[];
}

const ROADMAP: Phase[] = [
  {
    when: ["अगले 1 महीने", "Next month"],
    name: ["पायलट के लिए तैयार", "Pilot-ready"],
    goal: ["एक ज़िले में असली नागरिकों के साथ चलाने लायक।", "Ready to run with real citizens in one district."],
    plans: [
      { title: ["भारतीय नंबर पर सीधी हेल्पलाइन", "A direct helpline on an Indian number"],
        body: ["Exotel/Ozonetel से एक भारतीय नंबर, जिस पर नागरिक सीधे कॉल करें। आज का कॉल वाला पूरा प्रवाह वैसे ही चलेगा।",
          "An Indian number on Exotel/Ozonetel that citizens dial directly; today's call flow runs unchanged."] },
      { title: ["\"क्या कोई देखने आया था?\"", "\"Did anyone come to check?\""],
        body: ["जब अधिकारी का जवाब गोल-मोल हो, तो AI कॉल एक सवाल और पूछेगी। अधिकारी के दावे और नागरिक की बात को डैशबोर्ड पर साथ-साथ दिखाएँगे।",
          "When an officer's reply is vague, the AI call asks one more question; the dashboard shows claim and citizen side by side."],
        combines: ["जवाब जाँच + AI कॉल", "Integrity check + AI call"] },
      { title: ["विभाग का रिपोर्ट कार्ड", "Department report card"],
        body: ["AI कॉल पर मिली 1–5 रेटिंग, दोबारा खुली शिकायतें और समय-सीमा, हर विभाग के लिए एक पन्ने पर।",
          "Ratings from the AI call, reopen rate and deadlines, one page per department."],
        combines: ["AI कॉल + ज़िला मानचित्र", "AI call + district map"] },
      { title: ["अधिकारियों की भूमिकाएँ", "Officer roles"],
        body: ["ज़िला अधिकारी, विभाग प्रमुख और प्रशासक के अलग खाते, ईमेल से पासवर्ड बदलना।", "Separate accounts for district officers, department heads and admins; password reset by email."] },
    ],
  },
  {
    when: ["3 महीने", "3 months"],
    name: ["ज़िला स्तर पर", "District scale"],
    goal: ["हर गाँव तक, हर भाषा में, कम नेटवर्क पर भी।", "Every village, every language, even on a weak network."],
    plans: [
      { title: ["एक मरम्मत, सबको कॉल", "One fix, every caller rings"],
        body: ["एक ही हैंडपंप की दस शिकायतें हों, तो ठीक होने पर दसों नागरिकों को AI कॉल जाएगी। बहुमत \"नहीं\" कहे तो काम पूरा नहीं माना जाएगा।",
          "Ten complaints about one handpump: when it is fixed, all ten citizens get the AI call. If most say no, it is not done."],
        combines: ["डुप्लिकेट समूह + AI कॉल", "Duplicate clusters + AI call"] },
      { title: ["मिस्ड कॉल से पहले चेतावनी", "Early warning from missed calls"],
        body: ["एक वार्ड से अचानक बहुत मिस्ड कॉल आएँ, तो लिखित शिकायत से पहले ही अधिकारी को अलर्ट।",
          "A sudden burst of missed calls from one ward alerts officers before any written complaint arrives."],
        combines: ["मिस्ड कॉल + स्पाइक डिटेक्टर", "Missed call + spike detector"] },
      { title: ["22 भाषाएँ (भाषिणी)", "22 languages (Bhashini)"],
        body: ["भाषिणी से बोलना, सुनना और अनुवाद, ताकि उर्दू, मैथिली या बंगाली बोलने वाले भी अपनी भाषा में बात करें।",
          "Speech and translation through Bhashini, so Urdu, Maithili or Bengali speakers use their own language."] },
      { title: ["CSC और पंचायत सहायक मोड", "CSC and panchayat assisted mode"],
        body: ["जन सेवा केंद्र पर एक बड़ा, सरल स्क्रीन, जहाँ ऑपरेटर नागरिक की ओर से भरे, और रसीद नागरिक के फ़ोन पर जाए।",
          "A large, simple screen at Common Service Centres; the operator files for the citizen and the receipt goes to the citizen's phone."] },
      { title: ["कमज़ोर नेटवर्क पर भी", "Works on a weak network"],
        body: ["नेटवर्क जाने पर शिकायत फ़ोन में रुकी रहेगी और नेटवर्क आते ही भेजी जाएगी। स्थिति बदलने पर फ़ोन पर सूचना आएगी।",
          "Complaints wait on the phone when the network drops and send when it returns; status changes arrive as phone notifications."] },
    ],
  },
  {
    when: ["6–12 महीने", "6–12 months"],
    name: ["पूरे प्रदेश में", "Statewide"],
    goal: ["1076 और IGRS के साथ जुड़कर, पूरे उत्तर प्रदेश में।", "Joined with 1076 and IGRS across Uttar Pradesh."],
    plans: [
      { title: ["1076 और IGRS से जुड़ाव", "Connected to 1076 and IGRS"],
        body: ["CM हेल्पलाइन पर एक विकल्प, जो कॉल को संकेत तक भेजे। शिकायतें IGRS पोर्टल के साथ दोनों तरफ़ मिलती रहें।",
          "An option on the CM Helpline that transfers to SANKET; complaints stay in sync with the IGRS portal both ways."] },
      { title: ["समस्या आने से पहले", "Before the problem comes back"],
        body: ["जो हैंडपंप या ट्रांसफ़ॉर्मर बार-बार ख़राब होते हैं, उन्हें पहचानकर मरम्मत की जगह बदलने का सुझाव।",
          "Spot the handpumps and transformers that keep failing, and suggest replacing them instead of patching."],
        combines: ["दोबारा खुली शिकायतें + मानचित्र", "Reopened complaints + map"] },
      { title: ["सबके लिए खुला डैशबोर्ड", "Public transparency dashboard"],
        body: ["हर विभाग और ज़िले का समाधान-समय और नागरिक की संतुष्टि, बिना किसी निजी जानकारी के, सबके सामने।",
          "Resolution time and citizen satisfaction for every department and district, open to all, with no personal data."] },
      { title: ["सरकारी SMS और WhatsApp", "Official SMS and WhatsApp"],
        body: ["DLT से पंजीकृत SMS हेडर और सत्यापित WhatsApp Business नंबर। ये सेटिंग से जुड़ जाएँगे, कोड बदलने की ज़रूरत नहीं।",
          "A DLT-registered SMS header and a verified WhatsApp Business number; these are settings, no code changes."] },
    ],
  },
];

const PRINCIPLES: Bi[] = [
  ["शिकायत सिर्फ़ नागरिक बंद करता है।", "Only the citizen closes a complaint."],
  ["नागरिक को कभी पैसा नहीं देना पड़ता: मिस्ड कॉल, SMS जवाब, वापसी कॉल।", "The citizen never pays: missed call, SMS replies, call-backs."],
  ["नागरिक को भेजे जाने वाले शब्द तय होते हैं, AI के लिखे नहीं।", "Words sent to citizens are fixed templates, not written by AI."],
  ["AI से पहले नाम और नंबर छिपाए जाते हैं।", "Names and numbers are hidden before any AI."],
  ["AI को शक हो तो इंसान तय करता है।", "When the AI is unsure, a person decides."],
];

export default function FuturePage() {
  const { t } = useLocale();
  const T = (b: Bi) => t(b[0], b[1]);
  const total = TODAY.reduce((n, g) => n + g.items.length, 0);

  return (
    <div className="future">
      <header className="future-hero">
        <p className="future-eyebrow"><Icon name="sparkle" size={16} />{t("संकेत आज और आगे", "SANKET today and tomorrow")}</p>
        <h1>{t("हर फ़ोन से शिकायत, हर शिकायत का सच्चा अंत", "A complaint from any phone, an honest end to every complaint")}</h1>
        <p className="future-lead">
          {t("यहाँ देखें कि संकेत आज क्या-क्या देता है, हर सुविधा को अभी आज़माएँ, और जानें कि हम आगे इसे कैसे और बेहतर बना रहे हैं।",
            "See everything SANKET offers today, try each feature now, and how we plan to make it better.")}
        </p>
        <ul className="future-facts" aria-label={t("एक नज़र में", "At a glance")}>
          <li><strong>{total}</strong><span>{t("सुविधाएँ आज चालू", "features working today")}</span></li>
          <li><strong>6</strong><span>{t("रास्ते: कॉल, मिस्ड कॉल, SMS, WhatsApp, वेब, CSC", "ways in: call, missed call, SMS, WhatsApp, web, CSC")}</span></li>
          <li><strong>₹0</strong><span>{t("नागरिक का ख़र्च", "cost to the citizen")}</span></li>
        </ul>
        <nav className="future-jump" aria-label={t("इस पन्ने पर", "On this page")}>
          <a href="#today">{t("आज क्या मिलता है", "Available today")}</a>
          <a href="#journey">{t("एक शिकायत का सफ़र", "One complaint's journey")}</a>
          <a href="#roadmap">{t("आगे की योजना", "Future plans")}</a>
          <a href="#principles">{t("हमारे नियम", "Our rules")}</a>
        </nav>
      </header>

      <section id="today" className="future-section" aria-labelledby="today-title">
        <h2 id="today-title">{t("आज क्या मिलता है", "Available today")}</h2>
        {TODAY.map((group) => (
          <div key={group.id} className="future-group">
            <div className="future-group-head">
              <h3>{T(group.title)}</h3>
              <p>{T(group.lead)}</p>
            </div>
            <ul className="future-cards">
              {group.items.map((f) => (
                <li key={f.title[1]} className={`future-card is-${f.status}`}>
                  <div className="future-card-top">
                    <span className="future-card-icon"><Icon name={f.icon} size={20} /></span>
                    <span className={`future-badge is-${f.status}`}>{T(STATUS[f.status])}</span>
                  </div>
                  <h4>{T(f.title)}</h4>
                  <p>{T(f.body)}</p>
                  {f.to && f.tryIt && (
                    <Link className="future-try" to={f.to}>{T(f.tryIt)}<Icon name="arrow" size={15} /></Link>
                  )}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </section>

      <section id="journey" className="future-section" aria-labelledby="journey-title">
        <h2 id="journey-title">{t("एक शिकायत का सफ़र", "One complaint's journey")}</h2>
        <p className="future-section-lead">
          {t("हर तीर पर दो सुविधाएँ मिलकर काम करती हैं। इसलिए कोई शिकायत काग़ज़ पर बंद होकर ज़मीन पर अधूरी नहीं रहती।",
            "At every arrow two features work together, so no complaint is closed on paper but left undone on the ground.")}
        </p>
        <ol className="future-journey">
          {JOURNEY.map((step, i) => (
            <li key={step.title[1]}>
              <span className="future-step-num">{i + 1}</span>
              <span className="future-step-icon"><Icon name={step.icon} size={22} /></span>
              <strong>{T(step.title)}</strong>
              <span>{T(step.body)}</span>
            </li>
          ))}
        </ol>
        <div className="future-journey-cta">
          <Link className="future-try" to="/demo/phone">{t("पूरा सफ़र फ़ोन पर आज़माएँ", "Try the whole journey on the phone")}<Icon name="arrow" size={15} /></Link>
        </div>
      </section>

      <section id="roadmap" className="future-section" aria-labelledby="roadmap-title">
        <h2 id="roadmap-title">{t("आगे की योजना", "Future plans")}</h2>
        <p className="future-section-lead">
          {t("तीन चरण: एक ज़िले के पायलट से पूरे प्रदेश तक। जहाँ दो सुविधाएँ मिलकर नई ताक़त बनती हैं, वहाँ \"जोड़\" लिखा है।",
            "Three phases, from a one-district pilot to the whole state. Where two features combine into something stronger, it is marked \"combines\".")}
        </p>
        <ol className="future-phases">
          {ROADMAP.map((phase, i) => (
            <li key={phase.name[1]} className="future-phase">
              <div className="future-phase-head">
                <span className="future-phase-num">{t(`चरण ${i + 1}`, `Phase ${i + 1}`)}</span>
                <span className="future-phase-when"><Icon name="clock" size={14} />{T(phase.when)}</span>
                <h3>{T(phase.name)}</h3>
                <p>{T(phase.goal)}</p>
              </div>
              <ul className="future-plans">
                {phase.plans.map((plan) => (
                  <li key={plan.title[1]}>
                    <h4>{T(plan.title)}</h4>
                    <p>{T(plan.body)}</p>
                    {plan.combines && (
                      <span className="future-combines"><Icon name="sparkle" size={13} />{t("जोड़", "Combines")}: {T(plan.combines)}</span>
                    )}
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ol>
      </section>

      <section id="principles" className="future-section future-principles" aria-labelledby="principles-title">
        <h2 id="principles-title">{t("हमारे नियम, जो आगे भी नहीं बदलेंगे", "Our rules, which will not change")}</h2>
        <ul>
          {PRINCIPLES.map((p) => <li key={p[1]}><Icon name="check" size={18} />{T(p)}</li>)}
        </ul>
        <div className="future-final">
          <Link className="future-cta" to="/intake"><Icon name="pen" size={18} />{t("शिकायत दर्ज करें", "File a complaint")}</Link>
          <Link className="future-try" to="/help">{t("उपयोग पुस्तिका", "User guide")}<Icon name="arrow" size={15} /></Link>
        </div>
      </section>
    </div>
  );
}
