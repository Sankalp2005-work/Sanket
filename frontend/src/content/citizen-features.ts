import type { IconName } from "@/components/Icon";

type Copy = [hindi: string, english: string];

interface CitizenFeature {
  icon: IconName;
  title: Copy;
  description: Copy;
  to: string;
}

interface CitizenModule {
  title: Copy;
  features: CitizenFeature[];
}

export const FILING_FEATURES: CitizenFeature[] = [
  { icon: "pen", title: ["लिखकर दर्ज करें", "Write a complaint"], description: ["अपनी समस्या लिखें या तैयार प्रारूप चुनें।", "Describe the problem or start with a template."], to: "/intake" },
  { icon: "mic", title: ["बोलकर दर्ज करें", "File by voice"], description: ["बोलकर लिखवाएँ या आवाज़ रिकॉर्ड करें।", "Dictate the details or record a voice clip."], to: "/intake?mode=voice" },
  { icon: "camera", title: ["फ़ोटो से दर्ज करें", "File with a photo"], description: ["फ़ोटो और जगह की जानकारी जोड़ें।", "Add a photo and where the problem is."], to: "/intake?mode=photo" },
];

export const CITIZEN_MODULES: CitizenModule[] = [
  {
    title: ["शिकायत दर्ज करें", "File a complaint"],
    features: FILING_FEATURES,
  },
  {
    title: ["स्थिति और समाधान", "Tracking and resolution"],
    features: [
      { icon: "search", title: ["टिकट खोजें", "Find a ticket"], description: ["विभाग, समय-सीमा और प्रगति देखें।", "See the department, deadline and progress."], to: "/track" },
      { icon: "check", title: ["समाधान पर जवाब दें", "Respond to a fix"], description: ["समाधान की पुष्टि करें या शिकायत फिर खोलें।", "Confirm the fix or reopen the complaint."], to: "/help#confirm" },
      { icon: "message", title: ["सहायक से पूछें", "Ask Sahayak"], description: ["अपनी शिकायत के बारे में पूछें या नई जानकारी जोड़ें।", "Ask about your ticket or add new information."], to: "/sahayak" },
    ],
  },
  {
    title: ["मार्गदर्शन और सहायता", "Guides and support"],
    features: [
      { icon: "play", title: ["वीडियो और गाइड", "Videos and guides"], description: ["अपने फ़ोन पर हर चरण देखकर सीखें।", "Watch how each step works on a phone."], to: "/help#videos" },
      { icon: "phone", title: ["फ़ोन, व्हाट्सऐप और सेवा केंद्र", "Phone, WhatsApp and service centres"], description: ["शिकायत दर्ज करने और अपडेट पाने के दूसरे तरीके देखें।", "Find other ways to file and get updates."], to: "/help#whatsapp" },
      { icon: "shield", title: ["आपकी जानकारी", "Your information"], description: ["जानें क्या रखा जाता है और नंबर कैसे हटाएँ।", "See what is stored and how to remove your number."], to: "/privacy" },
    ],
  },
];
