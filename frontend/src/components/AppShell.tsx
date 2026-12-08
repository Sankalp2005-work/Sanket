import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { fetchHealth, fetchWhoAmI, getOfficerKey, setOfficerKey, type WhoAmIResponse } from "@/lib/api";
import { useLocale } from "@/lib/locale";
import { AmbientBackdrop } from "./AmbientBackdrop";
import { OfficerKeyDialog } from "./OfficerKeyDialog";
import { SanketLogo } from "./SanketLogo";

const CITIZEN_LINKS = [
  ["/", "मुखपृष्ठ", "Home"],
  ["/intake", "शिकायत दर्ज करें", "File a complaint"],
  ["/track", "स्थिति देखें", "Track"],
  ["/sahayak", "सहायक", "Sahayak"],
] as const;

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
  const links = adminMode ? ADMIN_LINKS : staffMode ? OFFICER_LINKS : CITIZEN_LINKS;
  const staffSignedIn = staffMode && Boolean(whoami?.officer || getOfficerKey());

  useEffect(() => setMenuOpen(false), [pathname]);
  useEffect(() => {
    void fetchHealth().then((health) => setDemoServer(health.app_env === "demo")).catch(() => {});
  }, []);
  useEffect(() => {
    if (staffMode) void fetchWhoAmI().then(setWhoami).catch(() => setWhoami(null));
  }, [staffMode]);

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
            <Link className="sanket-header-action workspace-secondary-action" to={adminMode ? "/dashboard" : staffMode ? "/admin" : "/dashboard"}>
              {adminMode ? t("अधिकारी", "Officer workspace") : staffMode ? t("प्रशासन", "Administration") : t("अधिकारी प्रवेश", "Officer access")}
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
          <Link to={staffMode ? "/" : "/dashboard"}>{staffMode ? t("नागरिक सेवा", "Citizen site") : t("अधिकारी प्रवेश", "Officer access")}</Link>
          {staffMode && <Link to={adminMode ? "/dashboard" : "/admin"}>
            {adminMode ? t("अधिकारी कार्यक्षेत्र", "Officer workspace") : t("प्रशासन", "Administration")}
          </Link>}
        </nav>
      </header>
      <div className="sanket-main-wrap">
        {staffSignedIn && (
          <div className="workspace-session" data-testid="officer-identity">
            <span>{whoami?.officer ?? t("अधिकारी सत्र", "Officer session")}</span>
            <button type="button" onClick={signOut}>{t("सत्र समाप्त करें", "Sign out")}</button>
          </div>
        )}
        <main id="sanket-main" className="sanket-content" tabIndex={-1}>{children}</main>
        <OfficerKeyDialog />
        <footer className="workspace-footer">
          <div>
            <SanketLogo size="sm" />
            <nav aria-label={t("अतिरिक्त लिंक", "Additional links")}>
              <Link to="/">{t("नागरिक सेवा", "Citizen site")}</Link>
              <Link to="/privacy">{t("गोपनीयता सूचना", "Privacy notice")}</Link>
              <Link to="/dashboard">{t("अधिकारी कार्यक्षेत्र", "Officer workspace")}</Link>
              <Link to="/admin">{t("प्रशासन", "Administration")}</Link>
            </nav>
          </div>
        </footer>
      </div>
    </div>
  );
}
