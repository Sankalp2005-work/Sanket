/**
 * Indian display formats: every time in IST (Asia/Kolkata) whatever the viewer's machine
 * says, dates as 8 Dec 2026, numbers grouped the Indian way (1,00,000 = one lakh).
 */
const TZ = "Asia/Kolkata";

export function fmtDateIN(iso: string | Date): string {
  return new Date(iso).toLocaleDateString("en-IN", { timeZone: TZ, day: "numeric", month: "short", year: "numeric" });
}

export function fmtDateTimeIN(iso: string | Date): string {
  return (
    new Date(iso).toLocaleString("en-IN", {
      timeZone: TZ,
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
      hour12: true,
    }) + " IST"
  );
}

export function fmtTimeIN(iso: string | Date): string {
  return new Date(iso).toLocaleTimeString("en-IN", { timeZone: TZ, hour: "numeric", minute: "2-digit", hour12: true });
}

/** 150000 -> "1,50,000" */
export function fmtNumIN(n: number | null | undefined): string {
  return n === null || n === undefined ? "—" : n.toLocaleString("en-IN");
}
