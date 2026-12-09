import { useEffect, useState } from "react";
import { fetchIntakeCallbackStatus } from "@/lib/api";
import { useLocale } from "@/lib/locale";
import { Icon } from "./Icon";

const CONTACTING = new Set(["pending", "dispatching", "queued", "initiated", "ringing", "in-progress"]);

const COPY: Record<string, [string, string]> = {
  ringing: ["फ़ोन बज रहा है। कॉल उठाकर 1 दबाएँ।", "Your phone is ringing. Answer and press 1."],
  "in-progress": ["कॉल जुड़ गई है। सत्यापन के लिए 1 दबाएँ।", "The call is connected. Press 1 to verify."],
  verified: ["कॉल पर 1 दबाने से आपका नंबर सत्यापित हो गया।", "Your number was verified when you pressed 1 on the call."],
  completed: ["कॉल खत्म हुई। नंबर सत्यापित करने के लिए स्थिति पेज इस्तेमाल करें।", "The call ended. Use the tracking page to verify your number."],
  busy: ["फ़ोन व्यस्त था। टिकट नंबर से शिकायत की स्थिति देखें।", "The phone was busy. Use your ticket number to track the complaint."],
  "no-answer": ["कॉल का जवाब नहीं मिला। टिकट नंबर से शिकायत की स्थिति देखें।", "The call was unanswered. Use your ticket number to track the complaint."],
  limited: ["इस नंबर पर हाल में कॉल माँगी गई थी। टिकट नंबर से स्थिति देखें।", "A call was requested recently for this number. Use your ticket number to track the complaint."],
  unknown: ["कॉल की स्थिति पता नहीं चल सकी। टिकट नंबर से शिकायत की स्थिति देखें।", "The call status could not be confirmed. Use your ticket number to track the complaint."],
};

export function IntakeCallbackNotice({ ticket, initialStatus }: { ticket: string; initialStatus: string }) {
  const { t } = useLocale();
  const [state, setState] = useState(initialStatus);

  useEffect(() => {
    if (!CONTACTING.has(initialStatus)) return;
    const request = new AbortController();
    const until = Date.now() + 330_000;
    let completionSeenAt: number | undefined;
    let timer: number;

    const poll = async () => {
      try {
        const { status } = await fetchIntakeCallbackStatus(ticket, request.signal);
        if (request.signal.aborted) return;
        if (status) {
          setState(status);
          if (status === "completed") {
            completionSeenAt ??= Date.now();
            if (Date.now() - completionSeenAt >= 9_000) return;
          } else if (!CONTACTING.has(status)) return;
        }
      } catch {
        if (request.signal.aborted) return;
      }
      if (Date.now() < until) timer = window.setTimeout(poll, 3_000);
      else if (completionSeenAt === undefined) setState("unknown");
    };

    timer = window.setTimeout(poll, 1_000);
    return () => {
      request.abort();
      window.clearTimeout(timer);
    };
  }, [ticket, initialStatus]);

  const message: [string, string] = COPY[state] ?? (CONTACTING.has(state)
    ? ["शिकायत दर्ज है। संकेत इस नंबर पर अपने आप कॉल करेगा।", "Complaint saved. SANKET will call this number automatically."]
    : ["अभी कॉल नहीं लग पाई। टिकट नंबर से शिकायत की स्थिति देखें।", "The call could not be placed. Use your ticket number to track the complaint."]);

  return <p role="status" data-testid="intake-callback-status" style={{ display: "flex", gap: 8, alignItems: "center", margin: 0 }}>
    <Icon name="phone" size={18} /> <span>{t(...message)}</span>
  </p>;
}
