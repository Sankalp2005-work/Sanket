import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./app/globals.css";

// Start-up animation (index.html): full once per browser session, a short fade after that,
// none for automated browsers or the printable poster. Click or tap skips it.
function settleSplash() {
  const splash = document.getElementById("sanket-splash");
  if (!splash) return;
  const remove = (after: number) => window.setTimeout(() => splash.remove(), after);
  let seen = false;
  try {
    seen = sessionStorage.getItem("sanket-splash") === "1";
    sessionStorage.setItem("sanket-splash", "1");
  } catch {
    // storage blocked: show it every time
  }
  const automated = navigator.webdriver || /Headless/i.test(navigator.userAgent);
  if (automated || location.pathname.startsWith("/poster") || new URLSearchParams(location.search).has("nosplash")) {
    splash.remove();
  } else if (seen) {
    splash.classList.add("is-quick");
    remove(400);
  } else {
    splash.addEventListener("click", () => {
      splash.classList.add("is-leaving");
      remove(380);
    }, { once: true });
    // The CSS animation started when the page was first painted, not when this script ran.
    remove(Math.max(0, 3450 - performance.now()));
  }
}
settleSplash();

const rootEl = document.getElementById("root");
if (!rootEl) {
  throw new Error("Root element #root not found");
}

createRoot(rootEl).render(
  <StrictMode>
    <App />
  </StrictMode>
);

// Installable app + offline page. Production builds only: in development a cached bundle
// would hide code changes.
if (import.meta.env.PROD && "serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {
      // No service worker (private mode, old browser): the site works the same without it.
    });
  });
}
