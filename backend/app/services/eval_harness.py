import json
import logging
import time
from collections import Counter
from pathlib import Path
from typing import Any, Optional

import numpy as np
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.tracing import compute_call_cost_inr, estimate_tokens
from app.models import EvalGoldCase, EvalRun
from app.services.baseline_router import baseline_keyword_route
from app.services.canonicaliser import (
    _extract_json_and_validate,
    build_canonicalisation_messages,
    dual_key_check,
    load_taxonomy_context,
)
from app.services.embedder import get_embedder
from app.services.geo_gazetteer import detect_district
from app.services.llm_client import LLMCallError, LLMClient, get_llm_client
from app.services.pii_redactor import redact
from app.services.router import compute_overall_confidence, load_routing_config
from app.services.urgency_model import score_urgency_and_sla

DEFAULT_GOLD_SET_PATH = Path(__file__).resolve().parents[3] / "eval" / "gold_set.jsonl"
EVAL_DOMAIN = "jansunwai_1076"
_CALIBRATION_BINS = 10

logger = logging.getLogger(__name__)


class EvalRunResponse(BaseModel):
    id: int
    run_at: str
    gold_set_size: int
    gold_set_provenance: str
    top1_accuracy: float
    top3_accuracy: float
    coverage_at_precision: float
    configured_threshold_coverage: float
    configured_threshold_precision: float
    urgency_mae: float
    cluster_purity: float
    p95_latency_ms: float
    cost_per_1000: float
    baseline_metrics: dict[str, Any]
    by_language: dict[str, Any]
    by_district: dict[str, Any]
    notes: Optional[str] = None
    extra_metrics: dict[str, Any] = {}


def load_gold_cases_from_jsonl(
    db: Session,
    jsonl_path: Optional[Path] = None,
) -> list[EvalGoldCase]:
    """Load gold cases from JSONL idempotently into eval_gold_cases."""
    path = jsonl_path or DEFAULT_GOLD_SET_PATH
    if not path.exists():
        raise FileNotFoundError(f"Gold set file not found: {path}")

    with path.open("r", encoding="utf-8") as fh:
        rows = [json.loads(line) for line in fh if line.strip()]

    loaded: list[EvalGoldCase] = []
    for item in rows:
        existing = db.execute(
            select(EvalGoldCase).where(EvalGoldCase.case_id == item["case_id"])
        ).scalar_one_or_none()
        if existing is None:
            existing = EvalGoldCase(
                case_id=item["case_id"],
                raw_input=item["raw_input"],
                input_mode=item.get("input_mode", "text"),
                language=item["language"],
                expected_department=item["expected_department"],
                expected_urgency=int(item["expected_urgency"]),
                expected_district=item["expected_district"],
                is_duplicate=bool(item.get("is_duplicate", False)),
                duplicate_of=item.get("duplicate_of"),
                is_edge_case=bool(item.get("is_edge_case", False)),
                edge_case_type=item.get("edge_case_type"),
                is_synthetic=bool(item.get("is_synthetic", True)),
            )
            db.add(existing)
        loaded.append(existing)
    db.commit()
    return loaded


def _compute_slice_metrics(records: list[dict[str, Any]]) -> dict[str, float]:
    n = len(records)
    if n == 0:
        return {
            "count": 0,
            "top1_accuracy": 0.0,
            "top3_accuracy": 0.0,
            "baseline_top1": 0.0,
            "coverage": 0.0,
            "precision_on_routed": 0.0,
            "urgency_mae": 0.0,
        }
    top1 = sum(1 for r in records if r["pred_dept"] == r["expected_dept"]) / n
    top3 = sum(1 for r in records if r["expected_dept"] in r["top3_depts"]) / n
    base_top1 = sum(1 for r in records if r["base_dept"] == r["expected_dept"]) / n
    routed = [r for r in records if r["auto_routed"]]
    cov = len(routed) / n
    prec = (
        sum(1 for r in routed if r["pred_dept"] == r["expected_dept"]) / len(routed)
        if routed
        else 0.0
    )
    mae = sum(abs(r["pred_urgency"] - r["expected_urgency"]) for r in records) / n
    return {
        "count": n,
        "top1_accuracy": round(top1, 4),
        "top3_accuracy": round(top3, 4),
        "baseline_top1": round(base_top1, 4),
        "coverage": round(cov, 4),
        "precision_on_routed": round(prec, 4),
        "urgency_mae": round(mae, 4),
    }


def calibration_report(pairs: list[tuple[float, bool]], bins: int = _CALIBRATION_BINS) -> dict[str, Any]:
    """Expected Calibration Error and reliability-diagram bins.

    ``pairs`` are (stated confidence, was the prediction correct). ECE is the
    count-weighted mean |accuracy - confidence| across equal-width bins: 0 means a
    stated 0.8 is right 80 % of the time.
    """
    n = len(pairs)
    if n == 0:
        return {"ece": None, "n": 0, "bins": []}
    out_bins: list[dict[str, Any]] = []
    ece = 0.0
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        members = [
            (c, ok) for c, ok in pairs if lo <= c < hi or (b == bins - 1 and c >= hi)
        ]
        if not members:
            continue
        avg_conf = sum(c for c, _ in members) / len(members)
        accuracy = sum(1 for _, ok in members if ok) / len(members)
        ece += len(members) / n * abs(accuracy - avg_conf)
        out_bins.append(
            {
                "lo": round(lo, 2),
                "hi": round(hi, 2),
                "count": len(members),
                "avg_confidence": round(avg_conf, 4),
                "accuracy": round(accuracy, 4),
            }
        )
    return {"ece": round(ece, 4), "n": n, "bins": out_bins}


def risk_coverage_curve(
    scored: list[tuple[float, bool]], taus: Optional[list[float]] = None
) -> list[dict[str, float]]:
    """Coverage and precision if only cases with confidence >= tau were auto-routed."""
    n = len(scored)
    points: list[dict[str, float]] = []
    for tau in taus or [round(t / 100.0, 2) for t in range(0, 100, 5)]:
        accepted = [ok for conf, ok in scored if conf >= tau]
        points.append(
            {
                "tau": tau,
                "coverage": round(len(accepted) / n, 4) if n else 0.0,
                "precision": round(sum(accepted) / len(accepted), 4) if accepted else 0.0,
            }
        )
    return points


def coverage_at_precision(
    scored: list[tuple[float, bool]], n_total: int, target: float = 0.95
) -> float:
    """Largest coverage reachable while keeping precision >= target (sweeping tau 0.50-0.99)."""
    for step in range(50, 100):
        tau = step / 100.0
        accepted = [ok for conf, ok in scored if conf >= tau]
        if accepted and sum(accepted) / len(accepted) >= target:
            return round(len(accepted) / max(1, n_total), 4)
    return 0.0


def _to_response(run: EvalRun) -> EvalRunResponse:
    return EvalRunResponse(
        id=run.id,
        run_at=run.run_at.isoformat(),
        gold_set_size=run.gold_set_size,
        gold_set_provenance=run.gold_set_provenance,
        top1_accuracy=run.top1_accuracy,
        top3_accuracy=run.top3_accuracy,
        coverage_at_precision=run.coverage_at_precision,
        configured_threshold_coverage=run.configured_threshold_coverage,
        configured_threshold_precision=run.configured_threshold_precision,
        urgency_mae=run.urgency_mae,
        cluster_purity=run.cluster_purity,
        p95_latency_ms=run.p95_latency_ms,
        cost_per_1000=run.cost_per_1000,
        baseline_metrics=run.baseline_metrics,
        by_language=run.by_language,
        by_district=run.by_district,
        notes=run.notes,
        extra_metrics=run.extra_metrics or {},
    )


class OfflineEvalLLM:
    """LLM stand-in that is always unreachable: the run measures the offline Sentinel engine.

    Used by the "Re-run Evaluation" button by default. A full LLM run sends every gold case
    to the provider (150 calls, ~1,500 tokens each), which free tiers such as Groq's
    8,000 tokens/minute cannot finish within a web request; use scripts/run_eval.py for it.
    """

    model_version = "offline (LLM not called)"

    def complete(self, messages: list[dict[str, str]]) -> str:
        raise LLMCallError("Offline evaluation run: LLM intentionally not called")


def run_evaluation_harness(
    db: Session,
    llm_client: Optional[LLMClient] = None,
    jsonl_path: Optional[Path] = None,
    max_cases: Optional[int] = None,
) -> EvalRunResponse:
    """Run the real SANKET pipeline and the keyword baseline across the gold set.

    Mirrors production exactly: LLM + dual-key verification when the LLM answers,
    offline Sentinel when it is unreachable, abstention when it answers invalidly.
    Sentinel-only metrics are always computed so the two engines can be compared.
    """
    cases = load_gold_cases_from_jsonl(db, jsonl_path=jsonl_path)
    full_size = len(cases)
    if max_cases and 0 < max_cases < full_size:
        # Evenly spaced sample, so every department and language stays represented.
        step = full_size / max_cases
        cases = [cases[int(i * step)] for i in range(max_cases)]
    taxonomy = load_taxonomy_context(db, domain=EVAL_DOMAIN)
    sentinel = taxonomy.sentinel
    routing_cfg = load_routing_config()
    threshold = routing_cfg.abstention_threshold
    client = llm_client or get_llm_client()
    embedder = get_embedder()

    all_records: list[dict[str, Any]] = []
    latencies_ms: list[float] = []
    total_cost_inr = 0.0
    llm_unavailable = 0
    llm_invalid = 0

    dup_vectors: dict[str, np.ndarray] = {}
    dup_expected_pairs: list[tuple[str, str]] = []

    for case in cases:
        t0 = time.perf_counter()

        # Baseline keyword router (always guesses, no AI)
        base_pred = baseline_keyword_route(case.raw_input)

        # SANKET: pre-LLM PII redaction -> LLM (+ dual key) or Sentinel -> urgency -> confidence gate
        red = redact(case.raw_input)
        text = red.redacted_text
        msgs = build_canonicalisation_messages(text, taxonomy)
        prompt_text = json.dumps(msgs, ensure_ascii=False)

        s_pred = sentinel.predict(text, explain=False) if sentinel is not None else None
        geo = detect_district(text, taxonomy.district_names, taxonomy.block_district)
        geo_conf = geo.confidence if geo.district else 0.0

        pred_dept: Optional[str] = None
        pred_district: Optional[str] = None
        dept_conf = 0.0
        overall_conf = 0.0
        top3_depts: list[str] = []
        category_str: Optional[str] = None
        call_cost = 0.0
        engine = "abstained"
        llm_dept: Optional[str] = None
        dual_action: Optional[str] = None

        try:
            raw_out = client.complete(msgs)
            usage = getattr(client, "last_usage", {}) or {}
            in_tok = int(usage.get("input_tokens") or estimate_tokens(prompt_text))
            out_tok = int(usage.get("output_tokens") or estimate_tokens(raw_out))
            call_cost = compute_call_cost_inr(
                "canonicalise",
                getattr(client, "model_version", "gpt-4o-mini"),
                in_tok,
                out_tok,
            )
            obj, dept, district, block = _extract_json_and_validate(raw_out, taxonomy)
            llm_dept = pred_dept = dept.code
            category_str = obj.category
            conf_map = dict(obj.field_confidence)
            if sentinel is not None and taxonomy.dual_key:
                outcome = dual_key_check(text, dept.code, obj.field_confidence, district, block, taxonomy)
                conf_map, district, dual_action = outcome.adjusted, outcome.district, outcome.action
            pred_district = district.name if district else None
            dept_conf = float(conf_map.get("department", 0.0))
            overall_conf, _, _ = compute_overall_confidence(conf_map)
            # Top-3 = LLM's choice, then SANKET's own Sentinel ranking (no longer the keyword baseline).
            ranking = s_pred.top_k(len(s_pred.ranking)) if s_pred else base_pred.top3_departments
            top3_depts = ([pred_dept] + [c for c in ranking if c != pred_dept])[:3]
            engine = "llm_dual_key" if dual_action else "llm"
        except LLMCallError:
            llm_unavailable += 1
            if s_pred is not None and s_pred.department is not None:
                engine = "sentinel_fallback"
                pred_dept = s_pred.department
                category_str = s_pred.category
                pred_district = geo.district
                dept_conf = s_pred.department_confidence
                overall_conf, _, _ = compute_overall_confidence(
                    {
                        "department": s_pred.department_confidence,
                        "category": s_pred.category_confidence,
                        "district": geo_conf,
                    }
                )
                top3_depts = s_pred.top_k(3)
        except ValueError:
            llm_invalid += 1  # reachable but invalid twice in production -> abstain

        urg_pred = score_urgency_and_sla(
            text_redacted=text,
            department_code=pred_dept,
            category=category_str,
            default_sla_days=routing_cfg.department_sla_days.get(pred_dept or "", 5),
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed_ms)
        total_cost_inr += call_cost

        auto_routed = (pred_dept is not None) and (overall_conf >= threshold)
        s_overall = 0.0
        if s_pred is not None and s_pred.department is not None:
            s_overall, _, _ = compute_overall_confidence(
                {
                    "department": s_pred.department_confidence,
                    "category": s_pred.category_confidence,
                    "district": geo_conf,
                }
            )
        all_records.append(
            {
                "case_id": case.case_id,
                "language": case.language,
                "district": case.expected_district,
                "expected_dept": case.expected_department,
                "expected_urgency": case.expected_urgency,
                "pred_dept": pred_dept,
                "pred_district": pred_district,
                "top3_depts": top3_depts,
                "dept_conf": dept_conf,
                "overall_conf": overall_conf,
                "auto_routed": auto_routed,
                "pred_urgency": urg_pred.urgency_score,
                "base_dept": base_pred.predicted_department,
                "base_top3": base_pred.top3_departments,
                "engine": engine,
                "llm_dept": llm_dept,
                "dual_key_action": dual_action,
                "sentinel_dept": s_pred.department if s_pred else None,
                "sentinel_conf": s_pred.department_confidence if s_pred else 0.0,
                "sentinel_top3": s_pred.top_k(3) if s_pred else [],
                "sentinel_overall": s_overall,
                "geo_district": geo.district if geo.via in ("district", "block", "locality") else None,
            }
        )

        # Collect embeddings for duplicate-pair purity evaluation
        if case.is_duplicate or any(c.duplicate_of == case.case_id for c in cases):
            dup_vectors[case.case_id] = np.asarray(embedder.embed(text), dtype=np.float32)
            if case.is_duplicate and case.duplicate_of:
                dup_expected_pairs.append((case.case_id, case.duplicate_of))

    n = len(all_records)
    agg = _compute_slice_metrics(all_records)

    routed_scored = [
        (r["overall_conf"], r["pred_dept"] == r["expected_dept"])
        for r in all_records
        if r["pred_dept"] is not None
    ]
    cov_at_95 = coverage_at_precision(routed_scored, n)

    # Cluster purity on duplicate gold pairs (similarity >= 0.70 to expected duplicate anchor)
    if dup_expected_pairs:
        matched_pairs = 0
        for cid, anchor_id in dup_expected_pairs:
            if cid in dup_vectors and anchor_id in dup_vectors:
                va = dup_vectors[cid]
                vb = dup_vectors[anchor_id]
                sim = float(np.dot(va, vb) / (np.linalg.norm(va) * np.linalg.norm(vb) + 1e-12))
                if sim >= 0.70:
                    matched_pairs += 1
        cluster_purity = round(matched_pairs / len(dup_expected_pairs), 4)
    else:
        cluster_purity = 1.0

    p95_latency = round(float(np.percentile(latencies_ms, 95)), 2) if latencies_ms else 0.0
    cost_per_1000 = round((total_cost_inr / max(1, n)) * 1000.0, 2)

    base_top1 = round(sum(1 for r in all_records if r["base_dept"] == r["expected_dept"]) / max(1, n), 4)
    base_top3 = round(sum(1 for r in all_records if r["expected_dept"] in r["base_top3"]) / max(1, n), 4)

    by_lang: dict[str, Any] = {}
    for lang in sorted({r["language"] for r in all_records}):
        by_lang[lang] = _compute_slice_metrics(
            [r for r in all_records if r["language"] == lang]
        )

    by_dist: dict[str, Any] = {}
    for dist in sorted({r["district"] for r in all_records}):
        by_dist[dist] = _compute_slice_metrics(
            [r for r in all_records if r["district"] == dist]
        )

    extra_metrics = _extra_metrics(all_records, threshold, sentinel)

    all_synth = all(c.is_synthetic for c in cases)
    provenance = f"synthetic_stratified_{n}" if all_synth else f"mixed_gold_set_{n}"
    notes = None
    if n and llm_unavailable == n:
        notes = (
            "LLM unavailable for this run: every metric measures the offline Sentinel engine "
            "alone (₹0 inference). Configure LLM_API_KEY and re-run to evaluate the LLM + "
            "dual-key pipeline."
        )
    elif llm_unavailable or llm_invalid:
        notes = (
            f"{llm_unavailable}/{n} LLM calls unreachable (Sentinel fallback), "
            f"{llm_invalid}/{n} invalid outputs (abstained)."
        )

    if n < full_size:
        notes = f"Sample of {n}/{full_size} gold cases (evenly spaced). " + (notes or "")

    eval_run = EvalRun(
        gold_set_size=n,
        gold_set_provenance=provenance,
        top1_accuracy=agg["top1_accuracy"],
        top3_accuracy=agg["top3_accuracy"],
        coverage_at_precision=cov_at_95,
        configured_threshold_coverage=agg["coverage"],
        configured_threshold_precision=agg["precision_on_routed"],
        urgency_mae=agg["urgency_mae"],
        cluster_purity=cluster_purity,
        p95_latency_ms=p95_latency,
        cost_per_1000=cost_per_1000,
        baseline_metrics={
            "top1_accuracy": base_top1,
            "top3_accuracy": base_top3,
            "coverage": 1.0,
            "abstention_capable": False,
        },
        by_language=by_lang,
        by_district=by_dist,
        notes=notes,
        extra_metrics=extra_metrics,
    )
    db.add(eval_run)
    db.commit()
    db.refresh(eval_run)
    return _to_response(eval_run)


def _extra_metrics(records: list[dict[str, Any]], threshold: float, sentinel) -> dict[str, Any]:
    """Calibration, risk-coverage, engine mix, Sentinel-only and dual-key statistics."""
    n = len(records)
    predicted = [r for r in records if r["pred_dept"] is not None]

    # Calibration of the department confidence the system actually used.
    calibration = calibration_report(
        [(r["dept_conf"], r["pred_dept"] == r["expected_dept"]) for r in predicted]
    )
    curve = risk_coverage_curve(
        [(r["overall_conf"], r["pred_dept"] == r["expected_dept"]) for r in predicted]
    )

    # Sentinel evaluated on its own, on every case, regardless of which engine decided.
    s_pred = [r for r in records if r["sentinel_dept"] is not None]
    s_scored = [(r["sentinel_overall"], r["sentinel_dept"] == r["expected_dept"]) for r in s_pred]
    s_routed = [ok for conf, ok in s_scored if conf >= threshold]
    sentinel_block: dict[str, Any] = {
        "available": sentinel is not None,
        "top1_accuracy": round(sum(1 for r in s_pred if r["sentinel_dept"] == r["expected_dept"]) / max(1, n), 4),
        "top3_accuracy": round(sum(1 for r in records if r["expected_dept"] in r["sentinel_top3"]) / max(1, n), 4),
        "coverage": round(len(s_routed) / max(1, n), 4),
        "precision_on_routed": round(sum(s_routed) / len(s_routed), 4) if s_routed else 0.0,
        "coverage_at_95_precision": coverage_at_precision(s_scored, n),
        "calibration": calibration_report(
            [(r["sentinel_conf"], r["sentinel_dept"] == r["expected_dept"]) for r in s_pred]
        ),
        "model_card": sentinel.card() if sentinel is not None else None,
    }

    # Dual-key: how often the second key agreed, vetoed, and whether vetoes were right.
    llm_rows = [r for r in records if r["llm_dept"] is not None and r["dual_key_action"]]
    dual_key_block: Optional[dict[str, Any]] = None
    if llm_rows:
        agree = [r for r in llm_rows if r["dual_key_action"] == "dual_key_verified"]
        vetoed = [r for r in llm_rows if r["dual_key_action"] == "dual_key_disagreement"]
        unverified = [r for r in llm_rows if r["dual_key_action"] == "dual_key_unverified"]

        def _acc(rows: list[dict[str, Any]]) -> Optional[float]:
            return round(sum(1 for r in rows if r["llm_dept"] == r["expected_dept"]) / len(rows), 4) if rows else None

        dual_key_block = {
            "evaluated": len(llm_rows),
            "agreement_rate": round(len(agree) / len(llm_rows), 4),
            "vetoes": len(vetoed),
            "unverified": len(unverified),
            "llm_accuracy_when_agree": _acc(agree),
            "llm_accuracy_when_vetoed": _acc(vetoed),
            "llm_accuracy_when_unverified": _acc(unverified),
        }

    district_rows = [r for r in records if r["pred_district"] is not None]
    return {
        "engine_mix": dict(Counter(r["engine"] for r in records)),
        "threshold": threshold,
        "calibration": calibration,
        "risk_coverage": curve,
        "district_accuracy": round(
            sum(1 for r in records if r["pred_district"] == r["district"]) / max(1, n), 4
        ),
        "district_coverage": round(len(district_rows) / max(1, n), 4),
        "gazetteer_district_accuracy": round(
            sum(1 for r in records if r["geo_district"] == r["district"]) / max(1, n), 4
        ),
        "sentinel": sentinel_block,
        "dual_key": dual_key_block,
        "stress": _stress_summary(),
    }


def _stress_summary() -> Optional[dict[str, Any]]:
    """Adversarial stress set (eval/stress_set.jsonl): the gold set saturates, this does not."""
    try:
        from scripts.stress_eval import STRESS_PATH, run_stress_eval

        if not STRESS_PATH.exists():
            return None
        report = run_stress_eval()
    except Exception:  # noqa: BLE001 — optional block; never fail an evaluation run over it
        logger.warning("Stress evaluation skipped", exc_info=True)
        return None
    keep = (
        "cases", "in_scope", "top1_accuracy", "top3_accuracy", "baseline_top1_accuracy",
        "baseline_top3_accuracy", "gate_coverage", "gate_precision",
        "accuracy_by_kind", "out_of_scope", "out_of_scope_held_for_review", "injection_cases",
        "injection_caught", "threshold", "safety_cases", "safety_alerted",
        "safety_held_for_review", "safety_misses",
    )
    summary = {k: report[k] for k in keep}
    summary["misses"] = [
        {k: m[k] for k in ("case_id", "kind", "expected", "predicted", "confidence")}
        for m in report["misses"]
    ]
    return summary


def get_latest_scorecard(db: Session) -> Optional[EvalRunResponse]:
    row = db.execute(
        select(EvalRun).order_by(desc(EvalRun.id)).limit(1)
    ).scalar_one_or_none()
    return _to_response(row) if row is not None else None
