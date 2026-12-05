from datetime import datetime
from typing import Optional
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class DuplicateCluster(Base):
    __tablename__ = "duplicate_clusters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    master_grievance_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("grievances.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    department_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("departments.id", ondelete="RESTRICT"), nullable=True
    )
    district_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("districts.id", ondelete="RESTRICT"), nullable=True
    )
    category: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    member_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    cluster_quality_score: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    master_grievance = relationship("Grievance", foreign_keys=[master_grievance_id])
    department = relationship("Department")
    district = relationship("District")
    members = relationship(
        "DuplicateClusterMember",
        back_populates="cluster",
        cascade="all, delete-orphan",
    )


class DuplicateClusterMember(Base):
    __tablename__ = "duplicate_cluster_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cluster_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("duplicate_clusters.id", ondelete="CASCADE"), nullable=False, index=True
    )
    grievance_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("grievances.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    cluster = relationship("DuplicateCluster", back_populates="members")
    grievance = relationship("Grievance")
