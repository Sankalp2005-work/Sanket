"use client";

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
      setError(err instanceof ApiError ? err.message : "Could not send the code.");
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
      setError(err instanceof ApiError ? err.message : "Could not verify the code.");
    } finally {
      setBusy(false);
    }
  };

  const bySms = sentTo?.transport.startsWith("sms") ?? false;
  const choice = (value: OtpVia, label: string) => (
    <label style={{ display: "inline-flex", gap: 6, alignItems: "center", fontSize: "0.875rem", minHeight: 32 }}>
      <input type="radio" name={`otp-via-${ticketId}`} checked={via === value} onChange={() => setVia(value)} />
      {label}
    </label>
  );

  return (
    <section style={card} aria-label="WhatsApp / SMS updates and verification">
      <div style={{ display: "flex", justifyContent: "space-between", gap: 10, flexWrap: "wrap" }}>
        <strong style={{ fontSize: "0.9375rem" }}>💬 मोबाइल नंबर सत्यापन (WhatsApp या SMS) · Verify your mobile</strong>
        {ch?.phone_code && (
          <span style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
            📞 फ़ोन कोड · Phone code: <strong style={{ fontFamily: "var(--font-mono)" }}>{ch.phone_code}</strong>
          </span>
        )}
      </div>

      {verified ? (
        <p style={{ ...small, color: "var(--status-closed)" }} data-testid="otp-verified">
          ✓ सत्यापित नंबर {verified} · Verified. Status updates will come on WhatsApp or SMS; reply STOP to stop.
        </p>
      ) : (
        <>
          <p style={small}>
            {ch?.otp_required
              ? "पुष्टि करने, शिकायत दोबारा खोलने या जानकारी जोड़ने से पहले अपना मोबाइल नंबर सत्यापित करें। · Verify your mobile number before confirming, reopening or adding details."
              : "अपना नंबर सत्यापित करें और हर बदलाव की सूचना पाएँ। · Verify your number to get every status change."}
          </p>
          <div role="radiogroup" aria-label="Where to send the code" style={{ display: "flex", gap: 14, flexWrap: "wrap" }}>
            <span style={small}>कोड कहाँ भेजें? · Send code by:</span>
            {choice("auto", "WhatsApp (न मिले तो SMS)")}
            {choice("sms", "SMS (बिना WhatsApp)")}
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
            <input
              aria-label="Mobile number"
              inputMode="tel"
              placeholder="+91 98XXXXXXXX"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              style={{ ...input, flex: "1 1 200px" }}
            />
            <Button onClick={() => void send()} loading={busy && !sentTo} disabled={!consent || phone.replace(/\D/g, "").length < 10}>
              {sentTo ? "कोड फिर भेजें · Resend" : "कोड भेजें · Send code"}
            </Button>
          </div>
          <label style={{ display: "flex", gap: 8, alignItems: "flex-start", fontSize: "0.8125rem" }}>
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            <span>
              मैं सहमत हूँ कि SANKET इस शिकायत के बारे में मुझे WhatsApp या SMS पर संदेश भेज सकता है (STOP भेजकर कभी भी बंद)। ·
              I agree to receive WhatsApp or SMS messages about this complaint (send STOP any time).
            </span>
          </label>
          {sentTo && (
            <div style={{ display: "grid", gap: 8 }}>
              <p style={small}>
                {bySms
                  ? `${sentTo.to} पर SMS से कोड भेजा गया · Code sent by SMS to ${sentTo.to}`
                  : `${sentTo.to} पर WhatsApp कोड भेजा गया · Code sent on WhatsApp to ${sentTo.to}`}
                {(sentTo.transport === "demo" || sentTo.transport === "sms_demo") && (
                  <>
                    {" "}
                    (demo mode: open the <Link to="/demo/whatsapp">message demo</Link> to read it)
                  </>
                )}
              </p>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <input
                  aria-label="One-time code"
                  inputMode="numeric"
                  maxLength={6}
                  placeholder="6-digit code"
                  value={code}
                  onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
                  style={{ ...input, width: 150, fontFamily: "var(--font-mono)", letterSpacing: "0.2em" }}
                />
                <Button onClick={() => void verify()} loading={busy} disabled={code.length !== 6}>
                  सत्यापित करें · Verify
                </Button>
              </div>
              <p style={{ ...small, color: "var(--text-muted)" }}>
                कोड नहीं आया? 30 सेकंड बाद "SMS (बिना WhatsApp)" चुनकर फिर भेजें, या WhatsApp पर {ch?.whatsapp_number ?? "SANKET नंबर"} को <code>CODE</code> भेजें (पहले{" "}
                <code>START {ticketId}</code>)। · No code? WhatsApp only delivers to people who messaged first: send{" "}
                <code>START {ticketId}</code>, then <code>CODE</code>.
              </p>
            </div>
          )}
        </>
      )}

      {error && <p style={{ ...small, color: "var(--status-reopened)" }}>{error}</p>}

      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center", borderTop: "1px solid var(--border-subtle)", paddingTop: 10 }}>
        <span style={small}>
          या WhatsApp पर भेजें · Or send on WhatsApp: <code>START {ticketId}</code>
          {ch?.whatsapp_number ? ` → ${ch.whatsapp_number}` : ""}
        </span>
        {ch?.whatsapp_link && (
          <a href={ch.whatsapp_link} target="_blank" rel="noreferrer" style={{ fontSize: "0.8125rem" }}>
            WhatsApp खोलें · Open WhatsApp ↗
          </a>
        )}
        {ch?.demo_outbox && (
          <Link to={`/demo/whatsapp?ticket=${encodeURIComponent(ticketId)}`} style={{ fontSize: "0.8125rem" }}>
            {ch.whatsapp_live ? "Developer outbox" : "WhatsApp demo (no account needed)"} →
          </Link>
        )}
      </div>
    </section>
  );
}
