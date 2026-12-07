from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class GrievanceResolution(Base):
    """An officer's report that a grievance was resolved, and the citizen's verdict on it.

    A grievance can have several: each reopen by the citizen leads to a new resolution.
    The officer's note is PII-redacted before storage, like the complaint itself.
    """

    __tablename__ = "grievance_resolutions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    grievance_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("grievances.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    officer_id: Mapped[str] = mapped_column(String(120), nullable=False)
    note_redacted: Mapped[str] = mapped_column(Text, nullable=False)

    # Resolution Integrity Check, computed when the officer submits.
    integrity_score: Mapped[int] = mapped_column(Integer, nullable=False)
    integrity_verdict: Mapped[str] = mapped_column(String(32), nullable=False)  # specific | needs_review
    integrity_flags: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    integrity_version: Mapped[str] = mapped_column(String(64), nullable=False)
    flags_acknowledged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Citizen confirmation (the 1076 feedback-call step, done online).
    citizen_satisfied: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    feedback_reason: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    feedback_comment_redacted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    feedback_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    grievance = relationship("Grievance")
