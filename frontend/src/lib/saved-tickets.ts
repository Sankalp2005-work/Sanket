const STORAGE_KEY = "sanket.saved-tickets";

export function getSavedTickets(): string[] {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "[]");
    return Array.isArray(saved)
      ? saved.filter((ticket): ticket is string => typeof ticket === "string" && /^SANKET-\d{4}-[A-Z0-9]+$/.test(ticket))
      : [];
  } catch {
    return [];
  }
}

export function updateSavedTickets(ticket: string, save: boolean): string[] {
  const remaining = getSavedTickets().filter((item) => item !== ticket);
  const next = save ? [ticket, ...remaining] : remaining;
  if (next.length) localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  else localStorage.removeItem(STORAGE_KEY);
  return next;
}
