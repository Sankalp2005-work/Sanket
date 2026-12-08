"""Run the gold-set evaluation from the command line and store it as the latest scorecard.

    python -m scripts.run_eval                      # offline Sentinel engine (seconds, ₹0)
    python -m scripts.run_eval --engine llm --limit 30   # LLM + dual key on a 30-case sample

The LLM run waits out provider rate limits (e.g. Groq free tier: 8,000 tokens/minute, about
5 classifications a minute), so 30 cases take roughly 6 minutes there; a paid tier is fast.
"""

import argparse
import sys

from app.core.db import get_session_factory
from app.services.eval_harness import OfflineEvalLLM, run_evaluation_harness


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--engine", choices=["offline", "llm"], default="offline")
    parser.add_argument("--limit", type=int, default=None, help="evenly spaced sample size")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    with get_session_factory()() as db:
        res = run_evaluation_harness(
            db, llm_client=OfflineEvalLLM() if args.engine == "offline" else None, max_cases=args.limit
        )
    print(f"Run #{res.id}: {res.gold_set_size} cases · top-1 {res.top1_accuracy:.3f} · top-3 {res.top3_accuracy:.3f} "
          f"· coverage {res.configured_threshold_coverage:.2f} · precision on routed {res.configured_threshold_precision:.3f}")
    if res.notes:
        print(res.notes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
