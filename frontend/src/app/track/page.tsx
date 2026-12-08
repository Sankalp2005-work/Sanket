"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import {
  Button,
  ComplaintJourneyTracker,
  EmptyState,
  ErrorBanner,
  LoadingSkeleton,
} from "@/components";
import {
  fetchGrievanceByTicketId,
  fetchGrievances,
  type GrievanceDetail,
  type GrievanceListItem,
} from "@/lib/api";

export default function TrackPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialTicketParam = searchParams.get("ticket") ?? "";

  const [ticketQuery, setTicketQuery] = useState(initialTicketParam);
  const [activeGrievance, setActiveGrievance] =
    useState<GrievanceDetail | null>(null);
  const [recentTickets, setRecentTickets] = useState<GrievanceListItem[]>([]);
  const [searching, setSearching] = useState(false);
  const [loadingRecent, setLoadingRecent] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const lookupTicket = useCallback(
    async (rawTicket: string) => {
      const cleaned = rawTicket.trim();
      if (!cleaned) {
        setError(
          "कृपया अपना शिकायत नंबर लिखें (जैसे: SANKET-2026-W12-001)।"
        );
        return;
      }
      setSearching(true);
      setError(null);
      try {
        const detail = await fetchGrievanceByTicketId(cleaned);
        setActiveGrievance(detail);
        setTicketQuery(detail.ticket_id);
        setSearchParams({ ticket: detail.ticket_id });
      } catch (err) {
        setActiveGrievance(null);
        setError(
          err instanceof Error
            ? err.message
            : `'${cleaned}' नंबर की कोई शिकायत नहीं मिली।`
        );
      } finally {
        setSearching(false);
      }
    },
    [setSearchParams]
  );

  useEffect(() => {
    let cancelled = false;
    void fetchGrievances({ limit: 5, abstained_first: false })
      .then((res) => {
        if (cancelled) return;
        setRecentTickets(res.items);
        if (!initialTicketParam && res.items.length > 0) {
          void lookupTicket(res.items[0].ticket_id);
        }
      })
      .catch(() => {
        // Optional helper chips
      })
      .finally(() => {
        if (!cancelled) setLoadingRecent(false);
      });

    if (initialTicketParam) {
      void lookupTicket(initialTicketParam);
    }

    return () => {
      cancelled = true;
    };
  }, [initialTicketParam, lookupTicket]);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void lookupTicket(ticketQuery);
  };

  return (
    <div style={{ display: "grid", gap: 20 }}>
      <header style={{ display: "grid", gap: 6 }}>
        <span
          style={{
            fontSize: "0.75rem",
            fontWeight: 700,
            letterSpacing: "0.06em",
            textTransform: "uppercase",
            color: "var(--accent-primary)",
          }}
        >
          आसान शिकायत ट्रैकर • Easy Complaint Tracker
        </span>
        <h1 style={{ margin: 0, fontSize: "1.625rem" }}>
          अपनी शिकायत कहाँ पहुँची? (Track Your Complaint)
        </h1>
        <p
          style={{
            margin: 0,
            fontSize: "0.9375rem",
            color: "var(--text-secondary)",
          }}
        >
          बस अपना शिकायत नंबर डालें और देखें कि अभी काम किस अधिकारी के पास और किस चरण में है।
        </p>
      </header>

      {/* Simple Search Card */}
      <section className="sanket-card" style={{ padding: 18, display: "grid", gap: 14 }}>
        <form
          onSubmit={handleSubmit}
          style={{
            display: "flex",
            gap: 10,
            flexWrap: "wrap",
            alignItems: "center",
          }}
        >
          <input
            type="text"
            value={ticketQuery}
            onChange={(e) => setTicketQuery(e.target.value)}
            placeholder="अपना शिकायत नंबर यहाँ लिखें (जैसे SANKET-2026-W12-001)"
            aria-label="Complaint Ticket Number"
            style={{
              flex: "1 1 260px",
              padding: "11px 14px",
              borderRadius: "var(--radius-sm)",
              border: "1px solid var(--border-strong)",
              backgroundColor: "var(--bg-canvas)",
              color: "var(--text-primary)",
              fontFamily: "var(--font-mono)",
              fontSize: "0.9375rem",
            }}
          />
          <Button type="submit" variant="primary" loading={searching}>
            स्थिति देखें • Check Status
          </Button>
        </form>

        {/* Simple Quick-Pick Recent Tickets */}
        <div style={{ display: "grid", gap: 8 }}>
          <span
            style={{
              fontSize: "0.75rem",
              fontWeight: 700,
              color: "var(--text-muted)",
            }}
          >
            हाल की शिकायतें (क्लिक करके तुरंत देखें):
          </span>
          {loadingRecent ? (
            <LoadingSkeleton variant="row" lines={1} />
          ) : recentTickets.length > 0 ? (
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              {recentTickets.map((item) => {
                const isSelected =
                  activeGrievance?.ticket_id === item.ticket_id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => void lookupTicket(item.ticket_id)}
                    style={{
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 8,
                      padding: "7px 12px",
                      borderRadius: "var(--radius-pill)",
                      border: isSelected
                        ? "2px solid var(--accent-primary)"
                        : "1px solid var(--border-strong)",
                      backgroundColor: isSelected
                        ? "var(--bg-elevated)"
                        : "var(--bg-canvas)",
                      color: "var(--text-primary)",
                      fontSize: "0.8125rem",
                      cursor: "pointer",
                    }}
                  >
                    <strong style={{ fontFamily: "var(--font-mono)" }}>
                      {item.ticket_id}
                    </strong>
                    <span style={{ color: "var(--text-muted)" }}>
                      {item.district_name ?? "UP"}
                    </span>
                  </button>
                );
              })}
            </div>
          ) : (
            <span style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>
              शिकायत नंबर ऊपर लिखकर Check Status दबाएँ।
            </span>
          )}
        </div>
      </section>

      {error && (
        <ErrorBanner
          title="शिकायत नहीं मिली"
          message={error}
          dismissible
          onDismiss={() => setError(null)}
        />
      )}

      {searching && !activeGrievance && (
        <LoadingSkeleton variant="card" lines={6} />
      )}

      {!searching && !activeGrievance && !error && (
        <EmptyState
          title="अपना शिकायत नंबर ऊपर लिखें"
          description="किसी भी शिकायत की पूरी 14-कदम की जानकारी देखने के लिए ऊपर नंबर डालें।"
        />
      )}

      {activeGrievance && (
        <ComplaintJourneyTracker
          key={activeGrievance.id}
          grievanceId={activeGrievance.id}
          initialDetail={activeGrievance}
          mode="inline"
          onUpdated={(updated) => setActiveGrievance(updated)}
        />
      )}
    </div>
  );
}
