import type { IconName } from "@/components/Icon";

/**
 * Starting points for a complaint. They are plain text in the citizen's words, with blanks in
 * square brackets that the citizen must fill before sending. A template never chooses the
 * department: the text is classified on the server like any other complaint.
 */
export interface ComplaintTemplate {
  id: string;
  icon: IconName;
  tint: string;
  title: [hi: string, en: string];
  hint: [hi: string, en: string];
  text: [hi: string, en: string];
}

export const BLANK_PATTERN = /\[[^\]\n]{1,60}\]/g;

export function countBlanks(text: string): number {
  return (text.match(BLANK_PATTERN) ?? []).length;
}

export const COMPLAINT_TEMPLATES: ComplaintTemplate[] = [
  {
    id: "water",
    icon: "droplet",
    tint: "var(--tint-water)",
    title: ["पानी / हैंडपंप", "Water / hand pump"],
    hint: ["हैंडपंप खराब, नल में पानी नहीं", "Broken hand pump, no tap water"],
    text: [
      "[गाँव/मोहल्ला], ज़िला [ज़िले का नाम] में हैंडपंप/पानी की सप्लाई [कितने] दिन से बंद है। लगभग [कितने] परिवार परेशान हैं।",
      "The hand pump / water supply in [village or locality], [district] district has not worked for [how many] days. About [number] families are affected.",
    ],
  },
  {
    id: "power",
    icon: "zap",
    tint: "var(--tint-power)",
    title: ["बिजली", "Electricity"],
    hint: ["बिजली नहीं, ट्रांसफार्मर खराब", "No power, faulty transformer"],
    text: [
      "[गाँव/मोहल्ला], ज़िला [ज़िले का नाम] में [कितने] दिन से बिजली नहीं आ रही है। कारण: [ट्रांसफार्मर खराब / तार टूटा / पता नहीं]।",
      "There has been no electricity in [village or locality], [district] district for [how many] days. Cause: [faulty transformer / broken wire / not known].",
    ],
  },
  {
    id: "road",
    icon: "road",
    tint: "var(--tint-road)",
    title: ["सड़क", "Roads"],
    hint: ["गड्ढे, टूटी या कच्ची सड़क", "Potholes, broken or unpaved road"],
    text: [
      "[गाँव/मोहल्ला], ज़िला [ज़िले का नाम] की सड़क पर बड़े गड्ढे हैं। [कितने] महीने से मरम्मत नहीं हुई और आने-जाने में दिक्कत है।",
      "The road in [village or locality], [district] district has large potholes. It has not been repaired for [how many] months and is hard to use.",
    ],
  },
  {
    id: "drain",
    icon: "trash",
    tint: "var(--tint-city)",
    title: ["नाली / सफ़ाई", "Drains / garbage"],
    hint: ["नाली जाम, कूड़ा नहीं उठा", "Blocked drain, garbage not collected"],
    text: [
      "[मोहल्ला/वार्ड], शहर [शहर का नाम] में नाली जाम है और [कितने] दिन से कूड़ा नहीं उठा। गंदा पानी सड़क पर भर रहा है।",
      "The drain in [locality or ward], [city] is blocked and garbage has not been collected for [how many] days. Dirty water is collecting on the road.",
    ],
  },
  {
    id: "streetlight",
    icon: "lightbulb",
    tint: "var(--tint-power)",
    title: ["स्ट्रीट लाइट", "Street lights"],
    hint: ["रात में अँधेरा, लाइट बंद", "Lights off, dark at night"],
    text: [
      "[मोहल्ला/वार्ड], शहर [शहर का नाम] में [कितनी] स्ट्रीट लाइटें [कितने] दिन से बंद हैं। रात में अँधेरा रहता है।",
      "[How many] street lights in [locality or ward], [city] have been off for [how many] days. It is dark at night.",
    ],
  },
  {
    id: "health",
    icon: "health",
    tint: "var(--tint-health)",
    title: ["अस्पताल / स्वास्थ्य", "Hospital / health"],
    hint: ["डॉक्टर नहीं, दवा नहीं", "No doctor, no medicines"],
    text: [
      "[गाँव/कस्बा], ज़िला [ज़िले का नाम] के सरकारी अस्पताल/PHC में [डॉक्टर नहीं आते / दवा नहीं मिलती]। यह समस्या [कब से] है।",
      "At the government hospital / PHC in [village or town], [district] district, [doctors do not come / medicines are not available]. This has been happening since [when].",
    ],
  },
  {
    id: "school",
    icon: "school",
    tint: "var(--tint-school)",
    title: ["स्कूल", "School"],
    hint: ["शिक्षक नहीं, मिड-डे मील नहीं", "Teacher absent, no mid-day meal"],
    text: [
      "[गाँव], ज़िला [ज़िले का नाम] के सरकारी स्कूल में [शिक्षक नहीं आते / मिड-डे मील नहीं मिलता]। यह [कब से] हो रहा है।",
      "At the government school in [village], [district] district, [teachers do not come / the mid-day meal is not served]. This has been happening since [when].",
    ],
  },
  {
    id: "pension",
    icon: "wallet",
    tint: "var(--tint-welfare)",
    title: ["पेंशन", "Pension"],
    hint: ["वृद्धावस्था, विधवा, दिव्यांग पेंशन", "Old-age, widow, disability pension"],
    text: [
      "मेरी [वृद्धावस्था/विधवा/दिव्यांग] पेंशन [कितने] महीने से नहीं आई है। मैं [गाँव/मोहल्ला], ज़िला [ज़िले का नाम] से हूँ।",
      "My [old-age / widow / disability] pension has not arrived for [how many] months. I live in [village or locality], [district] district.",
    ],
  },
  {
    id: "land",
    icon: "document",
    tint: "var(--tint-land)",
    title: ["ज़मीन / खतौनी", "Land records"],
    hint: ["खतौनी में गलती, नामांतरण", "Wrong entry, mutation pending"],
    text: [
      "गाँव [गाँव का नाम], तहसील [तहसील], ज़िला [ज़िले का नाम] की खतौनी में मेरी ज़मीन का [नाम/रकबा] गलत दर्ज है। लेखपाल [कब से] सुधार नहीं कर रहे।",
      "In the land record (khatauni) of village [village], tehsil [tehsil], [district] district, my land's [name / area] is entered wrongly. The lekhpal has not corrected it since [when].",
    ],
  },
  {
    id: "housing",
    icon: "home",
    tint: "var(--tint-village)",
    title: ["आवास / मनरेगा", "Housing / MGNREGA"],
    hint: ["PM आवास किस्त, मज़दूरी बाकी", "PM Awas instalment, unpaid wages"],
    text: [
      "[गाँव], ज़िला [ज़िले का नाम] में मेरी [PM आवास की किस्त / मनरेगा की मज़दूरी] [कितने] महीने से नहीं मिली है।",
      "In [village], [district] district, my [PM Awas instalment / MGNREGA wages] have not been paid for [how many] months.",
    ],
  },
];

export function findTemplate(id: string | null | undefined): ComplaintTemplate | undefined {
  return id ? COMPLAINT_TEMPLATES.find((template) => template.id === id) : undefined;
}
