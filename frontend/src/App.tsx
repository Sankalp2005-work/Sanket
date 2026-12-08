import { lazy, Suspense, useEffect, useRef } from "react";
import { BrowserRouter, Link, Route, Routes, useLocation, useNavigationType } from "react-router-dom";
import { AppShell } from "@/components/AppShell";
import { LocaleProvider, useLocale } from "@/lib/locale";

// One chunk per page: a citizen filing a complaint on a slow mobile connection does not
// download the officer dashboards, maps and charts.
const AboutPage = lazy(() => import("./app/about/page"));
const DomainAdminPage = lazy(() => import("./app/admin/domain/page"));
const AdministrationPage = lazy(() => import("./app/admin/page"));
const DemoToolsPage = lazy(() => import("./app/demo/page"));
const BriefingPage = lazy(() => import("./app/briefing/page"));
const DashboardPage = lazy(() => import("./app/dashboard/page"));
const WhatsAppDemoPage = lazy(() => import("./app/demo/whatsapp/page"));
const PhoneDemoPage = lazy(() => import("./app/demo/phone/page"));
const GrievanceDetailPage = lazy(() => import("./app/dashboard/[id]/page"));
const EvalPage = lazy(() => import("./app/eval/page"));
const HeatmapPage = lazy(() => import("./app/heatmap/page"));
const IntakePage = lazy(() => import("./app/intake/page"));
const LoopHealthPage = lazy(() => import("./app/loops/page"));
const PosterPage = lazy(() => import("./app/poster/page"));
const PrivacyNoticePage = lazy(() => import("./app/privacy/page"));
const SahayakPage = lazy(() => import("./app/sahayak/page"));
const HomePage = lazy(() => import("./app/page"));
const TrackPage = lazy(() => import("./app/track/page"));

function AppRoutes() {
  const { t } = useLocale();
  const { pathname } = useLocation();
  const navigationType = useNavigationType();
  const previousPath = useRef(pathname);
  useEffect(() => {
    if (previousPath.current === pathname) return;
    previousPath.current = pathname;
    if (navigationType !== "POP") window.scrollTo(0, 0);
    document.getElementById("sanket-main")?.focus({ preventScroll: true });
  }, [pathname, navigationType]);

  return (
    <Suspense fallback={<p role="status">{t("लोड हो रहा है…", "Loading…")}</p>}>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="/poster" element={<PosterPage />} />
          <Route path="/intake" element={<IntakePage />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/dashboard/:id" element={<GrievanceDetailPage />} />
          <Route path="/heatmap" element={<HeatmapPage />} />
          <Route path="/briefing" element={<BriefingPage />} />
          <Route path="/eval" element={<EvalPage />} />
          <Route path="/admin" element={<AdministrationPage />} />
          <Route path="/admin/domain" element={<DomainAdminPage />} />
          <Route path="/track" element={<TrackPage />} />
          <Route path="/track/:ticketId" element={<TrackPage />} />
          <Route path="/sahayak" element={<SahayakPage />} />
          <Route path="/sahayak/:ticketId" element={<SahayakPage />} />
          <Route path="/demo/whatsapp" element={<WhatsAppDemoPage />} />
          <Route path="/demo" element={<DemoToolsPage />} />
          <Route path="/loops" element={<LoopHealthPage />} />
          <Route path="/demo/phone" element={<PhoneDemoPage />} />
          <Route path="/privacy" element={<PrivacyNoticePage />} />
          <Route path="*" element={
            <section className="sanket-journey">
              <header className="sanket-journey-heading">
                <h1>{t("पेज नहीं मिला", "Page not found")}</h1>
              </header>
              <Link className="sanket-tap-link" to="/">{t("मुख्य पेज पर जाएँ", "Go to the home page")} →</Link>
            </section>
          } />
        </Routes>
    </Suspense>
  );
}

export default function App() {
  return (
    <LocaleProvider>
      <BrowserRouter>
        <AppShell>
          <AppRoutes />
        </AppShell>
      </BrowserRouter>
    </LocaleProvider>
  );
}
