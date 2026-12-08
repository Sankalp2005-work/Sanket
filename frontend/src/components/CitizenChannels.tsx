"use client";
import { useLocale } from "@/lib/locale";


import { useEffect, useState, type CSSProperties } from "react";
import { Link } from "react-router-dom";
import { Button } from "./Button";
import {
  ApiError,
  fetchChannels,
  getCitizenToken,
  requestOtp,
  verifyOtp,
  type ChannelsResponse,
  type OtpVia,
} from "@/lib/api";

const card: CSSProperties = {
  backgroundColor: "var(--bg-surface)",
  border: "1px solid var(--border-subtle)",
  borderRadius: "var(--radius-md)",
  padding: 20,
  display: "grid",
  gap: 12,
};

const input: CSSProperties = {
  backgroundColor: "var(--bg-canvas)",
  color: "var(--text-primary)",
  border: "1px solid var(--border-strong)",
  borderRadius: "var(--radius-sm)",
  padding: "9px 11px",
  fontSize: "0.9375rem",
};

const small: CSSProperties = { fontSize: "0.8125rem", color: "var(--text-secondary)", margin: 0 };

/**
 * WhatsApp updates, the phone-line code, and one-time-code verification of the citizen's
 * mobile number. A verified number gets status updates and, when the server requires it,
 * is what allows confirming/reopening the fix and adding details via Sahayak.
 */
export function CitizenChannels({
  ticketId,
  onVerified,
}: {
  ticketId: string;
  onVerified: (phoneMasked: string) => void;
}) {
  const { t } = useLocale();
  const [ch, setCh] = useState<ChannelsResponse | null>(null);
  const [verified, setVerified] = useState<string | null>(() => getCitizenToken(ticketId)?.phone ?? null);
  const [phone, setPhone] = useState("");
  const [consent, setConsent] = useState(false);
  const [code, setCode] = useState("");
  const [sentTo, setSentTo] = useState<{ to: string; transport: string } | null>(null);
  // WhatsApp or SMS: "auto" lets the server pick (WhatsApp first, SMS if WhatsApp fails).
  const [via, setVia] = useState<OtpVia>("auto");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setVerified(getCitizenToken(ticketId)?.phone ?? null);
    fetchChannels(ticketId).then(setCh).catch(() => setCh(null));
  }, [ticketId]);

  const send = async () => {
    setBusy(true);
    setError(null);
    try {
      const r = await requestOtp(ticketId, phone, consent, via);
      setSentTo({ to: r.sent_to, transport: r.transport });
      setCode("");
    } catch (err) {
      const status = err instanceof ApiError ? err.statusCode : 0;
      const messages: Record<number, [string, string]> = {
        403: ["इस शिकायत से जुड़ा मोबाइल नंबर डालें।", "Use the mobile number linked to this complaint."],
        422: ["सही भारतीय मोबाइल नंबर डालें और संदेश पाने की सहमति दें।", "Enter a valid Indian mobile number and agree to receive messages."],
        429: ["अभी नया कोड नहीं भेज सकते। कुछ देर बाद फिर कोशिश करें।", "A new code can't be sent yet. Wait and try again."],
      };
      setError(t(...(messages[status] ?? ["कोड नहीं भेजा जा सका। फिर कोशिश करें या दूसरा माध्यम चुनें।", "Couldn't send the code. Retry or choose a different channel."])));
    } finally {
      setBusy(false);
    }
  };

  const verify = async () => {
    setBusy(true);
    setError(null);
    try {
      const r = await verifyOtp(ticketId, phone, code.trim());
      setVerified(r.phone);
      onVerified(r.phone);
    } catch (err) {
      const status = err instanceof ApiError ? err.statusCode : 0;
      setError(status === 429
        ? t("बहुत बार कोशिश हुई। नया कोड माँगें।", "Too many attempts. Request a new code.")
        : status === 400
          ? t("कोड गलत है या उसकी समय-सीमा खत्म हो गई। सबसे नया कोड डालें।", "The code is incorrect or expired. Enter the most recent code.")
          : t("मोबाइल सत्यापित नहीं हो सका। फिर कोशिश करें।", "Couldn't verify your mobile. Please try again."));
    } finally {
      setBusy(false);
    }
  };

  const bySms = sentTo?.transport.startsWith("sms") ?? false;
  const canSendCode = !ch || ch.whatsapp_live || ch.sms_live || ch.demo_outbox;
  const choice = (value: OtpVia, label: string) => (
    <label style={{ display: "inline-flex", gap: 6, alignItems: "center", fontSize: "0.875rem", minHeight: 32 }}>
      <input type="radio" name={`otp-via-${ticketId}`} checked={via === value} onChange={() => setVia(value)} />
      {label}
    </label>
  );

  return (
    <section id="verify-mobile" tabIndex={-1} style={card} aria-label={t("मोबाइल नंबर सत्यापन", "Mobile verification")}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 10, flexWrap: "wrap" }}>
        <strong style={{ fontSize: "0.9375rem" }}>{t("💬 मोबाइल नंबर सत्यापन (WhatsApp या SMS)", "Verify your mobile")}</strong>
        {ch?.phone_code && (
          <span style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>{t("📞 फ़ोन कोड:", "Phone code:")}{" "}<strong style={{ fontFamily: "var(--font-mono)" }}>{ch.phone_code}</strong>
          </span>
        )}
      </div>

      {verified ? (
        <div className="citizen-account-inline">
          <p style={{ ...small, color: "var(--status-closed)" }} data-testid="otp-verified">
            ✓ {t(`सत्यापित नंबर ${verified}। सूचनाएँ बंद करने के लिए STOP भेजें।`, `Verified number ${verified}. Send STOP to stop receiving updates.`)}
          </p>
          <Link className="ui-btn ui-btn--secondary ui-btn--sm" to="/my-complaints">{t("मेरी शिकायतें देखें", "View my complaints")}</Link>
        </div>
      ) : !canSendCode ? (
        <p role="status" style={small}>{t("अभी मोबाइल सत्यापन उपलब्ध नहीं है। टिकट नंबर से स्थिति देख सकते हैं। सहायता के लिए 1076 पर कॉल करें।",
          "Mobile verification is currently unavailable. You can still track by ticket number or get help on 1076.")}</p>
      ) : (
        <>
          <p style={small}>
            {ch?.otp_required
              ? t("पुष्टि करने, शिकायत दोबारा खोलने या जानकारी जोड़ने से पहले अपना मोबाइल नंबर सत्यापित करें।", "Verify your mobile number before confirming, reopening or adding details.")
              : t("मोबाइल सत्यापित करें और उससे जुड़ी शिकायतें एक जगह देखें।", "Verify your number to see its linked complaints in one place.")}
          </p>
          <div role="radiogroup" aria-label={t("कोड भेजने का माध्यम", "Where to send the code")} style={{ display: "flex", gap: 14, flexWrap: "wrap" }}>
            <span style={small}>{t("कोड कहाँ भेजें?", "Send code by:")}</span>
            {choice("auto", t("व्हाट्सऐप, उपलब्ध न हो तो एसएमएस", "WhatsApp, or SMS if unavailable"))}
            {(!ch || ch.sms_live || ch.demo_outbox) && choice("sms", t("केवल एसएमएस", "SMS only"))}
          </div>
          <label style={{ display: "flex", gap: 8, alignItems: "flex-start", fontSize: "0.8125rem" }}>
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            <span>{t("मैं सहमत हूँ कि संकेत इस शिकायत के बारे में मुझे व्हाट्सऐप या एसएमएस पर संदेश भेज सकता है। संदेश बंद करने के लिए STOP भेजें।", "I agree to receive WhatsApp or SMS messages about this complaint. Send STOP any time to opt out.")}</span>
          </label>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
            <input
              id="citizen-verification-phone"
              aria-label={t("मोबाइल नंबर", "Mobile number")}
              inputMode="tel"
              autoComplete="tel"
              placeholder="+91 98XXXXXXXX"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              style={{ ...input, flex: "1 1 200px" }}
            />
            <Button onClick={() => void send()} loading={busy && !sentTo} disabled={!consent || phone.replace(/\D/g, "").length < 10}>
              {sentTo ? t("कोड फिर भेजें", "Resend") : t("कोड भेजें", "Send code")}
            </Button>
          </div>
          {sentTo && (
            <div style={{ display: "grid", gap: 8 }}>
              <p style={small}>
                {bySms
                  ? t(`${sentTo.to} पर SMS से कोड भेजा गया`, `Code sent by SMS to ${sentTo.to}`)
                  : t(`${sentTo.to} पर WhatsApp कोड भेजा गया`, `Code sent on WhatsApp to ${sentTo.to}`)}
                {(sentTo.transport === "demo" || sentTo.transport === "sms_demo") && (
                  <>
                    {" "}
                    <Link to="/demo/whatsapp">{t("प्रदर्शन संदेश में कोड देखें", "Read the code in the message simulator")}</Link>
                  </>
                )}
              </p>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <input
                  aria-label={t("एक बार उपयोग होने वाला कोड", "One-time code")}
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  maxLength={6}
                  placeholder={t("छह अंकों का कोड", "6-digit code")}
                  value={code}
                  onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
                  style={{ ...input, width: 150, fontFamily: "var(--font-mono)", letterSpacing: "0.2em" }}
                />
                <Button onClick={() => void verify()} loading={busy} disabled={code.length !== 6}>{t("सत्यापित करें", "Verify")}</Button>
              </div>
              <p style={{ ...small, color: "var(--text-muted)" }}>
                {t("कोड नहीं आया? 30 सेकंड बाद केवल एसएमएस चुनकर फिर भेजें। व्हाट्सऐप पर", "No code? After 30 seconds, choose SMS only and retry. On WhatsApp, send")}{" "}
                <code>START {ticketId}</code>{" "}{t("और फिर", "and then")} <code>CODE</code> {t("भेजें।", ".")}
              </p>
            </div>
          )}
        </>
      )}

      {error && <p role="alert" style={{ ...small, color: "var(--status-reopened)" }}>{error}</p>}

      {(ch?.whatsapp_link || ch?.demo_outbox) && <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center", borderTop: "1px solid var(--border-subtle)", paddingTop: 10 }}>
        {ch?.whatsapp_link && (
          <a className="sanket-tap-link" href={ch.whatsapp_link} target="_blank" rel="noreferrer" style={{ fontSize: "0.8125rem" }}>{t("व्हाट्सऐप में इस टिकट को खोलें", "Open this ticket in WhatsApp")}</a>
        )}
        {ch?.demo_outbox && (
          <Link className="sanket-tap-link" to={`/demo/whatsapp?ticket=${encodeURIComponent(ticketId)}`} style={{ fontSize: "0.8125rem" }}>
            {ch.whatsapp_live ? t("परीक्षण संदेश", "Developer outbox") : t("व्हाट्सऐप अभ्यास", "WhatsApp demo")} →
          </Link>
        )}
      </div>}
    </section>
  );
}
