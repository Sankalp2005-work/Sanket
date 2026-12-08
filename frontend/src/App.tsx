import { AnimatePresence, motion } from "framer-motion";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AppShell } from "@/components";
import DomainAdminPage from "./app/admin/domain/page";
import BriefingPage from "./app/briefing/page";
import DashboardPage from "./app/dashboard/page";
import WhatsAppDemoPage from "./app/demo/whatsapp/page";
import PhoneDemoPage from "./app/demo/phone/page";
import GrievanceDetailPage from "./app/dashboard/[id]/page";
import EvalPage from "./app/eval/page";
import HeatmapPage from "./app/heatmap/page";
import IntakePage from "./app/intake/page";
import LoopHealthPage from "./app/loops/page";
import PrivacyNoticePage from "./app/privacy/page";
import SahayakPage from "./app/sahayak/page";
import HomePage from "./app/page";
import TrackPage from "./app/track/page";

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
        <Routes location={location}>
          <Route path="/" element={<HomePage />} />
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
