/**
 * "How it works" walkthrough videos shown on the home page and in the user manual.
 *
 * The files live in `frontend/public/videos/` and are recorded from the real app by
 * `scripts/media/record_walkthroughs.py`. To use a professionally edited video instead,
 * replace the .webm (and its .jpg poster) with a file of the same name: no code change.
 * Citizen videos have Hindi and English caption tracks and a separate text transcript.
 */
export interface Walkthrough {
  id: string;
  audience: "citizen" | "officer";
  title: [hi: string, en: string];
  summary: [hi: string, en: string];
  duration: string;
  format?: "portrait";
  src: string;
  poster: string;
  steps: [hi: string, en: string][];
}

export const WALKTHROUGHS: Walkthrough[] = [
  {
    id: "file-complaint",
    audience: "citizen",
    title: ["शिकायत कैसे दर्ज करें", "How to file a complaint"],
    summary: ["टेम्पलेट चुनें या अपने शब्दों में लिखें, और टिकट नंबर पाएँ।", "Pick a template or write in your own words, and get a ticket number."],
    duration: "0:36",
    format: "portrait",
    src: "/videos/file-complaint.webm",
    poster: "/videos/file-complaint.jpg",
    steps: [
      ["मुखपृष्ठ पर समस्या का प्रकार चुनें या “शिकायत दर्ज करें” दबाएँ।", "On the home page, pick the kind of problem or press “File a complaint”."],
      ["[ ] वाली खाली जगहों में अपनी जानकारी भरें: जगह, ज़िला और कब से।", "Fill the [ ] blanks with your details: place, district and since when."],
      ["लिखते समय दिखता है कि शिकायत किस विभाग और ज़िले को जाएगी।", "As you type, you see which department and district it will go to."],
      ["“शिकायत भेजें” दबाएँ और रसीद पर दिया टिकट नंबर संभालकर रखें।", "Press “Submit” and keep the ticket number shown on the receipt."],
    ],
  },
  {
    id: "track-and-confirm",
    audience: "citizen",
    title: ["स्थिति देखें और पुष्टि करें", "Track and confirm the fix"],
    summary: ["टिकट नंबर से प्रगति देखें; समस्या हल हो तभी शिकायत बंद होती है।", "Follow progress with your ticket number; it closes only when you confirm."],
    duration: "0:30",
    format: "portrait",
    src: "/videos/track-and-confirm.webm",
    poster: "/videos/track-and-confirm.jpg",
    steps: [
      ["“स्थिति देखें” में अपना टिकट नंबर डालें।", "Enter your ticket number under “Track”."],
      ["देखें कि शिकायत किस विभाग के पास है और समय-सीमा कब तक है।", "See which department has it and the deadline."],
      ["विभाग का जवाब आने पर बताएँ: समस्या हल हुई या नहीं।", "When the department replies, say whether the problem is fixed."],
      ["हल न हुई हो तो कारण चुनकर शिकायत फिर खोलें।", "If it is not fixed, pick a reason and reopen the complaint."],
    ],
  },
  {
    id: "sahayak",
    audience: "citizen",
    title: ["सहायक से बात करें", "Talk to Sahayak"],
    summary: ["आवाज़ से पूछें कि आगे क्या होगा, और अधिकारी के लिए जानकारी जोड़ें।", "Ask by voice what happens next, and add details for the officer."],
    duration: "0:24",
    format: "portrait",
    src: "/videos/sahayak.webm",
    poster: "/videos/sahayak.jpg",
    steps: [
      ["“सहायक” खोलें और टिकट नंबर डालें।", "Open “Sahayak” and enter your ticket number."],
      ["“सहायक से बात करें” दबाएँ और हिन्दी में बोलें या लिखें।", "Press “Talk to Sahayak” and speak or type in Hindi."],
      ["सहायक बताता है कि शिकायत कहाँ है और आगे क्या होगा।", "Sahayak tells you where the complaint is and what happens next."],
      ["नई जानकारी अधिकारी तक अपने आप पहुँचती है। आधार या OTP कभी न बताएँ।", "New details reach the officer automatically. Never share Aadhaar or an OTP."],
    ],
  },
  {
    id: "my-complaints",
    audience: "citizen",
    title: ["मेरी शिकायतें कैसे देखें", "How to view My complaints"],
    summary: ["टिकट सेव करें और मोबाइल से जुड़ी शिकायतें देखें।", "Save a ticket and see complaints linked to your mobile."],
    duration: "0:30",
    format: "portrait",
    src: "/videos/my-complaints.webm",
    poster: "/videos/my-complaints.jpg",
    steps: [
      ["मेनू से “मेरी शिकायतें” खोलें।", "Open ‘My complaints’ from the menu."],
      ["एक टिकट नंबर डालें और उस शिकायत पर अपना मोबाइल सत्यापित करें।", "Enter one ticket number and verify your mobile on that complaint."],
      ["सत्यापन के बाद “मेरी शिकायतें देखें” चुनें।", "After verification, select ‘View my complaints’."],
      ["स्थिति देखें और यदि जवाब बाकी है तो समाधान की पुष्टि करें।", "View progress and respond to a fix if your response is needed."],
    ],
  },
  {
    id: "officer",
    audience: "officer",
    title: ["अधिकारी: सूची से समाधान तक", "Officers: from queue to resolution"],
    summary: ["समीक्षा वाली शिकायतें देखें, विभाग सुधारें और ठोस जवाब भेजें।", "Review held complaints, correct the department and send a specific reply."],
    duration: "0:38",
    src: "/videos/officer.webm",
    poster: "/videos/officer.jpg",
    steps: [
      ["शिकायत सूची में समीक्षा वाली शिकायतें सबसे ऊपर रहती हैं।", "Complaints held for review are at the top of the queue."],
      ["हर शिकायत पर देखें कि AI ने कौन-सा विभाग क्यों सुझाया।", "Each complaint shows which department the AI suggested, and why."],
      ["ज़रूरत हो तो विभाग बदलें; हर बदलाव ऑडिट में दर्ज होता है।", "Change the department if needed; every change is audited."],
      ["ठोस जवाब भेजें। नागरिक की पुष्टि से ही शिकायत बंद होती है।", "Send a specific reply. Only the citizen's confirmation closes it."],
    ],
  },
];
