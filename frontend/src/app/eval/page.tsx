import { EmptyState } from "@/components";

export default function EvalPage() {
  return (
    <EmptyState
      icon="✓"
      title="Live Evaluation Scorecard — Coming in Phase 15"
      description="150-case gold evaluation metrics (Top-1/Top-3 accuracy, coverage at precision, urgency MAE, cluster purity, p95 latency, ₹/1,000 cost) will be wired here in Phase 15."
    />
  );
}
