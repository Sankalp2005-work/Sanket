from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import Grievance
from app.models.schemas import GrievanceDetailResponse

router = APIRouter(prefix="/grievances", tags=["grievances"])


@router.get("/{grievance_id}", response_model=GrievanceDetailResponse)
def get_grievance(
    grievance_id: int,
    db: Session = Depends(get_db),
) -> GrievanceDetailResponse:
    """Retrieve a stored grievance by its integer ID."""
    grievance = db.get(Grievance, grievance_id)
    if grievance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Grievance {grievance_id} not found",
        )
    return GrievanceDetailResponse.model_validate(grievance)
