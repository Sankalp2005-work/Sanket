import { useLocale } from "@/lib/locale";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useLocation } from "react-router-dom";
import {
  ApiError,
  OFFICER_KEY_REQUIRED_EVENT,
  fetchSignInOptions,
  getOfficerKey,
  officerLogin,
  setOfficerKey,
  type SignInOptions,
} from "@/lib/api";
import { Button } from "./Button";
import "./OfficerSignIn.css";

// Citizen pages never ask officers to sign in (their own calls are public). The home page
// is the citizen front door and calls no officer API; /about holds the officer overview.
const CITIZEN_PATHS = ["/intake", "/track", "/sahayak", "/privacy", "/help", "/my-complaints"];
const isCitizenPage = (path: string) => path === "/" || CITIZEN_PATHS.some((p) => path.startsWith(p));

export const OPEN_SIGN_IN_EVENT = "sanket:open-sign-in";

/**
 * Officer sign-in, shown when the server answers "officer access required" on an officer page
 * (or when the header's Sign in button is pressed). Email + password first; the
 * administrator's access key stays available as a fallback.
 */
export function OfficerKeyDialog() {
  const { t } = useLocale();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const [options, setOptions] = useState<SignInOptions | null>(null);
  const [mode, setMode] = useState<"password" | "key">("password");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [key, setKey] = useState("");
  const [hadKey, setHadKey] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const emailInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const onRequired = () => {
      if (isCitizenPage(pathname)) return;
      setHadKey(Boolean(getOfficerKey()));
      setOpen(true);
    };
    const onOpen = () => {
      setHadKey(false);
      setOpen(true);
    };
    window.addEventListener(OFFICER_KEY_REQUIRED_EVENT, onRequired);
    window.addEventListener(OPEN_SIGN_IN_EVENT, onOpen);
    return () => {
      window.removeEventListener(OFFICER_KEY_REQUIRED_EVENT, onRequired);
      window.removeEventListener(OPEN_SIGN_IN_EVENT, onOpen);
    };
  }, [pathname]);

  useEffect(() => {
    if (!open || options) return;
    void fetchSignInOptions()
      .then((next) => {
        setOptions(next);
        if (!next.password_login && next.key_login) setMode("key");
      })
      .catch(() => setOptions({ password_login: true, key_login: true, sign_in_required: true, demo_account: null }));
  }, [open, options]);

  useEffect(() => {
    if (open && mode === "password") emailInput.current?.focus();
  }, [open, mode]);

  if (!open) return null;

  const signIn = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    if (mode === "key") {
      if (!key.trim()) return;
      setOfficerKey(key);
      window.location.reload();
      return;
    }
    if (!email.trim() || !password) {
      setError(t("ईमेल और पासवर्ड दोनों डालें।", "Enter both your email and password."));
      return;
    }
    setBusy(true);
    try {
      await officerLogin(email, password);
      window.location.reload();
    } catch (err) {
      setBusy(false);
      if (err instanceof ApiError && err.statusCode === 401) {
        setError(t("ईमेल या पासवर्ड सही नहीं है।", "That email or password is not correct."));
      } else if (err instanceof ApiError && err.statusCode === 429) {
        setError(t("बहुत अधिक प्रयास। एक मिनट बाद फिर कोशिश करें।", "Too many attempts. Try again in a minute."));
      } else {
        setError(t("सर्वर से जुड़ नहीं सके। थोड़ी देर बाद फिर कोशिश करें।", "Could not reach the server. Try again shortly."));
      }
    }
  };

  const fillDemo = () => {
    if (!options?.demo_account) return;
    setMode("password");
    setEmail(options.demo_account.email);
    setPassword(options.demo_account.password);
    setError(null);
  };

  const canClose = Boolean(options && !options.sign_in_required);

  return (
    <div className="officer-signin" role="dialog" aria-modal="true" aria-labelledby="officer-signin-title"
      data-testid="officer-key-dialog"
      onKeyDown={(event) => { if (event.key === "Escape" && canClose) setOpen(false); }}>
      <form className="officer-signin__card" onSubmit={signIn} noValidate>
        <div className="officer-signin__brand" aria-hidden="true">
          <img src="/desk/mark.svg" width={44} height={44} alt="" />
          <span className="officer-signin__rings" />
        </div>
        <h2 id="officer-signin-title">{t("अधिकारी साइन इन", "Officer sign-in")}</h2>
        <p className="officer-signin__lead">
          {hadKey
            ? t("आपका सत्र समाप्त हो गया है। फिर से साइन इन करें।", "Your session has ended. Please sign in again.")
            : t("शिकायत सूची, मानचित्र और प्रशासन के लिए साइन इन करें।", "Sign in to open the complaint queue, map and administration.")}
        </p>

        {mode === "password" ? (
          <>
            <label className="officer-signin__field">
              <span>{t("ईमेल", "Email")}</span>
              <input ref={emailInput} type="email" inputMode="email" autoComplete="username" value={email}
                onChange={(e) => setEmail(e.target.value)} placeholder="name@gmail.com" data-testid="officer-email" />
            </label>
            <label className="officer-signin__field">
              <span>{t("पासवर्ड", "Password")}</span>
              <span className="officer-signin__password">
                <input type={showPassword ? "text" : "password"} autoComplete="current-password" value={password}
                  onChange={(e) => setPassword(e.target.value)} data-testid="officer-password" />
                <button type="button" onClick={() => setShowPassword((v) => !v)} aria-pressed={showPassword}>
                  {showPassword ? t("छिपाएँ", "Hide") : t("दिखाएँ", "Show")}
                </button>
              </span>
            </label>
          </>
        ) : (
          <label className="officer-signin__field">
            <span>{t("प्रवेश कुंजी", "Access key")}</span>
            <input type="password" autoComplete="off" value={key} onChange={(e) => setKey(e.target.value)}
              data-testid="officer-key-input" autoFocus />
          </label>
        )}

        <p className="officer-signin__error" role="alert" aria-live="assertive">{error ?? ""}</p>

        <Button type="submit" disabled={busy} data-testid="officer-sign-in">
          {busy ? t("साइन इन हो रहा है…", "Signing in…") : t("साइन इन करें", "Sign in")}
        </Button>

        {options?.demo_account && mode === "password" && (
          <div className="officer-signin__demo" data-testid="officer-demo-login">
            <strong>{t("प्रदर्शन खाता", "Demo account")}</strong>
            <code>{options.demo_account.email}</code>
            <code>{options.demo_account.password}</code>
            <button type="button" onClick={fillDemo}>{t("भरें", "Fill in")}</button>
          </div>
        )}

        <div className="officer-signin__footer">
          {options?.key_login && (
            <button type="button" className="officer-signin__link" onClick={() => { setMode(mode === "key" ? "password" : "key"); setError(null); }}>
              {mode === "key" ? t("ईमेल से साइन इन करें", "Sign in with email") : t("प्रवेश कुंजी से साइन इन करें", "Use an access key")}
            </button>
          )}
          {canClose ? (
            <button type="button" className="officer-signin__link" onClick={() => setOpen(false)}>{t("बंद करें", "Close")}</button>
          ) : (
            <a className="officer-signin__link" href="/">{t("नागरिक सेवा पर जाएँ", "Go to citizen services")}</a>
          )}
        </div>
        <p className="officer-signin__note">{t("नागरिकों को शिकायत दर्ज करने या स्थिति देखने के लिए साइन इन की ज़रूरत नहीं है।", "Citizens never need to sign in to file or track a complaint.")}</p>
      </form>
    </div>
  );
}
