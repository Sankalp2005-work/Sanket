import json

from fastapi.testclient import TestClient

from app.core.db import get_session_factory
from app.main import app
from app.services.baseline_router import baseline_keyword_route
from app.services.eval_harness import (
    DEFAULT_GOLD_SET_PATH,
    load_gold_cases_from_jsonl,
    run_evaluation_harness,
)

client = TestClient(app)


class RealisticStubEvalLLM:
    """Test double simulating realistic SANKET structured extraction over gold prompts."""

    model_version = "gpt-4o-mini-eval-stub"

    def __init__(self) -> None:
        self.last_usage = {"input_tokens": 520, "output_tokens": 140}

    def complete(self, messages: list[dict[str, str]]) -> str:
        user_msg = messages[-1]["content"]
        # Use baseline + dialect hints to simulate structured JSON output
        base = baseline_keyword_route(user_msg)
        dept = base.predicted_department
        if "चापाकल" in user_msg or "नल" in user_msg:
            dept = "JAL_NIGAM"
        elif "बत्ती" in user_msg or "बिजली" in user_msg:
            dept = "UPPCL_POWER"
        elif "मास्टर" in user_msg or "विद्यालय" in user_msg or "स्कूल" in user_msg:
            dept = "EDUCATION_BSA"
        elif "लेखपाल" in user_msg or "दाखिल" in user_msg or "भूमि" in user_msg:
            dept = "REVENUE_DM"
        elif "अस्पताल" in user_msg or "स्वास्थ्य" in user_msg or "डेंगू" in user_msg:
            dept = "HEALTH_CMO"
        elif "सड़क" in user_msg or "पुलिया" in user_msg:
            dept = "PWD_ROADS"

        # Simulate lower confidence on heavy dialect phrases
        is_dialect = any(tok in user_msg for tok in ("मा ", "बा,", "बा।", "गइल"))
        conf_val = 0.72 if is_dialect else 0.91
        dist = next(
            (d for d in ("Lucknow", "Varanasi", "Sultanpur", "Gorakhpur", "Chitrakoot") if d in user_msg),
            "Lucknow",
        )
        return json.dumps(
            {
                "department": dept,
                "category": "Eval Category",
                "subcategory": None,
                "district": dist,
                "block": None,
                "summary": "Canonicalised grievance summary.",
                "field_confidence": {
                    "department": conf_val,
                    "category": 0.90,
                    "district": 0.92,
                    "block": 0.50,
                },
            }
        )


def test_gold_set_loader_and_eval_harness_computes_all_metrics_and_slices():
    """Verify 150-case JSONL loads cleanly and harness computes all 7 metrics + slices."""
    assert DEFAULT_GOLD_SET_PATH.exists()
    session_factory = get_session_factory()
    with session_factory() as session:
        cases = load_gold_cases_from_jsonl(session)
        assert len(cases) == 150

        res = run_evaluation_harness(session, llm_client=RealisticStubEvalLLM())
        assert res.gold_set_size == 150
        assert res.gold_set_provenance == "synthetic_stratified_150"
        assert 0.0 <= res.top1_accuracy <= 1.0
        assert 0.0 <= res.top3_accuracy <= 1.0
        assert res.top3_accuracy >= res.top1_accuracy
        assert 0.0 <= res.coverage_at_precision <= 1.0
        assert res.urgency_mae >= 0.0
        assert 0.0 <= res.cluster_purity <= 1.0
        assert res.p95_latency_ms >= 0.0
        assert res.cost_per_1000 > 0.0

        # Language and district breakdowns must be present
        assert {"hi", "awadhi", "bhojpuri", "en"}.issubset(set(res.by_language.keys()))
        assert {"Lucknow", "Varanasi", "Sultanpur", "Gorakhpur", "Chitrakoot"} == set(
            res.by_district.keys()
        )
        assert "top1_accuracy" in res.baseline_metrics

    # Verify GET /eval/scorecard returns the stored run
    r_get = client.get("/eval/scorecard")
    assert r_get.status_code == 200
    assert r_get.json()["id"] == res.id

    # Verify POST /eval/run creates a new EvalRun row
    r_post = client.post("/eval/run")
    assert r_post.status_code == 200
    assert r_post.json()["id"] > res.id
