import enum
from datetime import datetime
from typing import Optional
from sqlalchemy import JSON, DateTime, Enum, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class InputModeEnum(str, enum.Enum):
    text = "text"
    voice = "voice"
    photo = "photo"


class GrievanceStatusEnum(str, enum.Enum):
    pending = "pending"
    auto_routed = "auto_routed"
    abstained = "abstained"
    overridden = "overridden"
    resolved = "resolved"  # officer reported done; awaiting citizen confirmation
    reopened = "reopened"  # citizen said the problem remains
    closed = "closed"


class Grievance(Base):
    __tablename__ = "grievances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    raw_text_redacted: Mapped[str] = mapped_column(Text, nullable=False)
    input_mode: Mapped[InputModeEnum] = mapped_column(
        Enum(InputModeEnum, name="input_mode_enum"), nullable=False
    )
    language: Mapped[str] = mapped_column(String(32), nullable=False, default="hi")
    domain: Mapped[str] = mapped_column(String(64), nullable=False, default="jansunwai_1076", index=True)

    department_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("departments.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    category: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    subcategory: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    district_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("districts.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    block_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("blocks.id", ondelete="RESTRICT"), nullable=True, index=True
    )

    urgency_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sla_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    transcription_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    evidence_tags: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True)
    tag_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    status: Mapped[GrievanceStatusEnum] = mapped_column(
        Enum(GrievanceStatusEnum, name="grievance_status_enum"),
        nullable=False,
        default=GrievanceStatusEnum.pending,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    field_confidences = relationship(
        "GrievanceFieldConfidence", back_populates="grievance", cascade="all, delete-orphan"
    )
    audit_entries = relationship("AuditLog", back_populates="grievance")
    department = relationship("Department", lazy="joined")
    district = relationship("District", lazy="joined")
    block = relationship("Block", lazy="joined")
