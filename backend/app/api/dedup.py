from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.core.db import get_db
from app.models import DuplicateCluster, DuplicateClusterMember

router = APIRouter(prefix="/clusters", tags=["deduplication"])


class ClusterSummaryResponse(BaseModel):
    id: int
    master_grievance_id: int
    master_ticket_id: str
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    district_id: Optional[int] = None
    district_name: Optional[str] = None
    category: Optional[str] = None
    member_count: int
    cluster_quality_score: float
    created_at: datetime


class ClusterMemberDetail(BaseModel):
    grievance_id: int
    ticket_id: str
    snippet: str
    similarity_score: float
    is_master: bool
    status: str
    created_at: datetime


class ClusterDetailResponse(ClusterSummaryResponse):
    members: list[ClusterMemberDetail]


@router.get("", response_model=list[ClusterSummaryResponse])
def list_clusters(db: Session = Depends(get_db)) -> list[ClusterSummaryResponse]:
    """List all detected duplicate clusters ordered by member count."""
    clusters = (
        db.execute(
            select(DuplicateCluster)
            .options(
                selectinload(DuplicateCluster.master_grievance),
                selectinload(DuplicateCluster.department),
                selectinload(DuplicateCluster.district),
            )
            .order_by(desc(DuplicateCluster.member_count), desc(DuplicateCluster.id))
        )
        .scalars()
        .all()
    )

    return [
        ClusterSummaryResponse(
            id=c.id,
            master_grievance_id=c.master_grievance_id,
            master_ticket_id=c.master_grievance.ticket_id,
            department_id=c.department_id,
            department_name=c.department.name if c.department else None,
            district_id=c.district_id,
            district_name=c.district.name if c.district else None,
            category=c.category,
            member_count=c.member_count,
            cluster_quality_score=c.cluster_quality_score,
            created_at=c.created_at,
        )
        for c in clusters
    ]


@router.get("/{cluster_id}", response_model=ClusterDetailResponse)
def get_cluster_detail(
    cluster_id: int,
    db: Session = Depends(get_db),
) -> ClusterDetailResponse:
    """Return cluster metadata plus all member ticket IDs and similarity scores."""
    cluster = db.execute(
        select(DuplicateCluster)
        .options(
            selectinload(DuplicateCluster.master_grievance),
            selectinload(DuplicateCluster.department),
            selectinload(DuplicateCluster.district),
            selectinload(DuplicateCluster.members).selectinload(
                DuplicateClusterMember.grievance
            ),
        )
        .where(DuplicateCluster.id == cluster_id)
    ).scalar_one_or_none()

    if cluster is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cluster {cluster_id} not found",
        )

    members_sorted = sorted(
        cluster.members, key=lambda m: (m.grievance_id != cluster.master_grievance_id, -m.similarity_score)
    )
    member_details = [
        ClusterMemberDetail(
            grievance_id=m.grievance_id,
            ticket_id=m.grievance.ticket_id,
            snippet=m.grievance.raw_text_redacted[:160],
            similarity_score=m.similarity_score,
            is_master=(m.grievance_id == cluster.master_grievance_id),
            status=m.grievance.status.value,
            created_at=m.grievance.created_at,
        )
        for m in members_sorted
    ]

    return ClusterDetailResponse(
        id=cluster.id,
        master_grievance_id=cluster.master_grievance_id,
        master_ticket_id=cluster.master_grievance.ticket_id,
        department_id=cluster.department_id,
        department_name=cluster.department.name if cluster.department else None,
        district_id=cluster.district_id,
        district_name=cluster.district.name if cluster.district else None,
        category=cluster.category,
        member_count=cluster.member_count,
        cluster_quality_score=cluster.cluster_quality_score,
        created_at=cluster.created_at,
        members=member_details,
    )
