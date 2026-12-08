import { AnimatePresence, motion } from "framer-motion";
import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AppShell } from "@/components/AppShell";

// One chunk per page: a citizen filing a complaint on a slow mobile connection does not
// download the officer dashboards, maps and charts.
const AboutPage = lazy(() => import("./app/about/page"));
const DomainAdminPage = lazy(() => import("./app/admin/domain/page"));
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

function AnimatedRoutes() {
  const location = useLocation();

  return (
    <AnimatePresence mode="wait">
      <motion.div
        key={location.pathname}
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: -6 }}
        transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
      >
        <Suspense fallback={<div aria-busy="true" style={{ minHeight: "40vh" }} />}>
        <Routes location={location}>
          <Route path="/" element={<HomePage />} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="/poster" element={<PosterPage />} />
          <Route path="/intake" element={<IntakePage />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/dashboard/:id" element={<GrievanceDetailPage />} />
          <Route path="/heatmap" element={<HeatmapPage />} />
          <Route path="/briefing" element={<BriefingPage />} />
          <Route path="/eval" element={<EvalPage />} />
          <Route path="/admin/domain" element={<DomainAdminPage />} />
          <Route path="/track" element={<TrackPage />} />
          <Route path="/track/:ticketId" element={<TrackPage />} />
          <Route path="/sahayak" element={<SahayakPage />} />
          <Route path="/sahayak/:ticketId" element={<SahayakPage />} />
          <Route path="/demo/whatsapp" element={<WhatsAppDemoPage />} />
          <Route path="/loops" element={<LoopHealthPage />} />
          <Route path="/demo/phone" element={<PhoneDemoPage />} />
          <Route path="/privacy" element={<PrivacyNoticePage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
        </Suspense>
      </motion.div>
    </AnimatePresence>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppShell>
        <AnimatedRoutes />
      </AppShell>
    </BrowserRouter>
  );
}
