
import { useLocale } from "@/lib/locale";
import { useEffect, useState, type FormEvent } from "react";
import { useLocation } from "react-router-dom";
import { OFFICER_KEY_REQUIRED_EVENT, getOfficerKey, setOfficerKey } from "@/lib/api";
import { Button } from "./Button";

// Citizen pages never ask for the officer key (their own calls are public). The home page
// is the citizen front door and calls no officer API; /about holds the officer overview.
const CITIZEN_PATHS = ["/intake", "/track", "/sahayak", "/privacy"];
const isCitizenPage = (path: string) => path === "/" || CITIZEN_PATHS.some((p) => path.startsWith(p));

/**
 * Shown when the server answers "officer access key required" on an officer page. The key
 * is a shared OFFICER_ACCESS_KEY or a personal OFFICER_ACCESS_KEYS entry from the administrator.
 */
export function OfficerKeyDialog() {
  const { t } = useLocale();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const [value, setValue] = useState("");
  const [hadKey, setHadKey] = useState(false);

  useEffect(() => {
    const onRequired = () => {
      if (isCitizenPage(pathname)) return;
      setHadKey(Boolean(getOfficerKey()));
      setOpen(true);
    };
    window.addEventListener(OFFICER_KEY_REQUIRED_EVENT, onRequired);
    return () => window.removeEventListener(OFFICER_KEY_REQUIRED_EVENT, onRequired);
  }, [pathname]);

  if (!open) return null;

  const save = (e: FormEvent) => {
    e.preventDefault();
    if (!value.trim()) return;
    setOfficerKey(value);
    window.location.reload();
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="officer-key-title"
      data-testid="officer-key-dialog"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 1000,
        display: "grid",
        placeItems: "center",
        backgroundColor: "rgba(0,0,0,0.45)",
        padding: 16,
      }}
    >
      <form
        onSubmit={save}
        style={{
          width: "min(420px, 100%)",
          display: "grid",
          gap: 12,
          padding: 20,
          borderRadius: "var(--radius-md)",
          backgroundColor: "var(--bg-surface)",
          border: "1px solid var(--border-strong)",
        }}
      >
        <h2 id="officer-key-title" style={{ margin: 0, fontSize: "1.125rem" }}>{t("अधिकारी प्रवेश", "Officer access")}</h2>
        <p style={{ margin: 0, fontSize: "0.875rem", color: "var(--text-secondary)" }}>
          {hadKey
            ? t("सहेजी गई प्रवेश कुंजी मान्य नहीं है। वर्तमान कुंजी डालें।", "The saved access key was not accepted. Enter the current key.")
            : t("प्रशासक से मिली अधिकारी प्रवेश कुंजी डालें।", "Enter the officer access key issued by your administrator.")}{" "}
          {t("शिकायत दर्ज करने या स्थिति देखने के लिए कुंजी की ज़रूरत नहीं है।", "Citizens can file and track complaints without a key.")}
        </p>
        <input
          type="password"
          autoComplete="current-password"
          autoFocus
          value={value}
          onChange={(e) => setValue(e.target.value)}
          aria-label={t("अधिकारी प्रवेश कुंजी", "Officer access key")}
          data-testid="officer-key-input"
          style={{
            padding: "9px 12px",
            borderRadius: "var(--radius-sm)",
            border: "1px solid var(--border-strong)",
            backgroundColor: "var(--bg-canvas)",
            color: "var(--text-primary)",
            fontFamily: "var(--font-mono)",
          }}
        />
        <div style={{ display: "flex", gap: 8, justifyContent: "flex-end", flexWrap: "wrap" }}>
          <Button type="button" variant="secondary" onClick={() => (window.location.href = "/track")}>
            {t("नागरिक सेवा पर जाएँ", "Go to citizen services")}
          </Button>
          <Button type="submit" disabled={!value.trim()}>
            {t("प्रवेश करें", "Sign in")}
          </Button>
        </div>
      </form>
    </div>
  );
}
