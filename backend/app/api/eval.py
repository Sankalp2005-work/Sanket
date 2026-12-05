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
    return run_evaluation_harness(db)
