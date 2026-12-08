import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Button } from "@/components/Button";
import { Icon } from "@/components/Icon";
import { StatusChip } from "@/components/StatusChip";
import { CITIZEN_MODULES } from "@/content/citizen-features";
import { ApiError, endCitizenSession, fetchLinkedComplaints, getCitizenSession, type LinkedComplaints } from "@/lib/api";
import { useLocale } from "@/lib/locale";
import { getSavedTickets, updateSavedTickets } from "@/lib/saved-tickets";

export default function MyComplaintsPage() {
  const { t, locale } = useLocale();
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [session, setSession] = useState(getCitizenSession);
  const [account, setAccount] = useState<LinkedComplaints | null>(null);
  const [pending, setPending] = useState(Boolean(session));
  const [error, setError] = useState(false);
  const [expired, setExpired] = useState(false);
  const [before, setBefore] = useState<number>();
  const [refresh, setRefresh] = useState(0);
  const [saved, setSaved] = useState(getSavedTickets);
  const [saveError, setSaveError] = useState(false);

  useEffect(() => {
    if (!session) return;
    const expire = () => {
      setExpired(true);
      setSession(null);
      setAccount(null);
    };
    const timeout = window.setTimeout(expire, Math.max(0, session.expiresAt - Date.now()));
    const request = new AbortController();
    setPending(true);
    setError(false);
    void fetchLinkedComplaints(session.ticket, request.signal, before)
      .then((page) => {
        if (request.signal.aborted) return;
        setAccount((current) => before === undefined || !current ? page : { ...page, items: [...current.items, ...page.items] });
      })
      .catch((err: unknown) => {
        if (request.signal.aborted) return;
        if (err instanceof ApiError && [401, 404].includes(err.statusCode)) expire();
        else setError(true);
      })
      .finally(() => {
        if (!request.signal.aborted) setPending(false);
      });
    return () => {
      window.clearTimeout(timeout);
      request.abort();
    };
  }, [session, before, refresh]);

  function verify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const ticket = query.trim().toUpperCase();
    if (ticket) navigate(`/track/${encodeURIComponent(ticket)}#verify-mobile`);
  }

  const date = new Intl.DateTimeFormat(locale === "hi" ? "hi-IN" : "en-IN", { dateStyle: "medium", timeZone: "Asia/Kolkata" });

  return (
    <div className="citizen-account">
      <header className="citizen-account-intro">
        <div>
          <h1>{t("मेरी शिकायतें", "My complaints")}</h1>
          <p>{t("अपने टिकट, अगला कदम और मदद एक जगह पाएँ।", "Find your tickets, next steps and help in one place.")}</p>
        </div>
        <Link className="button primary" to="/intake"><Icon name="pen" />{t("नई शिकायत", "New complaint")}</Link>
      </header>

      <section className="citizen-account-panel" aria-labelledby="linked-complaints-title">
        <div className="citizen-account-heading">
          <div>
            <h2 id="linked-complaints-title">{t("मोबाइल से जुड़ी शिकायतें", "Complaints linked to your mobile")}</h2>
            {account && <p>{t("सत्यापित मोबाइल", "Verified mobile")} <b dir="ltr">{account.phone}</b></p>}
          </div>
          {session && <Button size="sm" variant="secondary" onClick={() => {
            endCitizenSession();
            setSession(null);
            setAccount(null);
          }}>{t("सत्र समाप्त करें", "Sign out")}</Button>}
        </div>

        {!session && <>
          {expired && <p role="status">{t("सत्र समाप्त हो गया। अपना मोबाइल फिर सत्यापित करें।", "Your session has ended. Verify your mobile again.")}</p>}
          <p>{t("किसी एक शिकायत का टिकट नंबर डालें और उस पर अपना मोबाइल सत्यापित करें। उसी नंबर पर सत्यापित शिकायतें यहाँ दिखेंगी।",
            "Enter one ticket and verify your mobile on that complaint. All complaints verified under the same number will appear here.")}</p>
          <form className="citizen-account-form" onSubmit={verify}>
            <label htmlFor="citizen-login-ticket">{t("टिकट नंबर", "Ticket number")}</label>
            <div>
              <input id="citizen-login-ticket" className="citizen-ticket-input" placeholder="SANKET-2026-XXXXXX" value={query}
                autoCapitalize="characters" autoComplete="off" spellCheck={false} maxLength={64} onChange={(event) => setQuery(event.target.value)} required />
              <Button type="submit" disabled={!query.trim()}>{t("आगे बढ़ें", "Continue")}</Button>
            </div>
          </form>
        </>}

        {session && pending && <p role="status">{t("शिकायतें खोज रहे हैं…", "Looking up your complaints…")}</p>}
        {session && error && <div role="alert" className="citizen-account-inline">
          <p>{t("शिकायतें लोड नहीं हो सकीं।", "Couldn't load your complaints.")}</p>
          <Button size="sm" onClick={() => setRefresh((value) => value + 1)}>{t("फिर कोशिश करें", "Try again")}</Button>
        </div>}
        {account && <ul className="citizen-ticket-list">
          {account.items.map((item) => <li key={item.ticket_id}>
            <div><Link to={`/track/${encodeURIComponent(item.ticket_id)}`}><strong>{item.ticket_id}</strong></Link>
              <span>{date.format(new Date(item.filed_at))}</span></div>
            <StatusChip status={item.status} audience="citizen" />
            {item.status === "resolved" && <Link className="ui-link-arrow" to={`/track/${encodeURIComponent(item.ticket_id)}#respond-to-fix`}>
              {t("समाधान पर जवाब दें", "Respond to the fix")} <Icon name="arrow" size={16} />
            </Link>}
          </li>)}
        </ul>}
        {account?.next_before != null && !error && <Button size="sm" variant="secondary" loading={pending}
          onClick={() => setBefore(account.next_before ?? undefined)}>{t("और शिकायतें देखें", "Show more complaints")}</Button>}
      </section>

      <section className="citizen-account-panel" aria-labelledby="saved-tickets-title">
        <h2 id="saved-tickets-title">{t("इस डिवाइस पर सेव टिकट", "Tickets saved on this device")}</h2>
        <p>{t("साझा फ़ोन पर काम पूरा हो जाए तो सेव टिकट हटा दें।", "Remove your saved tickets when you're finished on a shared phone.")}</p>
        {saved.length === 0 ? (
          <p>{t("रसीद या स्थिति पेज से टिकट यहाँ सेव कर सकते हैं।", "Save a ticket from your receipt or tracking page to find it here.")}</p>
        ) : <ul className="citizen-ticket-list">
          {saved.map((ticket) => <li key={ticket}>
            <Link to={`/track/${encodeURIComponent(ticket)}`}><strong>{ticket}</strong></Link>
            <Button size="sm" variant="secondary" aria-label={t(`${ticket} हटाएँ`, `Remove ${ticket}`)} onClick={() => {
              setSaveError(false);
              try { setSaved(updateSavedTickets(ticket, false)); } catch { setSaveError(true); }
            }}>{t("हटाएँ", "Remove")}</Button>
          </li>)}
        </ul>}
        {saveError && <p role="alert">{t("टिकट हटाया नहीं जा सका। फिर कोशिश करें।", "Couldn't remove the ticket. Please try again.")}</p>}
      </section>

      {CITIZEN_MODULES.map(({ title, features }) => <section className="citizen-account-module" key={title[1]}>
        <h2>{t(...title)}</h2>
        <ul>
          {features.map((feature) => <li key={feature.to}>
            <Link to={feature.to}>
              <span className="citizen-module-icon"><Icon name={feature.icon} /></span>
              <span><strong>{t(...feature.title)}</strong><span>{t(...feature.description)}</span></span>
              <Icon name="arrow" size={16} />
            </Link>
          </li>)}
        </ul>
      </section>)}
    </div>
  );
}
