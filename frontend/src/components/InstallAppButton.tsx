
import { useLocale } from "@/lib/locale";
import { useEffect, useState } from "react";

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

// The browser fires this once, often before React mounts: keep it at module level.
let deferred: BeforeInstallPromptEvent | null = null;
const listeners = new Set<() => void>();
if (typeof window !== "undefined") {
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    deferred = e as BeforeInstallPromptEvent;
    listeners.forEach((fn) => fn());
  });
  window.addEventListener("appinstalled", () => {
    deferred = null;
    listeners.forEach((fn) => fn());
  });
}

/**
 * "Add SANKET to the home screen". Shown only when the browser offers installation (Android
 * Chrome, desktop Edge/Chrome); on iPhone it explains Share → Add to Home Screen instead.
 */
export function InstallAppButton() {
  const { t } = useLocale();
  const [, rerender] = useState(0);
  const [iosHint, setIosHint] = useState(false);

  useEffect(() => {
    const fn = () => rerender((n) => n + 1);
    listeners.add(fn);
    return () => {
      listeners.delete(fn);
    };
  }, []);

  const standalone =
    typeof window !== "undefined" &&
    (window.matchMedia?.("(display-mode: standalone)").matches ||
      (navigator as Navigator & { standalone?: boolean }).standalone === true);
  const isIos = typeof navigator !== "undefined" && /iphone|ipad|ipod/i.test(navigator.userAgent);

  if (standalone || (!deferred && !isIos)) return null;

  const style = {
    minHeight: 44,
    padding: "0 18px",
    borderRadius: "var(--radius-pill)",
    border: "1px solid var(--border-strong)",
    backgroundColor: "var(--bg-surface)",
    color: "var(--text-primary)",
    fontWeight: 600,
    fontSize: "0.9375rem",
    cursor: "pointer",
  } as const;

  if (!deferred) {
    return (
      <span style={{ display: "grid", gap: 4 }}>
        <button type="button" style={style} onClick={() => setIosHint((v) => !v)}>{t("📲 फ़ोन पर ऐप की तरह जोड़ें", "Add to home screen")}</button>
        {iosHint && (
          <span style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
            {t("सफ़ारी में साझा करें ⬆️ दबाएँ, फिर ‘होम स्क्रीन पर जोड़ें’ चुनें।", "In Safari, tap Share ⬆️, then choose ‘Add to Home Screen’.")}
          </span>
        )}
      </span>
    );
  }

  return (
    <button
      type="button"
      style={style}
      onClick={() => {
        const ev = deferred;
        if (!ev) return;
        void ev.prompt().then(() => ev.userChoice).finally(() => {
          deferred = null;
          rerender((n) => n + 1);
        });
      }}
    >{t("📲 फ़ोन पर ऐप की तरह जोड़ें", "Add to home screen")}</button>
  );
}
