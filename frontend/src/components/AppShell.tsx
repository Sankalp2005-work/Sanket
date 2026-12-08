import { motion } from "framer-motion";
import { useEffect, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { fetchDomainConfigs } from "@/lib/api";
import { AmbientBackdrop } from "./AmbientBackdrop";
import { Button } from "./Button";
import { OfficerKeyDialog } from "./OfficerKeyDialog";
import { SanketLogo } from "./SanketLogo";
import { SplashScreen } from "./SplashScreen";

interface NavItem {
  href: string;
  label: string;
}

const NAV_ITEMS: NavItem[] = [
  { href: "/intake", label: "Intake" },
  { href: "/track", label: "Track" },
  { href: "/dashboard", label: "Dashboard" },
  { href: "/loops", label: "Loops" },
  { href: "/heatmap", label: "Heatmap" },
  { href: "/briefing", label: "Briefing" },
  { href: "/eval", label: "Eval" },
  { href: "/sahayak", label: "Sahayak 24×7" },
  { href: "/demo/whatsapp", label: "WhatsApp" },
  { href: "/demo/phone", label: "Phone" },
  { href: "/privacy", label: "Privacy" },
  { href: "/admin/domain", label: "Domain" },
];

export interface AppShellProps {
  children: ReactNode;
}

export function AppShell({ children }: AppShellProps) {
  const { pathname } = useLocation();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const [activeDomainLabel, setActiveDomainLabel] =
    useState<string>("jansunwai_1076");

  useEffect(() => {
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
    window.addEventListener("sanket:domain-switched", syncActiveDomain);
    return () => {
      window.removeEventListener("sanket:domain-switched", syncActiveDomain);
    };
  }, []);

  useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 12);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <div className="sanket-shell">
      <SplashScreen />
      <AmbientBackdrop />

      {/* Clean Stone Editorial Navbar (matching mockup) */}
      <header className="sanket-header" data-scrolled={scrolled}>
        <div className="sanket-header-inner">
          <Link to="/" aria-label="SANKET Home">
            <SanketLogo size="sm" />
          </Link>

          <nav className="sanket-desktop-nav" aria-label="Primary navigation">
            {NAV_ITEMS.map((item) => {
              const isActive = pathname.startsWith(item.href);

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
            <Link
              to="/admin/domain"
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

            <Link to="/intake" style={{ display: "inline-flex" }}>
              <Button size="sm">Submit Grievance</Button>
            </Link>

            <Button
              variant="secondary"
              size="sm"
              className="sanket-nav-toggle"
              aria-label="Toggle navigation menu"
              aria-expanded={drawerOpen}
              onClick={() => setDrawerOpen((prev) => !prev)}
            >
              {drawerOpen ? "Close" : "Menu"}
            </Button>
          </div>
        </div>

        <nav
          className="sanket-mobile-drawer"
          data-open={drawerOpen}
          aria-label="Mobile navigation"
        >
          {[{ href: "/", label: "Overview" }, ...NAV_ITEMS].map((item) => {
            const isActive =
              item.href === "/"
                ? pathname === "/"
                : pathname.startsWith(item.href);

            return (
              <Link
                key={item.href}
                to={item.href}
                aria-current={isActive ? "page" : undefined}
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
        </nav>
      </header>

      <div className="sanket-main-wrap">
        <main className="sanket-content">{children}</main>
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
                Smart Automated Navigation of Knowledge, Escalation &amp;
                Triage — built for Uttar Pradesh public grievance operations.
              </div>
            </div>

            <div style={{ display: "grid", gap: 8, fontSize: "0.8125rem" }}>
              <div
                style={{
                  fontWeight: 700,
                  fontSize: "0.75rem",
                  letterSpacing: "0.08em",
                  textTransform: "uppercase",
                  color: "var(--text-muted)",
                }}
              >
                Workspaces
              </div>
              <Link to="/intake">Multimodal Citizen Intake</Link>
              <Link to="/dashboard">Officer Triage Queue</Link>
              <Link to="/heatmap">75-District UP Heatmap</Link>
              <Link to="/briefing">Hindi Daily Briefing</Link>
            </div>

            <div style={{ display: "grid", gap: 8, fontSize: "0.8125rem" }}>
              <div
                style={{
                  fontWeight: 700,
                  fontSize: "0.75rem",
                  letterSpacing: "0.08em",
                  textTransform: "uppercase",
                  color: "var(--text-muted)",
                }}
              >
                Governance
              </div>
              <Link to="/eval">Evaluation Scorecard</Link>
              <Link to="/admin/domain">Zero-Code Domain Adapter</Link>
              <span style={{ color: "var(--text-muted)" }}>
                Pre-LLM PII Redaction • Append-Only Audit
              </span>
              <span style={{ color: "var(--text-muted)" }}>
                No Auto-Closure • Officer Override Always Active
              </span>
            </div>
          </div>
        </footer>
      </div>
    </div>
  );
}
