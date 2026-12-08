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

  return (
    <div className="sanket-shell">
      <a className="sanket-skip-link" href="#sanket-main">{t("मुख्य सामग्री पर जाएँ", "Skip to content")}</a>
      <AmbientBackdrop />
      {demoServer && (
        <div className="workspace-demo-notice" role="note" data-testid="demo-banner">
          {t("यह प्रदर्शन काल्पनिक डेटा का उपयोग करता है। वास्तविक शिकायत के लिए 1076 पर कॉल करें।",
             "This demo uses synthetic data. For a real complaint, call 1076.")}
        </div>
      )}
      <header className="sanket-header" onKeyDown={(event) => {
        if (event.key === "Escape" && menuOpen) {
          setMenuOpen(false);
          menuToggle.current?.focus();
        }
      }}>
        <div className="sanket-header-inner">
          <Link to={adminMode ? "/admin" : staffMode ? "/dashboard" : "/"} aria-label={t("संकेत", "SANKET")}>
            <SanketLogo size="sm" />
          </Link>
          <nav className="sanket-desktop-nav workspace-navigation" aria-label={t("मुख्य नेविगेशन", "Main navigation")}>
            {renderNavigation()}
          </nav>
          <div className="workspace-header-actions">
            <Link className="sanket-header-action workspace-secondary-action" to={adminMode ? "/dashboard" : "/admin"}>
              {adminMode ? t("अधिकारी", "Officer workspace") : t("प्रशासन", "Administration")}
            </Link>
            <button
              type="button"
              className="sanket-header-action"
              aria-label={t("अंग्रेज़ी में देखें", "Switch to Hindi")}
              data-testid="language-toggle"
              onClick={() => setLocale(locale === "hi" ? "en" : "hi")}
            >
              <span lang={locale === "hi" ? "en" : "hi"}>{locale === "hi" ? "English" : "हिन्दी"}</span>
            </button>
            <button
              ref={menuToggle}
              type="button"
              className="sanket-nav-toggle"
              aria-expanded={menuOpen}
              aria-controls="sanket-navigation-drawer"
              onClick={() => setMenuOpen((open) => !open)}
            >
              {menuOpen ? t("बंद करें", "Close") : t("मेनू", "Menu")}
            </button>
          </div>
        </div>
        <nav id="sanket-navigation-drawer" className="sanket-mobile-drawer workspace-navigation" data-open={menuOpen}
          aria-label={t("नेविगेशन मेनू", "Navigation menu")}>
          {renderNavigation()}
          <Link to="/">{t("नागरिक सेवा", "Citizen site")}</Link>
          <Link to={adminMode ? "/dashboard" : "/admin"}>
            {adminMode ? t("अधिकारी कार्यक्षेत्र", "Officer workspace") : t("प्रशासन", "Administration")}
          </Link>
        </nav>
      </header>
      <div className="sanket-main-wrap">
        <ServerWakingNotice />
        {staffSignedIn ? (
          <div className="workspace-session" data-testid="officer-identity">
            <span><Icon name="user" size={16} />{whoami?.officer ?? t("अधिकारी सत्र", "Officer session")}</span>
            <button type="button" onClick={signOut}>{t("साइन आउट", "Sign out")}</button>
          </div>
        ) : whoami && !whoami.keys_required && (
          <div className="workspace-session" data-testid="officer-identity">
            <span>{t("विकास सर्वर: अधिकारी पेज खुले हैं", "Development server: officer pages are open")}</span>
            <button type="button" onClick={() => window.dispatchEvent(new CustomEvent(OPEN_SIGN_IN_EVENT))}>
              {t("साइन इन करें", "Sign in")}
            </button>
          </div>
        )}
        <main id="sanket-main" className="sanket-content" tabIndex={-1}>{children}</main>
        <OfficerKeyDialog />
        <footer className="site-footer ui-on-dark">
          <div className="site-footer-inner">
            <div className="site-footer-brand">
              <SanketLogo size="sm" inverted />
              <p>{t("उत्तर प्रदेश के नागरिकों के लिए शिकायत सहायता: लिखकर, बोलकर या फ़ोटो से शिकायत करें और समाधान की पुष्टि खुद करें।",
                    "Grievance assistance for Uttar Pradesh: file by text, voice or photo, and confirm the fix yourself.")}</p>
            </div>
            <nav aria-labelledby="footer-citizen">
              <h2 id="footer-citizen">{t("नागरिक", "Citizens")}</h2>
              <ul>
                <li><Link to="/intake">{t("शिकायत दर्ज करें", "File a complaint")}</Link></li>
                <li><Link to="/track">{t("स्थिति देखें", "Track a complaint")}</Link></li>
                <li><Link to="/sahayak">{t("सहायक", "Sahayak")}</Link></li>
                <li><Link to="/help">{t("उपयोग पुस्तिका", "User guide")}</Link></li>
              </ul>
            </nav>
            <nav aria-labelledby="footer-help">
              <h2 id="footer-help">{t("हेल्पलाइन", "Helplines")}</h2>
              <ul>
                <li><a className="site-footer-helpline" href="tel:1076"><strong>1076</strong><span>{t("जनसुनवाई हेल्पलाइन", "Public grievance helpline")}</span></a></li>
                <li><a className="site-footer-helpline" href="tel:112"><strong>112</strong><span>{t("आपात स्थिति", "Emergency")}</span></a></li>
              </ul>
            </nav>
            <nav aria-labelledby="footer-more">
              <h2 id="footer-more">{t("अन्य", "More")}</h2>
              <ul>
                <li><Link to="/privacy">{t("गोपनीयता सूचना", "Privacy notice")}</Link></li>
                <li><Link to="/about">{t("SANKET के बारे में", "About SANKET")}</Link></li>
                <li><Link to="/dashboard">{t("अधिकारी कार्यक्षेत्र", "Officer workspace")}</Link></li>
                <li><Link to="/admin">{t("प्रशासन", "Administration")}</Link></li>
              </ul>
            </nav>
          </div>
          <div className="site-footer-bottom">
            <span>{t("आपकी पुष्टि के बिना कोई शिकायत बंद नहीं होती।", "No complaint closes without your confirmation.")}</span>
            <span>SANKET · {t("उत्तर प्रदेश जनसुनवाई सहायता", "Uttar Pradesh grievance assistance")}</span>
          </div>
        </footer>
      </div>
    </div>
  );
}

function CitizenDesk({ pathname, demoServer, children }: AppShellProps & { pathname: string; demoServer: boolean }) {
  const { locale, setLocale, t } = useLocale();
  const home = pathname === "/";
  const mobileLinks = [
    ["/", "home", "मुखपृष्ठ", "Home"],
    ["/intake", "pen", "शिकायत करें", "File"],
    ["/track", "search", "स्थिति", "Track"],
    ["/my-complaints", "ticket", "मेरी शिकायतें", "My complaints"],
    ["/help", "help", "मदद", "Help"],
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
            <Link className={home ? "current" : undefined} aria-current={home ? "page" : undefined} to="/">{t("मुखपृष्ठ", "Home")}</Link>
            <Link to="/#services">{t("सेवाएँ", "Services")}</Link>
            <Link to="/help" className={pathname === "/help" ? "current" : undefined} aria-current={pathname === "/help" ? "page" : undefined}>
              {t("उपयोगकर्ता गाइड", "User guide")}
            </Link>
            <Link to="/my-complaints" className={pathname === "/my-complaints" ? "current" : undefined}
              aria-current={pathname === "/my-complaints" ? "page" : undefined}>{t("मेरी शिकायतें", "My complaints")}</Link>
          </nav>
          <div className="mast-actions">
            <button type="button" className="language" data-testid="language-toggle"
              aria-label={t("अंग्रेज़ी में देखें", "Switch to Hindi")} onClick={() => setLocale(locale === "hi" ? "en" : "hi")}>
              <Icon name="globe" /><span lang={locale === "hi" ? "en" : "hi"}>{locale === "hi" ? "English" : "हिन्दी"}</span>
            </button>
            <span className="v-rule" aria-hidden="true" />
            <Link className="ask" to="/sahayak"><Icon name="message" />{t("सहायक से पूछें", "Ask Sahayak")}</Link>
          </div>
        </div>
      </header>
      <ServerWakingNotice />
      <main id="sanket-main" tabIndex={-1} className={home ? undefined : "sanket-content"}>{children}</main>
      <footer>
        <div className="wrap footer-inner">
          <Link className="brand" to="/" aria-label="Sanket"><img src="/desk/mark.svg" width={36} height={36} alt="" /><span>Sanket</span></Link>
          <span>{t("उत्तर प्रदेश शिकायत सहायता", "Uttar Pradesh grievance assistance")}</span>
          <Link to="/privacy">{t("आपका डेटा", "Your data")}</Link>
          <Link to="/my-complaints">{t("मेरी शिकायतें", "My complaints")}</Link>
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
