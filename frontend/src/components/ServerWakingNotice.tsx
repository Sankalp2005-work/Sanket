import { useEffect, useState } from "react";
import { SERVER_AWAKE_EVENT, SERVER_WAKING_EVENT } from "@/lib/api";
import { useLocale } from "@/lib/locale";

/** "The server is waking up" while reads are being retried through a cloud cold start. */
export function ServerWakingNotice() {
  const { t } = useLocale();
  const [waking, setWaking] = useState(false);
  useEffect(() => {
    const on = () => setWaking(true);
    const off = () => setWaking(false);
    window.addEventListener(SERVER_WAKING_EVENT, on);
    window.addEventListener(SERVER_AWAKE_EVENT, off);
    return () => {
      window.removeEventListener(SERVER_WAKING_EVENT, on);
      window.removeEventListener(SERVER_AWAKE_EVENT, off);
    };
  }, []);
  if (!waking) return null;
  return (
    <div className="server-waking" role="status" data-testid="server-waking">
      <span className="server-waking__pulse" aria-hidden="true" />
      {t("सर्वर शुरू हो रहा है, कृपया 30–60 सेकंड रुकें…", "The server is starting up. This can take 30–60 seconds…")}
    </div>
  );
}
