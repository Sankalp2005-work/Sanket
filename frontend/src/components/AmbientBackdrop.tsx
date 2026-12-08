/**
 * The soft cherry glow behind every page. Static CSS gradients (no animation library, no
 * pointer tracking): it costs nothing on a low-end phone and keeps framer-motion out of the
 * first download.
 */
export function AmbientBackdrop() {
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
          background: [
            "radial-gradient(720px circle at 78% 18%, var(--cherry-glow-core) 0%, var(--cherry-glow-mid) 30%, transparent 70%)",
            "radial-gradient(560px circle at 18% 78%, var(--cherry-glow-mid) 0%, transparent 68%)",
          ].join(", "),
        }}
      />

      {/* Cotton paper noise overlay */}
      <div aria-hidden="true" className="sanket-paper-grain" />
    </>
  );
}
