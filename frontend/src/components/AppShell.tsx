import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { fetchHealth, fetchWhoAmI, getOfficerKey, setOfficerKey, wakeServer, type WhoAmIResponse } from "@/lib/api";
import { useLocale } from "@/lib/locale";
import { AmbientBackdrop } from "./AmbientBackdrop";
import { OPEN_SIGN_IN_EVENT, OfficerKeyDialog } from "./OfficerKeyDialog";
import { ServerWakingNotice } from "./ServerWakingNotice";
import { Icon } from "./Icon";
import { SanketLogo } from "./SanketLogo";
import "@/styles/citizen-desk.css";
import "@/styles/citizen-account.css";
import "@/styles/workspace.css";

const OFFICER_LINKS = [
  ["/dashboard", "शिकायत सूची", "Complaint queue"],
  ["/loops", "अनुवर्ती कार्रवाई", "Follow-ups"],
  ["/heatmap", "ज़िला मानचित्र", "District map"],
  ["/briefing", "दैनिक सारांश", "Daily briefing"],
] as const;

const ADMIN_LINKS = [
  ["/admin", "प्रशासन", "Administration"],
  ["/admin/domain", "शिकायत वर्गीकरण", "Routing configuration"],
  ["/eval", "मॉडल मूल्यांकन", "Model evaluation"],
  ["/demo", "प्रदर्शन उपकरण", "Demo tools"],
] as const;

function isAt(path: string, section: string) {
  return path === section || (section !== "/" && path.startsWith(`${section}/`));
}

export interface AppShellProps { children: ReactNode }

export function AppShell({ children }: AppShellProps) {
  const { pathname } = useLocation();
  const { locale, setLocale, t } = useLocale();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuToggle = useRef<HTMLButtonElement>(null);
  const [demoServer, setDemoServer] = useState(false);
  const [whoami, setWhoami] = useState<WhoAmIResponse | null>(null);
  const adminMode = ["/admin", "/eval", "/demo", "/poster"].some((prefix) => isAt(pathname, prefix));
  const staffMode = adminMode || OFFICER_LINKS.some(([href]) => isAt(pathname, href));
  const links = adminMode ? ADMIN_LINKS : OFFICER_LINKS;
  const staffSignedIn = staffMode && Boolean(whoami?.officer || getOfficerKey());

  useEffect(() => setMenuOpen(false), [pathname]);
  useEffect(() => {
    wakeServer();
    void fetchHealth().then((health) => setDemoServer(health.app_env === "demo")).catch(() => {});
  }, []);
  useEffect(() => {
    if (staffMode) void fetchWhoAmI().then(setWhoami).catch(() => setWhoami(null));
  }, [staffMode]);

  if (!staffMode) return <CitizenDesk pathname={pathname} demoServer={demoServer}>{children}</CitizenDesk>;

  const renderNavigation = () => links.map(([href, hi, en]) => {
    const active = href === "/admin" ? pathname === href : isAt(pathname, href) || (
      href === "/demo" && pathname === "/poster"
    );
    return <Link key={href} to={href} aria-current={active ? "page" : undefined} onClick={() => setMenuOpen(false)}>
      {t(hi, en)}
    </Link>;
  });
  const signOut = () => {
    setOfficerKey(null);
    window.location.reload();
  };

  const workspaceName = adminMode ? t("प्रशासन", "Administration") : t("अधिकारी कार्यक्षेत्र", "Officer workspace");
  const languageButton = (
    <button type="button" className="ws-language" aria-label={t("अंग्रेज़ी में देखें", "Switch to Hindi")}
      data-testid="language-toggle" onClick={() => setLocale(locale === "hi" ? "en" : "hi")}>
      <Icon name="globe" size={18} /><span lang={locale === "hi" ? "en" : "hi"}>{locale === "hi" ? "English" : "हिन्दी"}</span>
    </button>
  );

  return (
    <div className="sanket-shell ws-shell" data-workspace={adminMode ? "admin" : "officer"}>
      <a className="sanket-skip-link" href="#sanket-main">{t("मुख्य सामग्री पर जाएँ", "Skip to content")}</a>
      <AmbientBackdrop />
      <div className="ws-utility">
        <div className="ws-wrap ws-utility-inner">
          <span className="ws-region"><Icon name="shield" size={15} />{workspaceName} · {t("उत्तर प्रदेश", "Uttar Pradesh")}</span>
          <div className="ws-utility-right">
            {staffSignedIn ? (
              <span className="ws-session" data-testid="officer-identity">
                <Icon name="user" size={15} /><b>{whoami?.officer ?? t("अधिकारी", "Officer")}</b>
                <button type="button" onClick={signOut}>{t("साइन आउट", "Sign out")}</button>
              </span>
            ) : whoami && !whoami.keys_required ? (
              <span className="ws-session" data-testid="officer-identity">
                {t("विकास सर्वर", "Development server")}
                <button type="button" onClick={() => window.dispatchEvent(new CustomEvent(OPEN_SIGN_IN_EVENT))}>
                  {t("साइन इन", "Sign in")}
                </button>
              </span>
            ) : null}
            <Link className="ws-citizen-link" to="/">{t("नागरिक साइट", "Citizen site")} <Icon name="arrow" size={14} /></Link>
          </div>
        </div>
      </div>
      {demoServer && (
        <div className="workspace-demo-notice" role="note" data-testid="demo-banner">
          {t("यह प्रदर्शन काल्पनिक डेटा का उपयोग करता है। वास्तविक शिकायत के लिए 1076 पर कॉल करें।",
             "This demo uses synthetic data. For a real complaint, call 1076.")}
        </div>
      )}
      <header className="ws-header" onKeyDown={(event) => {
        if (event.key === "Escape" && menuOpen) {
          setMenuOpen(false);
          menuToggle.current?.focus();
        }
      }}>
        <div className="ws-wrap ws-mast">
          <Link className="ws-brand" to={adminMode ? "/admin" : "/dashboard"} aria-label={`Sanket · ${workspaceName}`}>
            <SanketLogo size="sm" tag={workspaceName} />
          </Link>
          <nav className="ws-nav" aria-label={t("मुख्य नेविगेशन", "Main navigation")}>
            {renderNavigation()}
          </nav>
          <div className="ws-actions">
            <div className="ws-switch" role="group" aria-label={t("कार्यक्षेत्र", "Workspace")}>
              <Link to="/dashboard" aria-current={!adminMode ? "true" : undefined}>{t("अधिकारी", "Officer")}</Link>
              <Link to="/admin" aria-current={adminMode ? "true" : undefined}>{t("प्रशासन", "Admin")}</Link>
            </div>
            {languageButton}
            <button ref={menuToggle} type="button" className="ws-menu-toggle" aria-expanded={menuOpen}
              aria-controls="sanket-navigation-drawer" onClick={() => setMenuOpen((open) => !open)}>
              <Icon name={menuOpen ? "close" : "menu"} size={18} />{menuOpen ? t("बंद करें", "Close") : t("मेनू", "Menu")}
            </button>
          </div>
        </div>
        <nav id="sanket-navigation-drawer" className="ws-drawer" data-open={menuOpen} aria-label={t("नेविगेशन मेनू", "Navigation menu")}>
          {renderNavigation()}
          <Link to={adminMode ? "/dashboard" : "/admin"}>
            {adminMode ? t("अधिकारी कार्यक्षेत्र", "Officer workspace") : t("प्रशासन", "Administration")}
          </Link>
          <Link to="/">{t("नागरिक साइट", "Citizen site")}</Link>
        </nav>
      </header>
      <ServerWakingNotice />
      <main id="sanket-main" className="sanket-content" tabIndex={-1}>{children}</main>
      <OfficerKeyDialog />
      <footer className="ws-footer">
        <div className="ws-wrap ws-footer-inner">
          <SanketLogo size="sm" inverted />
          <span className="ws-footer-note">{t("आपकी पुष्टि के बिना कोई शिकायत बंद नहीं होती।", "No complaint closes without the citizen's confirmation.")}</span>
          <Link to="/">{t("नागरिक साइट", "Citizen site")}</Link>
          <Link to="/about">{t("SANKET के बारे में", "About SANKET")}</Link>
          <Link to="/future">{t("आगे की योजना", "Future plans")}</Link>
          <Link to="/privacy">{t("गोपनीयता", "Privacy")}</Link>
          <a href="tel:1076"><Icon name="phone" size={16} />1076</a>
        </div>
      </footer>
    </div>
  );
}

// Top navigation holds only what citizens switch between; the home page's own sections
// (services, how it works, videos, FAQ) are reached from the home page, not the header.
const CITIZEN_NAV = [
  ["/track", "search", "स्थिति देखें", "Track"],
  ["/my-complaints", "ticket", "मेरी शिकायतें", "My complaints"],
  ["/sahayak", "message", "सहायक", "Sahayak"],
  ["/help", "help", "मदद", "Help"],
  ["/future", "sparkle", "आगे की योजना", "Future plans"],
] as const;

function CitizenDesk({ pathname, demoServer, children }: AppShellProps & { pathname: string; demoServer: boolean }) {
  const { locale, setLocale, t } = useLocale();
  const home = pathname === "/";
  const mobileLinks = [
    ["/", "home", "मुखपृष्ठ", "Home"],
    ["/intake", "pen", "शिकायत करें", "File"],
    ["/track", "search", "स्थिति", "Track"],
    ["/my-complaints", "ticket", "मेरी शिकायतें", "My complaints"],
    ["/sahayak", "message", "सहायक", "Sahayak"],
  ] as const;
  return (
    <div className="approved-desk">
      <a className="skip" href="#sanket-main">{t("मुख्य सामग्री पर जाएँ", "Skip to content")}</a>
      <div className="utility">
        <div className="wrap utility-inner">
          <span className="region"><Icon name="pin" />{t("उत्तर प्रदेश", "Uttar Pradesh")}</span>
          <div className="help-numbers">
            <a href="tel:1076"><Icon name="phone" />{t("हेल्पलाइन", "Helpline")} <b>1076</b></a>
            <span className="bar" aria-hidden="true" />
            <a href="tel:112">{t("आपातकाल", "Emergency")} <b>112</b></a>
          </div>
        </div>
      </div>
      {demoServer && <div className="workspace-demo-notice" role="note" data-testid="demo-banner">
        {t("यह प्रदर्शन काल्पनिक डेटा का उपयोग करता है। वास्तविक शिकायत के लिए 1076 पर कॉल करें।", "This demo uses synthetic data. For a real complaint, call 1076.")}
      </div>}
      <header>
        <div className="wrap mast">
          <Link className="brand" to="/" aria-label="Sanket"><img src="/desk/mark.svg" width={42} height={42} alt="" /><span>Sanket</span></Link>
          <nav className="main-nav" aria-label={t("मुख्य नेविगेशन", "Main navigation")}>
            {CITIZEN_NAV.map(([path, icon, hi, en]) => {
              const current = isAt(pathname, path);
              return <Link key={path} to={path} className={current ? "current" : undefined} aria-current={current ? "page" : undefined}>
                <Icon name={icon} size={17} />{t(hi, en)}
              </Link>;
            })}
          </nav>
          <div className="mast-actions">
            <button type="button" className="language" data-testid="language-toggle"
              aria-label={t("अंग्रेज़ी में देखें", "Switch to Hindi")} onClick={() => setLocale(locale === "hi" ? "en" : "hi")}>
              <Icon name="globe" /><span lang={locale === "hi" ? "en" : "hi"}>{locale === "hi" ? "English" : "हिन्दी"}</span>
            </button>
            <span className="v-rule" aria-hidden="true" />
            <Link className="ask mast-file" to="/intake" aria-current={isAt(pathname, "/intake") ? "page" : undefined}>
              <Icon name="pen" />{t("शिकायत दर्ज करें", "File a complaint")}
            </Link>
          </div>
        </div>
      </header>
      <ServerWakingNotice />
      <main id="sanket-main" tabIndex={-1} className={home ? undefined : "sanket-content"}>{children}</main>
      {!home && <CitizenNextSteps pathname={pathname} />}
      <footer>
        <div className="wrap footer-inner">
          <Link className="brand" to="/" aria-label="Sanket"><img src="/desk/mark.svg" width={36} height={36} alt="" /><span>Sanket</span></Link>
          <span>{t("उत्तर प्रदेश शिकायत सहायता", "Uttar Pradesh grievance assistance")}</span>
          <Link to="/privacy">{t("आपका डेटा", "Your data")}</Link>
          <Link to="/my-complaints">{t("मेरी शिकायतें", "My complaints")}</Link>
          <Link to="/future">{t("आज और आगे", "Today and next")}</Link>
          <a href="tel:1076"><Icon name="phone" />{t("हेल्पलाइन 1076", "Helpline 1076")}</a>
          <Link to="/dashboard">{t("अधिकारी प्रवेश", "Officer access")}</Link>
        </div>
      </footer>
      <nav className="citizen-mobile-nav" aria-label={t("नागरिक सेवाएँ", "Citizen services")}>
        {mobileLinks.map(([path, icon, hi, en]) => <Link key={path} to={path} aria-current={isAt(pathname, path) ? "page" : undefined}>
          <Icon name={icon} size={20} /><span>{t(hi, en)}</span>
        </Link>)}
      </nav>
    </div>
  );
}

const CITIZEN_TASKS = [
  ["/intake", "pen", "शिकायत दर्ज करें", "File a complaint", "लिखकर, बोलकर या फ़ोटो से", "By text, voice or photo"],
  ["/track", "search", "स्थिति देखें", "Track a complaint", "टिकट नंबर या फ़ोन कोड से", "With your ticket or phone code"],
  ["/my-complaints", "ticket", "मेरी शिकायतें", "My complaints", "इस फ़ोन पर सहेजी गई", "Saved on this phone"],
  ["/sahayak", "message", "सहायक से पूछें", "Ask Sahayak", "24x7 हिन्दी में मदद", "Help in Hindi, day and night"],
  ["/help", "book", "उपयोग पुस्तिका", "User guide", "हर कदम चित्रों के साथ", "Every step, with pictures"],
] as const;

/** Links every citizen page to the other things a citizen does next. */
function CitizenNextSteps({ pathname }: { pathname: string }) {
  const { t } = useLocale();
  const tasks = CITIZEN_TASKS.filter(([path]) => !isAt(pathname, path)).slice(0, 4);
  if (!["/intake", "/track", "/my-complaints", "/sahayak", "/help", "/privacy"].some((p) => isAt(pathname, p))) return null;
  return (
    <section className="wrap citizen-next" aria-labelledby="citizen-next-title">
      <h2 id="citizen-next-title">{t("आप यह भी कर सकते हैं", "You can also")}</h2>
      <ul>
        {tasks.map(([path, icon, hi, en, hintHi, hintEn]) => (
          <li key={path}>
            <Link to={path}>
              <span className="citizen-next-icon"><Icon name={icon} size={20} /></span>
              <span><strong>{t(hi, en)}</strong><small>{t(hintHi, hintEn)}</small></span>
              <Icon name="arrow" size={16} />
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
