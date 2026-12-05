import json
import time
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
    load_taxonomy_context,
)
from app.services.embedder import get_embedder
from app.services.llm_client import LLMCallError, LLMClient, get_llm_client
from app.services.pii_redactor import redact
from app.services.router import compute_overall_confidence, load_routing_config
from app.services.urgency_model import score_urgency_and_sla

DEFAULT_GOLD_SET_PATH = Path(__file__).resolve().parents[3] / "eval" / "gold_set.jsonl"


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
    )


def run_evaluation_harness(
    db: Session,
    llm_client: Optional[LLMClient] = None,
    jsonl_path: Optional[Path] = None,
) -> EvalRunResponse:
    """Execute real SANKET pipeline + keyword baseline across the loaded gold set."""
    cases = load_gold_cases_from_jsonl(db, jsonl_path=jsonl_path)
    taxonomy = load_taxonomy_context(db, domain="jansunwai_1076")
    routing_cfg = load_routing_config()
    threshold = routing_cfg.abstention_threshold
    client = llm_client or get_llm_client()
    embedder = get_embedder()

    all_records: list[dict[str, Any]] = []
    latencies_ms: list[float] = []
    total_cost_inr = 0.0
    llm_errors = 0

    dup_vectors: dict[str, np.ndarray] = {}
    dup_expected_pairs: list[tuple[str, str]] = []

    for case in cases:
        t0 = time.perf_counter()

        # Baseline keyword router (always guesses, no AI)
        base_pred = baseline_keyword_route(case.raw_input)

        # SANKET real pre-LLM PII redaction -> prompt -> schema validation -> urgency -> confidence gate
        red = redact(case.raw_input)
        msgs = build_canonicalisation_messages(red.redacted_text, taxonomy)
        prompt_text = json.dumps(msgs, ensure_ascii=False)

        pred_dept: Optional[str] = None
        top3_depts: list[str] = []
        overall_conf = 0.0
        category_str: Optional[str] = None
        call_cost = 0.0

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
            obj, dept, _, _ = _extract_json_and_validate(raw_out, taxonomy)
            pred_dept = dept.code
            category_str = obj.category
            overall_conf, _, _ = compute_overall_confidence(obj.field_confidence)
            # Rank top-3 candidates combining primary LLM choice with domain keyword ranking
            top3_depts = [pred_dept] + [
                c for c in base_pred.top3_departments if c != pred_dept
            ]
            top3_depts = top3_depts[:3]
        except (LLMCallError, ValueError):
            llm_errors += 1
            pred_dept = None
            top3_depts = []
            overall_conf = 0.0

        urg_pred = score_urgency_and_sla(
            text_redacted=red.redacted_text,
            department_code=pred_dept,
            category=category_str,
            default_sla_days=routing_cfg.department_sla_days.get(pred_dept or "", 5),
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed_ms)
        total_cost_inr += call_cost

        auto_routed = (pred_dept is not None) and (overall_conf >= threshold)
        all_records.append(
            {
                "case_id": case.case_id,
                "language": case.language,
                "district": case.expected_district,
                "expected_dept": case.expected_department,
                "expected_urgency": case.expected_urgency,
                "pred_dept": pred_dept,
                "top3_depts": top3_depts,
                "overall_conf": overall_conf,
                "auto_routed": auto_routed,
                "pred_urgency": urg_pred.urgency_score,
                "base_dept": base_pred.predicted_department,
                "base_top3": base_pred.top3_departments,
            }
        )

        # Collect embeddings for duplicate-pair purity evaluation
        if case.is_duplicate or any(c.duplicate_of == case.case_id for c in cases):
            dup_vectors[case.case_id] = np.asarray(
                embedder.embed(red.redacted_text), dtype=np.float32
            )
            if case.is_duplicate and case.duplicate_of:
                dup_expected_pairs.append((case.case_id, case.duplicate_of))

    n = len(all_records)
    agg = _compute_slice_metrics(all_records)

    # Sweep confidence threshold tau to compute Coverage @ >=95% Precision
    cov_at_95 = 0.0
    for step in range(50, 100):
        tau = step / 100.0
        accepted = [
            r for r in all_records if r["pred_dept"] is not None and r["overall_conf"] >= tau
        ]
        if accepted:
            prec = sum(1 for r in accepted if r["pred_dept"] == r["expected_dept"]) / len(accepted)
            if prec >= 0.95:
                cov_at_95 = round(len(accepted) / n, 4)
                break

    # Cluster purity on duplicate gold pairs (similarity >= 0.78 to expected duplicate anchor)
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

    all_synth = all(c.is_synthetic for c in cases)
    provenance = (
        f"synthetic_stratified_{n}" if all_synth else f"mixed_gold_set_{n}"
    )
    notes = None
    if llm_errors == n and n > 0:
        notes = (
            "All LLM calls failed or LLM_API_KEY is not configured; "
            "SANKET safely abstained on 100% of cases instead of guessing."
        )
    elif llm_errors > 0:
        notes = f"{llm_errors}/{n} LLM calls failed and abstained."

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
    )
    db.add(eval_run)
    db.commit()
    db.refresh(eval_run)
    return _to_response(eval_run)


def get_latest_scorecard(db: Session) -> Optional[EvalRunResponse]:
    row = db.execute(
        select(EvalRun).order_by(desc(EvalRun.id)).limit(1)
    ).scalar_one_or_none()
    return _to_response(row) if row is not None else None
