import threading
import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.services.eval_harness import (
    EvalRunResponse,
    get_latest_scorecard,
    run_evaluation_harness,
)

router = APIRouter(prefix="/eval", tags=["evaluation"])

_eval_run_lock = threading.Lock()
_last_eval_completed_at: float = 0.0
_EVAL_COOLDOWN_SECONDS = 15.0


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
def trigger_eval_run(db: Session = Depends(get_db)) -> EvalRunResponse:
    """Execute the full gold-set evaluation harness and persist a new EvalRun."""
    global _last_eval_completed_at
    if not _eval_run_lock.acquire(blocking=False):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An evaluation run is already in progress. Please wait for it to finish.",
        )
    try:
        elapsed = time.monotonic() - _last_eval_completed_at
        if _last_eval_completed_at > 0 and elapsed < _EVAL_COOLDOWN_SECONDS:
            retry_after = int(_EVAL_COOLDOWN_SECONDS - elapsed) + 1
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Evaluation run cooldown active. Please retry in {retry_after}s.",
            )
        result = run_evaluation_harness(db)
        _last_eval_completed_at = time.monotonic()
        return result
    finally:
        _eval_run_lock.release()
