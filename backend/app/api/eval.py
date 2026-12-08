from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.services.eval_harness import (
    EvalRunResponse,
    OfflineEvalLLM,
    get_latest_scorecard,
    run_evaluation_harness,
)

router = APIRouter(prefix="/eval", tags=["evaluation"])


@router.get("/scorecard", response_model=Optional[EvalRunResponse])
def get_eval_scorecard(db: Session = Depends(get_db)) -> Optional[EvalRunResponse]:
    """Return the most recent persisted evaluation run scorecard."""
    latest = get_latest_scorecard(db)
    if latest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No evaluation run recorded yet. Trigger POST /eval/run first.",
        )
    return latest


@router.post("/run", response_model=EvalRunResponse)
def trigger_eval_run(
    db: Session = Depends(get_db),
    engine: Literal["offline", "llm"] = Query(
        "offline",
        description="offline: the Sentinel engine, seconds and ₹0. llm: the LLM + dual-key pipeline "
        "(one provider call per case; free tiers need a small limit or scripts/run_eval.py).",
    ),
    limit: Optional[int] = Query(None, ge=10, le=500, description="Evaluate an evenly spaced sample of this many cases."),
) -> EvalRunResponse:
    """Run the gold-set evaluation harness and persist a new EvalRun."""
    client = OfflineEvalLLM() if engine == "offline" else None
    return run_evaluation_harness(db, llm_client=client, max_cases=limit)
