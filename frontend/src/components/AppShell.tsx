"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";
import { Button } from "./Button";

interface NavItem {
  href: string;
  label: string;
  phaseHint: string;
}

const NAV_ITEMS: NavItem[] = [
  { href: "/intake", label: "Intake", phaseHint: "Phase 4/12/13" },
  { href: "/dashboard", label: "Officer Dashboard", phaseHint: "Phase 8" },
  { href: "/heatmap", label: "District Heatmap", phaseHint: "Phase 10" },
  { href: "/briefing", label: "Hindi Briefing", phaseHint: "Phase 11" },
  { href: "/eval", label: "Evaluation Scorecard", phaseHint: "Phase 15" },
  { href: "/admin/domain", label: "Domain Adapter", phaseHint: "Phase 14" },
  { href: "/", label: "System Status", phaseHint: "Phase 1/2" },
];

export interface AppShellProps {
  children: ReactNode;
}

export function AppShell({ children }: AppShellProps) {
  const pathname = usePathname();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="sanket-shell">
      <aside
        className="sanket-sidebar"
        data-open={sidebarOpen}
        aria-label="Primary navigation"
      >
        <div style={{ padding: "4px 8px 20px" }}>
          <div
            style={{
              fontSize: "1.25rem",
              fontWeight: 800,
              letterSpacing: "0.04em",
              color: "var(--accent-primary)",
            }}
          >
            SANKET
          </div>
          <div
            style={{
              fontSize: "0.75rem",
              color: "var(--text-muted)",
              marginTop: 2,
            }}
          >
            UP Grievance Triage Engine
          </div>
        </div>

        <nav style={{ display: "grid", gap: 4 }}>
          {NAV_ITEMS.map((item) => {
            const isActive =
              item.href === "/"
                ? pathname === "/"
                : pathname.startsWith(item.href);

            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={isActive ? "page" : undefined}
                onClick={() => setSidebarOpen(false)}
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  padding: "9px 12px",
                  borderRadius: "var(--radius-sm)",
                  fontSize: "0.875rem",
                  fontWeight: isActive ? 600 : 500,
                  backgroundColor: isActive
                    ? "var(--bg-elevated)"
                    : "transparent",
                  color: isActive
                    ? "var(--accent-primary)"
                    : "var(--text-secondary)",
                  borderLeft: isActive
                    ? "3px solid var(--accent-primary)"
                    : "3px solid transparent",
                }}
              >
                <span>{item.label}</span>
                <span
                  style={{
                    fontSize: "0.6875rem",
                    color: "var(--text-muted)",
                    fontFamily: "var(--font-mono)",
                  }}
                >
                  {item.phaseHint}
                </span>
              </Link>
            );
          })}
        </nav>

        <div
          style={{
            marginTop: "auto",
            padding: "12px 10px 0",
            borderTop: "1px solid var(--border-subtle)",
            fontSize: "0.75rem",
            color: "var(--text-muted)",
          }}
        >
          AI Kaushal Hackathon 2026
        </div>
      </aside>

      <div className="sanket-main-wrap">
        <header className="sanket-topbar">
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <Button
              variant="secondary"
              size="sm"
              className="sanket-nav-toggle"
              aria-expanded={sidebarOpen}
              aria-label="Toggle navigation menu"
              onClick={() => setSidebarOpen((prev) => !prev)}
            >
              Menu
            </Button>
            <span
              style={{
                fontSize: "0.875rem",
                color: "var(--text-secondary)",
                fontWeight: 500,
              }}
            >
              Har complaint ek signal hai — SANKET usse samajhta hai.
            </span>
          </div>

          <div
            style={{
              fontSize: "0.75rem",
              fontFamily: "var(--font-mono)",
              padding: "4px 10px",
              borderRadius: "var(--radius-pill)",
              backgroundColor: "var(--bg-elevated)",
              color: "var(--text-secondary)",
              border: "1px solid var(--border-strong)",
              whiteSpace: "nowrap",
            }}
          >
            Domain: Not Wired (Phase 14)
          </div>
        </header>

        <main className="sanket-content">{children}</main>
      </div>
    </div>
  );
}
