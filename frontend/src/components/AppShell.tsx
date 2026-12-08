import { motion } from "framer-motion";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { fetchDomainConfigs, fetchHealth, fetchWhoAmI, getOfficerKey, setOfficerKey, type WhoAmIResponse } from "@/lib/api";
import { AmbientBackdrop } from "./AmbientBackdrop";
import { OfficerKeyDialog } from "./OfficerKeyDialog";
import { SanketLogo } from "./SanketLogo";

interface NavItem {
  href: string;
  label: string;
}

// Citizens see only what they came to do, in Hindi first. Officers (and demo judges) get
// their own menu once they are on an officer page; the two are linked from each other.
const CITIZEN_NAV: NavItem[] = [
  { href: "/", label: "होम · Home" },
  { href: "/intake", label: "शिकायत करें · File" },
  { href: "/track", label: "स्थिति · Track" },
  { href: "/sahayak", label: "सहायक · Sahayak" },
  { href: "/privacy", label: "गोपनीयता · Privacy" },
];

const OFFICER_NAV: NavItem[] = [
  { href: "/dashboard", label: "Queue" },
  { href: "/loops", label: "Follow-ups" },
  { href: "/heatmap", label: "Heatmap" },
  { href: "/briefing", label: "Briefing" },
];

const OFFICER_TOOLS: NavItem[] = [
  { href: "/eval", label: "Evaluation" },
  { href: "/admin/domain", label: "Routing domain" },
  { href: "/poster", label: "QR posters" },
  { href: "/demo/whatsapp", label: "WhatsApp demo" },
  { href: "/demo/phone", label: "Phone demo" },
  { href: "/about", label: "Project overview" },
];

const OFFICER_PREFIXES = ["/about", "/dashboard", "/loops", "/heatmap", "/briefing", "/eval", "/poster", "/demo", "/admin"];
export const isOfficerPath = (path: string) =>
  OFFICER_PREFIXES.some((p) => path === p || path.startsWith(`${p}/`));

const isActivePath = (pathname: string, href: string) =>
  href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);

const footerHeading = {
  fontWeight: 700,
  fontSize: "0.75rem",
  letterSpacing: "0.08em",
  textTransform: "uppercase",
  color: "var(--text-muted)",
} as const;

export interface AppShellProps {
  children: ReactNode;
}

export function AppShell({ children }: AppShellProps) {
  const { pathname } = useLocation();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const menuToggle = useRef<HTMLButtonElement>(null);
  const [scrolled, setScrolled] = useState(false);
  const [activeDomainLabel, setActiveDomainLabel] =
    useState<string>("jansunwai_1076");
  const [demoServer, setDemoServer] = useState(false);
  const [whoami, setWhoami] = useState<WhoAmIResponse | null>(null);
  const officerMode = isOfficerPath(pathname);
  const navItems = officerMode ? OFFICER_NAV : CITIZEN_NAV;
  const officerSignedIn = Boolean(whoami?.officer || getOfficerKey());

  // Screen readers and translators: citizen pages are Hindi-first, officer pages English.
  useEffect(() => {
    document.documentElement.lang = officerMode ? "en" : "hi";
  }, [officerMode]);

  useEffect(() => {
    setDrawerOpen(false);
  }, [pathname]);

  useEffect(() => {
    void fetchHealth()
      .then((h) => setDemoServer(h.app_env === "demo"))
      .catch(() => {
        // No banner when the API is unreachable.
      });
  }, []);

  useEffect(() => {
    if (!officerMode) return;
    const syncActiveDomain = () => {
      void fetchDomainConfigs()
        .then((list) => {
          const active = list.find((c) => c.is_active);
          if (active) setActiveDomainLabel(active.domain_name);
        })
        .catch(() => {
          // Keep current label when backend is unreachable.
        });
    };
    syncActiveDomain();
    void fetchWhoAmI()
      .then(setWhoami)
      .catch(() => setWhoami(null));
    window.addEventListener("sanket:domain-switched", syncActiveDomain);
    return () => {
      window.removeEventListener("sanket:domain-switched", syncActiveDomain);
    };
  }, [officerMode]);

  useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 12);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <div className="sanket-shell" data-officer={officerMode}>
      <a className="sanket-skip-link" href="#sanket-main">
        {officerMode ? "Skip to content" : "मुख्य सामग्री पर जाएँ · Skip to content"}
      </a>
      <AmbientBackdrop />

      {demoServer && (
        <div
          role="note"
          data-testid="demo-banner"
          style={{
            position: "relative",
            zIndex: 31,
            padding: "6px 16px",
            textAlign: "center",
            fontSize: "0.8125rem",
            fontWeight: 600,
            backgroundColor: "var(--accent-primary)",
            color: "var(--accent-primary-contrast)",
          }}
        >
          डेमो सर्वर: यहाँ का सारा डेटा काल्पनिक है, असली शिकायत के लिए 1076 पर कॉल करें। · Demo server with
          synthetic data. For a real complaint call 1076.
        </div>
      )}

      {/* Clean Stone Editorial Navbar (matching mockup) */}
      <header className="sanket-header" data-scrolled={scrolled} onKeyDown={(event) => {
        if (event.key === "Escape" && drawerOpen) {
          setDrawerOpen(false);
          menuToggle.current?.focus();
        }
      }}>
        <div className="sanket-header-inner">
          <Link to={officerMode ? "/dashboard" : "/"} aria-label={officerMode ? "SANKET officer queue" : "SANKET Home"}>
            <SanketLogo size="sm" />
          </Link>

          <nav
            className="sanket-desktop-nav"
            aria-label={officerMode ? "Officer navigation" : "Citizen navigation"}
          >
            {navItems.map((item) => {
              const isActive = isActivePath(pathname, item.href);

              return (
                <Link
                  key={item.href}
                  to={item.href}
                  aria-current={isActive ? "page" : undefined}
                  style={{
                    position: "relative",
                    display: "inline-flex",
                    alignItems: "center",
                    height: "100%",
                    padding: "0 4px",
                    fontSize: "0.9375rem",
                    fontWeight: isActive ? 700 : 500,
                    color: isActive
                      ? "var(--text-primary)"
                      : "var(--text-secondary)",
                    transition: "color 0.18s ease",
                    whiteSpace: "nowrap",
                  }}
                >
                  <span>{item.label}</span>
                  {isActive && (
                    <motion.span
                      layoutId="sanket-nav-underline"
                      transition={{
                        type: "spring",
                        stiffness: 420,
                        damping: 34,
                      }}
                      style={{
                        position: "absolute",
                        left: 0,
                        right: 0,
                        bottom: 10,
                        height: 2.5,
                        borderRadius: "var(--radius-pill)",
                        backgroundColor: "var(--accent-primary)",
                      }}
                    />
                  )}
                </Link>
              );
            })}
          </nav>

          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            {officerMode && (
              <Link
                to="/admin/domain"
                className="sanket-hide-narrow"
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 6,
                  padding: "7px 14px",
                  borderRadius: "var(--radius-pill)",
                  border: "1px solid var(--border-subtle)",
                  backgroundColor: "var(--bg-elevated)",
                  fontSize: "0.8125rem",
                  fontWeight: 500,
                  color: "var(--text-secondary)",
                  fontFamily: "var(--font-mono)",
                }}
                title="Active routing domain configuration"
              >
                {activeDomainLabel}
              </Link>
            )}

            {officerMode && officerSignedIn && (
              <span
                className="sanket-hide-narrow"
                data-testid="officer-identity"
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 6,
                  padding: "5px 10px",
                  borderRadius: "var(--radius-pill)",
                  border: "1px solid var(--border-subtle)",
                  backgroundColor: "var(--bg-canvas)",
                  fontSize: "0.75rem",
                  color: "var(--text-secondary)",
                  fontFamily: "var(--font-mono)",
                }}
                title={whoami?.officer ? "Verified personal officer key" : "Signed in with officer key"}
              >
                {whoami?.officer ? `👤 ${whoami.officer}` : "🔑 Officer key"}
                <button
                  type="button"
                  onClick={() => {
                    setOfficerKey(null);
                    window.location.reload();
                  }}
                  style={{
                    border: "none",
                    background: "transparent",
                    padding: 0,
                    cursor: "pointer",
                    color: "var(--accent-primary)",
                    fontSize: "0.75rem",
                    fontWeight: 600,
                  }}
                >
                  Sign out
                </button>
              </span>
            )}

            {officerMode ? (
              <Link to="/" className="sanket-hide-narrow sanket-header-action">Citizen site</Link>
            ) : pathname !== "/" && pathname !== "/intake" && (
              <Link to="/intake" className="sanket-hide-narrow sanket-header-action" data-testid="header-file">
                शिकायत करें
              </Link>
            )}

            <button
              ref={menuToggle}
              type="button"
              className="sanket-nav-toggle"
              aria-label={officerMode ? "Officer tools and navigation" : "मेनू · Toggle navigation menu"}
              aria-expanded={drawerOpen}
              aria-controls="sanket-navigation-drawer"
              onClick={() => setDrawerOpen((prev) => !prev)}
            >
              {officerMode ? (drawerOpen ? "Close" : "More") : (drawerOpen ? "बंद · Close" : "मेनू · Menu")}
            </button>
          </div>
        </div>

        <nav
          id="sanket-navigation-drawer"
          className="sanket-mobile-drawer"
          data-open={drawerOpen}
          aria-label={officerMode ? "Officer tools and shortcuts" : "Citizen menu"}
        >
          {[
            ...navItems,
            ...(officerMode ? OFFICER_TOOLS : []),
            officerMode
              ? { href: "/", label: "← नागरिक साइट · Citizen site" }
              : { href: "/dashboard", label: "अधिकारी · Officer console →" },
          ].map((item) => {
            const isActive = isActivePath(pathname, item.href);

            return (
              <Link
                key={item.href}
                to={item.href}
                aria-current={isActive ? "page" : undefined}
                className={officerMode && navItems.includes(item) ? "sanket-drawer-primary" : undefined}
                onClick={() => setDrawerOpen(false)}
                style={{
                  padding: "10px 14px",
                  borderRadius: "var(--radius-sm)",
                  fontSize: "0.875rem",
                  fontWeight: isActive ? 700 : 500,
                  backgroundColor: isActive
                    ? "var(--accent-primary-soft)"
                    : "transparent",
                  color: isActive
                    ? "var(--accent-primary)"
                    : "var(--text-primary)",
                }}
              >
                {item.label}
              </Link>
            );
          })}
          {officerMode && officerSignedIn && (
            <button
              type="button"
              onClick={() => {
                setOfficerKey(null);
                window.location.reload();
              }}
              style={{
                padding: "10px 14px",
                borderRadius: "var(--radius-sm)",
                border: "none",
                background: "transparent",
                textAlign: "left",
                fontSize: "0.875rem",
                fontWeight: 600,
                color: "var(--accent-primary)",
                cursor: "pointer",
              }}
            >
              Sign out officer{whoami?.officer ? ` (${whoami.officer})` : ""}
            </button>
          )}
        </nav>
      </header>

      <div className="sanket-main-wrap">
        <main id="sanket-main" className="sanket-content" tabIndex={-1}>{children}</main>
        <OfficerKeyDialog />

        <footer
          style={{
            borderTop: "1px solid var(--border-subtle)",
            backgroundColor: "var(--bg-surface)",
            marginTop: 48,
          }}
        >
          <div
            style={{
              maxWidth: 1320,
              margin: "0 auto",
              padding: "32px 28px",
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
              gap: 28,
              alignItems: "start",
            }}
          >
            <div style={{ display: "grid", gap: 10 }}>
              <SanketLogo size="sm" />
              <div
                style={{
                  fontSize: "0.8125rem",
                  color: "var(--text-secondary)",
                  maxWidth: 320,
                }}
              >
                {officerMode
                  ? "Smart Automated Navigation of Knowledge, Escalation & Triage — built for Uttar Pradesh public grievance operations."
                  : "उत्तर प्रदेश जनसुनवाई: आपकी शिकायत सही विभाग तक, और आपकी पुष्टि तक खुली। · Your complaint reaches the right office and stays open until you confirm."}
              </div>
            </div>

            {officerMode ? (
              <>
                <div style={{ display: "grid", gap: 8, fontSize: "0.8125rem" }}>
                  <div style={footerHeading}>Workspaces</div>
                  <Link to="/dashboard">Officer Triage Queue</Link>
                  <Link to="/heatmap">75-District UP Heatmap</Link>
                  <Link to="/briefing">Hindi Daily Briefing</Link>
                  <Link to="/poster">QR posters for offices and CSCs</Link>
                </div>
                <div style={{ display: "grid", gap: 8, fontSize: "0.8125rem" }}>
                  <div style={footerHeading}>Governance</div>
                  <Link to="/eval">Evaluation Scorecard</Link>
                  <Link to="/admin/domain">Zero-Code Domain Adapter</Link>
                  <span style={{ color: "var(--text-muted)" }}>
                    Pre-LLM PII Redaction • Append-Only Audit
                  </span>
                  <span style={{ color: "var(--text-muted)" }}>
                    No Auto-Closure • Officer Override Always Active
                  </span>
                </div>
              </>
            ) : (
              <>
                <div style={{ display: "grid", gap: 8, fontSize: "0.875rem" }}>
                  <div style={footerHeading}>मदद · Help</div>
                  <a href="tel:1076">📞 जनसुनवाई हेल्पलाइन 1076</a>
                  <a href="tel:112">🚨 आपात स्थिति · Emergency 112</a>
                  <Link to="/sahayak">🗣️ सहायक से पूछें · Ask Sahayak</Link>
                </div>
                <div style={{ display: "grid", gap: 8, fontSize: "0.875rem" }}>
                  <div style={footerHeading}>नागरिक · Citizens</div>
                  <Link to="/intake">शिकायत दर्ज करें · File a complaint</Link>
                  <Link to="/track">स्थिति देखें · Track</Link>
                  <Link to="/privacy">गोपनीयता सूचना · Privacy notice</Link>
                  <Link to="/dashboard" style={{ color: "var(--text-muted)" }}>
                    अधिकारी लॉगिन · Officer console
                  </Link>
                </div>
              </>
            )}
          </div>
        </footer>
      </div>
    </div>
  );
}
