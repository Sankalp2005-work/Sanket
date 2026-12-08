import threading
import time
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.services.eval_harness import (
    EvalRunResponse,
    OfflineEvalLLM,
    get_latest_scorecard,
    run_evaluation_harness,
)

router = APIRouter(prefix="/eval", tags=["evaluation"])

_eval_run_lock = threading.Lock()
_last_eval_completed_at: float = 0.0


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
    """Run the gold-set evaluation harness and persist a new EvalRun.

    One run at a time, with a short cooldown, so repeated clicks cannot queue up
    expensive runs (each LLM run makes one provider call per case).
    """
    global _last_eval_completed_at
    if not _eval_run_lock.acquire(blocking=False):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An evaluation run is already in progress. Please wait for it to finish.",
        )
    try:
        cooldown = get_settings().eval_run_cooldown_seconds
        elapsed = time.monotonic() - _last_eval_completed_at
        if _last_eval_completed_at > 0 and elapsed < cooldown:
            retry_after = int(cooldown - elapsed) + 1
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Evaluation run cooldown active. Please retry in {retry_after}s.",
            )
        client = OfflineEvalLLM() if engine == "offline" else None
        result = run_evaluation_harness(db, llm_client=client, max_cases=limit)
        _last_eval_completed_at = time.monotonic()
        return result
    finally:
        _eval_run_lock.release()
