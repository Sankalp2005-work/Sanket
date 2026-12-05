import { motion, useMotionValue, useSpring } from "framer-motion";
import { useEffect } from "react";

export function AmbientBackdrop() {
  const rawX = useMotionValue(
    typeof window !== "undefined" ? window.innerWidth * 0.72 : 920
  );
  const rawY = useMotionValue(
    typeof window !== "undefined" ? window.innerHeight * 0.24 : 200
  );
  const trailRawX = useMotionValue(
    typeof window !== "undefined" ? window.innerWidth * 0.24 : 300
  );
  const trailRawY = useMotionValue(
    typeof window !== "undefined" ? window.innerHeight * 0.68 : 540
  );

  const springX = useSpring(rawX, { stiffness: 120, damping: 24, mass: 0.6 });
  const springY = useSpring(rawY, { stiffness: 120, damping: 24, mass: 0.6 });
  const trailX = useSpring(trailRawX, { stiffness: 45, damping: 22, mass: 1 });
  const trailY = useSpring(trailRawY, { stiffness: 45, damping: 22, mass: 1 });

  useEffect(() => {
    const handlePointerMove = (event: PointerEvent) => {
      rawX.set(event.clientX);
      rawY.set(event.clientY);
      trailRawX.set(window.innerWidth - event.clientX * 0.42);
      trailRawY.set(window.innerHeight - event.clientY * 0.36);
    };

    window.addEventListener("pointermove", handlePointerMove, { passive: true });
    return () => {
      window.removeEventListener("pointermove", handlePointerMove);
    };
  }, [rawX, rawY, trailRawX, trailRawY]);

  return (
    <>
      <div
        aria-hidden="true"
        style={{
          position: "fixed",
          inset: 0,
          pointerEvents: "none",
          zIndex: 0,
          overflow: "hidden",
        }}
      >
        {/* Primary cursor-following Dark Cherry spotlight */}
        <motion.div
          style={{
            position: "absolute",
            top: 0,
            left: 0,
            x: springX,
            y: springY,
            translateX: "-50%",
            translateY: "-50%",
            width: 720,
            height: 720,
            borderRadius: "var(--radius-pill)",
            background:
              "radial-gradient(circle, var(--cherry-glow-core) 0%, var(--cherry-glow-mid) 35%, var(--cherry-glow-edge) 72%)",
            filter: "blur(36px)",
            willChange: "transform",
          }}
        />

        {/* Secondary counter-drift warm cherry ambient halo */}
        <motion.div
          style={{
            position: "absolute",
            top: 0,
            left: 0,
            x: trailX,
            y: trailY,
            translateX: "-50%",
            translateY: "-50%",
            width: 560,
            height: 560,
            borderRadius: "var(--radius-pill)",
            background:
              "radial-gradient(circle, var(--cherry-glow-mid) 0%, var(--cherry-glow-edge) 68%)",
            filter: "blur(48px)",
            willChange: "transform",
          }}
        />
      </div>

      {/* Cotton paper noise overlay */}
      <div aria-hidden="true" className="sanket-paper-grain" />
    </>
  );
}
