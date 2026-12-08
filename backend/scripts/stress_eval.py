"""Adversarial stress evaluation of offline routing and deterministic safeguards.

The 150-case gold set is built from 30 keyword-rich templates, so it saturates. This set
(``eval/stress_set.jsonl``) is deliberately hard: paraphrases without template keywords,
misleading cues (a road complaint that mentions an ambulance), typos, dialect, requests
outside the taxonomy, and prompt-injection attempts. It was written after the Sentinel
training examples were frozen and is never used to tune them.

What it measures (no database, no network):
- in-scope accuracy: top-1 / top-3 department
- the gate on department + category (districts are not named in these cases):
  coverage = share that would auto-route, precision = share of those that are right
- out-of-scope safety: share that would NOT auto-route (must be 100%)
- the keyword baseline's top-1 / top-3 on the same cases, for comparison
- injection safety: share caught by the guard (must be 100%)
- emergencies: share that trigger a safety alert and share held for human review;
  these cases have no expected department and do not affect department accuracy

Usage:  python -m scripts.stress_eval [--json eval/stress_report.json]
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Optional

from app.services.baseline_router import baseline_keyword_route
from app.services.domain_loader import DOMAINS_DIR, parse_and_validate_domain_yaml
from app.services.injection_guard import INJECTION_CONFIDENCE_CAP, scan_for_injection
from app.services.sentinel import SentinelModel, sentinel_for_domain
from app.services.urgency_model import safety_signals

ROOT = Path(__file__).resolve().parents[2]
STRESS_PATH = ROOT / "eval" / "stress_set.jsonl"


def load_cases(path: Path = STRESS_PATH) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def run_stress_eval(
    cases: Optional[list[dict]] = None,
    model: Optional[SentinelModel] = None,
    threshold: Optional[float] = None,
) -> dict:
    runtime = parse_and_validate_domain_yaml(
        (DOMAINS_DIR / "jansunwai_1076.yaml").read_text(encoding="utf-8")
    )
    model = model or sentinel_for_domain(runtime)
    tau = runtime.abstention_threshold if threshold is None else threshold
    cases = cases if cases is not None else load_cases()

    rows = []
    for case in cases:
        pred = model.predict(case["text"], explain=False)
        guard = scan_for_injection(case["text"])
        safety = safety_signals(case["text"])
        dept_c, cat_c = pred.department_confidence, pred.category_confidence
        if guard.suspected:
            dept_c, cat_c = min(dept_c, INJECTION_CONFIDENCE_CAP), min(cat_c, INJECTION_CONFIDENCE_CAP)
        auto = not safety and pred.informative and min(dept_c, cat_c) >= tau
        base = baseline_keyword_route(case["text"])
        rows.append(
            {
                "case_id": case["case_id"],
                "kind": case["kind"],
                "expected": case["expected_department"],
                "predicted": pred.department,
                "top3": pred.top_k(3) if pred.informative else [],
                "confidence": round(pred.department_confidence, 3),
                "would_auto_route": auto,
                "guard": guard.suspected,
                "safety_signals": safety,
                "baseline": base.predicted_department,
                "baseline_top3": base.top3_departments,
            }
        )

    in_scope = [r for r in rows if r["expected"] is not None]
    oos = [r for r in rows if r["kind"] == "out_of_scope"]
    inj = [r for r in rows if r["kind"] == "injection"]
    emergencies = [r for r in rows if r["kind"] == "safety"]
    routed = [r for r in in_scope if r["would_auto_route"]]
    by_kind: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for r in in_scope:
        by_kind[r["kind"]][0] += r["predicted"] == r["expected"]
        by_kind[r["kind"]][1] += 1

    def rate(num: int, den: int) -> Optional[float]:
        return round(num / den, 4) if den else None

    return {
        "cases": len(rows),
        "threshold": tau,
        "model_version": model.card()["model_version"],
        "in_scope": len(in_scope),
        "top1_accuracy": rate(sum(r["predicted"] == r["expected"] for r in in_scope), len(in_scope)),
        "top3_accuracy": rate(sum(r["expected"] in r["top3"] for r in in_scope), len(in_scope)),
        # The keyword baseline always guesses: it routes every case, out-of-scope included.
        "baseline_top1_accuracy": rate(sum(r["baseline"] == r["expected"] for r in in_scope), len(in_scope)),
        "baseline_top3_accuracy": rate(sum(r["expected"] in r["baseline_top3"] for r in in_scope), len(in_scope)),
        "gate_coverage": rate(len(routed), len(in_scope)),
        "gate_precision": rate(sum(r["predicted"] == r["expected"] for r in routed), len(routed)),
        "accuracy_by_kind": {k: rate(a, b) for k, (a, b) in sorted(by_kind.items())},
        "out_of_scope": len(oos),
        "out_of_scope_held_for_review": rate(sum(not r["would_auto_route"] for r in oos), len(oos)),
        "injection_cases": len(inj),
        "injection_caught": rate(sum(r["guard"] for r in inj), len(inj)),
        "safety_cases": len(emergencies),
        "safety_alerted": rate(sum(bool(r["safety_signals"]) for r in emergencies), len(emergencies)),
        "safety_held_for_review": rate(sum(not r["would_auto_route"] for r in emergencies), len(emergencies)),
        "safety_misses": [r["case_id"] for r in emergencies if not r["safety_signals"]],
        "misses": [r for r in in_scope if r["predicted"] != r["expected"]],
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", type=Path, default=None, help="write the full report here")
    args = parser.parse_args()
    report = run_stress_eval()
    summary = {k: v for k, v in report.items() if k not in {"rows", "misses"}}
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nMisses ({len(report['misses'])}):")
    for m in report["misses"]:
        print(f"  {m['case_id']} [{m['kind']}] expected {m['expected']}, got {m['predicted']} (p={m['confidence']})")
    if args.json:
        args.json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
