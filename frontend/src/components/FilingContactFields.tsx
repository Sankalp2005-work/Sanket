
import { useLocale } from "@/lib/locale";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchIndiaStatus, type FilingContact } from "../lib/api";

interface Props {
  value: FilingContact;
  onChange: (next: FilingContact) => void;
  disabled?: boolean;
}

const box: React.CSSProperties = {
  display: "grid",
  gap: 10,
  padding: 14,
  border: "1px dashed var(--border-strong)",
  borderRadius: "var(--radius-sm)",
  backgroundColor: "var(--bg-canvas)",
};

/**
 * Optional mobile number at filing: the citizen (or a CSC operator filing for them) gets the
 * receipt on WhatsApp, and the number claims the complaint until the citizen verifies it.
 * The number is stored encrypted and never enters the complaint text.
 */
export default function FilingContactFields({ value, onChange, disabled }: Props) {
  const { t } = useLocale();
  const phone = value.contact_phone ?? "";
  const [callbackAvailable, setCallbackAvailable] = useState(false);

  useEffect(() => {
    const request = new AbortController();
    void fetchIndiaStatus(request.signal).then((status) => {
      if (!request.signal.aborted) setCallbackAvailable(Boolean(status.intake_callback_available));
    }).catch(() => {});
    return () => request.abort();
  }, []);
  return (
    <fieldset style={{ ...box, margin: 0 }} data-testid="filing-contact">
      <legend style={{ fontSize: "0.8125rem", fontWeight: 600, padding: "0 4px" }}>{t("📱 मोबाइल नंबर (वैकल्पिक)", "Mobile number (optional)")}</legend>
      <label style={{ display: "grid", gap: 4, fontSize: "0.8125rem" }}>
        <span style={{ color: "var(--text-secondary)" }}>{t("रसीद और अपडेट के लिए अपना मोबाइल नंबर दे सकते हैं।", "You can enter your mobile number for the receipt and updates.")}</span>
        <input
          type="tel"
          inputMode="numeric"
          autoComplete="tel"
          placeholder="98765 43210"
          value={phone}
          disabled={disabled}
          maxLength={20}
          onChange={(e) => onChange({ ...value, contact_phone: e.target.value, callback_consent: false })}
          data-testid="contact-phone"
          style={{
            padding: "8px 10px",
            borderRadius: "var(--radius-sm)",
            border: "1px solid var(--border-strong)",
            background: "var(--bg-surface)",
            color: "var(--text-primary)",
            fontFamily: "var(--font-mono)",
            maxWidth: 240,
          }}
        />
      </label>
      {phone.trim() && (
        <label style={{ display: "flex", gap: 8, alignItems: "flex-start", fontSize: "0.8125rem" }}>
          <input
            type="checkbox"
            checked={Boolean(value.contact_consent)}
            disabled={disabled}
            onChange={(e) => onChange({ ...value, contact_consent: e.target.checked, callback_consent: false })}
            data-testid="contact-consent"
          />
          <span>{t("मैं सहमत हूँ कि इस नंबर पर शिकायत की रसीद और अपडेट भेजे जाएँ। नंबर एन्क्रिप्ट करके रखा जाता है, अधिकारियों को केवल आख़िरी 4 अंक दिखते हैं।", "I agree to get the receipt and updates on this number. It is stored encrypted; officers see only the last 4 digits.")}{" "}
            <Link to="/privacy" target="_blank" rel="noreferrer" data-testid="privacy-link">{t("पूरी सूचना", "Full privacy notice")}</Link>
          </span>
        </label>
      )}
      {callbackAvailable && phone.trim() && value.contact_consent && (
        <label style={{ display: "flex", gap: 8, alignItems: "flex-start", fontSize: "0.8125rem" }}>
          <input type="checkbox" checked={Boolean(value.callback_consent)} disabled={disabled}
            onChange={(event) => onChange({ ...value, callback_consent: event.target.checked })} data-testid="callback-consent" />
          <span>{t("शिकायत भेजने पर संकेत इस नंबर पर एक बार फ़ोन करे। कॉल उठाकर सत्यापन के लिए 1 दबाएँ।",
            "I agree to receive one SANKET call on this number after I submit. Answer and press 1 to verify the number.")}</span>
        </label>
      )}
      <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: "0.8125rem" }}>
        <input
          type="checkbox"
          checked={Boolean(value.assisted)}
          disabled={disabled}
          onChange={(e) => onChange({ ...value, assisted: e.target.checked })}
          data-testid="contact-assisted"
        />
        <span>{t("CSC / सहायक द्वारा भरी गई (नागरिक की ओर से)", "Filed by a CSC operator or helper for the citizen")}</span>
      </label>
    </fieldset>
  );
}
