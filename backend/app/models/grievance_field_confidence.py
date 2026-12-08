from datetime import datetime
from typing import Optional
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class GrievanceFieldConfidence(Base):
    __tablename__ = "grievance_field_confidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    grievance_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("grievances.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field_name: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence_value: Mapped[float] = mapped_column(Float, nullable=False)
    calibrated_confidence_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    grievance = relationship("Grievance", back_populates="field_confidences")

    @property
    def effective_value(self) -> float:
        """Confidence the router gates on.

        ``confidence_value`` keeps the model's raw self-report for audit;
        ``calibrated_confidence_value`` holds the value after dual-key verification
        (e.g. capped when the offline Sentinel model disagrees).
        """
        if self.calibrated_confidence_value is not None:
            return self.calibrated_confidence_value
        return self.confidence_value
