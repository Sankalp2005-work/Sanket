import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useState } from "react";
import { SanketLogo } from "./SanketLogo";

export function SplashScreen() {
  const [visible, setVisible] = useState(true);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setVisible(false);
    }, 820);

    return () => {
      window.clearTimeout(timer);
    };
  }, []);

  return (
    <AnimatePresence>
      {visible && (
        <motion.div
          key="sanket-splash"
          role="status"
          aria-label="Loading SANKET"
          initial={{ opacity: 1, scale: 1 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{
            opacity: 0,
            scale: 1.02,
            transition: { duration: 0.18, ease: [0.22, 1, 0.36, 1] },
          }}
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 9999,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            padding: 24,
            backgroundColor: "var(--bg-canvas)",
            backgroundImage:
              "radial-gradient(circle at 50% 42%, var(--cherry-glow-core) 0%, var(--cherry-glow-mid) 28%, transparent 62%)",
          }}
        >
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.38, ease: [0.22, 1, 0.36, 1] }}
            style={{
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 20,
            }}
          >
            <SanketLogo size="lg" showFullForm />

            <div
              aria-hidden="true"
              style={{
                width: 240,
                height: 2,
                borderRadius: "var(--radius-pill)",
                backgroundColor: "var(--border-subtle)",
                overflow: "hidden",
                marginTop: 6,
              }}
            >
              <motion.div
                initial={{ scaleX: 0 }}
                animate={{ scaleX: 1 }}
                transition={{ duration: 0.78, ease: [0.22, 1, 0.36, 1] }}
                style={{
                  width: "100%",
                  height: "100%",
                  backgroundColor: "var(--accent-primary)",
                  transformOrigin: "left center",
                }}
              />
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
