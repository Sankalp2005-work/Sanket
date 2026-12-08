from datetime import datetime, timedelta, timezone
from typing import Optional

import numpy as np
from sklearn.cluster import HDBSCAN
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    DuplicateCluster,
    DuplicateClusterMember,
    Grievance,
    GrievanceEmbedding,
)
from app.services.embedder import EmbedderClient, get_embedder, used_model_name


def _cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    denom = float(np.linalg.norm(vec_a) * np.linalg.norm(vec_b))
    if denom <= 1e-12:
        return 0.0
    val = float(np.dot(vec_a, vec_b) / denom)
    return max(0.0, min(1.0, val))


def _compute_cluster_quality(vectors: list[np.ndarray]) -> float:
    """Mean pairwise cosine similarity across cluster members."""
    n = len(vectors)
    if n <= 1:
        return 1.0
    sims: list[float] = []
    for i in range(n):
        for j in range(i + 1, n):
            sims.append(_cosine_similarity(vectors[i], vectors[j]))
    return round(sum(sims) / len(sims), 4) if sims else 1.0


def embed_and_deduplicate(
    grievance_id: int,
    db: Session,
    summary_text: Optional[str] = None,
    embedder: Optional[EmbedderClient] = None,
    window_days: int = 30,
    min_cluster_size: int = 2,
    min_member_similarity: float = 0.78,
) -> Optional[int]:
    """Compute embedding for a grievance and run scoped HDBSCAN clustering.

    Scope: same department_id AND same district_id within `window_days`.
    Returns the DuplicateCluster ID if grouped into a cluster, else None.
    """
    grievance = db.get(Grievance, grievance_id)
    if grievance is None:
        return None

    client = embedder or get_embedder()
    text_for_embedding = (summary_text or "").strip() or grievance.raw_text_redacted
    vec_list = np.asarray(client.embed(text_for_embedding), dtype=np.float32).tolist()
    model_name = used_model_name(client)

    existing_emb = db.execute(
        select(GrievanceEmbedding).where(GrievanceEmbedding.grievance_id == grievance.id)
    ).scalar_one_or_none()
    if existing_emb is None:
        existing_emb = GrievanceEmbedding(
            grievance_id=grievance.id,
            embedding=vec_list,
            model_name=model_name,
        )
        db.add(existing_emb)
    else:
        existing_emb.embedding = vec_list
        existing_emb.model_name = model_name
    db.flush()

    # Do not cluster cross-district or unassigned department/district grievances
    if grievance.department_id is None or grievance.district_id is None:
        db.commit()
        return None

    cutoff = datetime.now(timezone.utc) - timedelta(days=window_days)
    rows = db.execute(
        select(Grievance, GrievanceEmbedding)
        .join(GrievanceEmbedding, GrievanceEmbedding.grievance_id == Grievance.id)
        .where(
            Grievance.department_id == grievance.department_id,
            Grievance.district_id == grievance.district_id,
            Grievance.created_at >= cutoff,
            # Vectors from different models live in unrelated spaces: compare like with like.
            GrievanceEmbedding.model_name == model_name,
        )
        .order_by(Grievance.created_at.asc(), Grievance.id.asc())
    ).all()

    if len(rows) < min_cluster_size:
        db.commit()
        return None

    candidate_grievances: list[Grievance] = [r[0] for r in rows]
    candidate_vectors = [
        np.asarray(r[1].embedding, dtype=np.float32).astype(np.float64) for r in rows
    ]
    matrix = np.vstack(candidate_vectors)

    clusterer = HDBSCAN(
        min_cluster_size=min_cluster_size,
        min_samples=1,
        metric="cosine",
        allow_single_cluster=True,
        copy=True,
    )
    labels = clusterer.fit_predict(matrix)

    target_idx = next(
        i for i, g in enumerate(candidate_grievances) if g.id == grievance.id
    )
    target_label = int(labels[target_idx])
    if target_label == -1:
        db.commit()
        return None

    raw_member_indices = [i for i, lbl in enumerate(labels) if int(lbl) == target_label]
    # Guard against HDBSCAN allow_single_cluster pulling an unrelated point when N is tiny
    target_vec = candidate_vectors[target_idx]
    member_indices = [
        i
        for i in raw_member_indices
        if _cosine_similarity(candidate_vectors[i], target_vec) >= min_member_similarity
    ]
    if target_idx not in member_indices:
        member_indices.append(target_idx)
    if len(member_indices) < min_cluster_size:
        db.commit()
        return None

    cluster_grievances = [candidate_grievances[i] for i in member_indices]
    cluster_vectors = [candidate_vectors[i] for i in member_indices]

    # Elect earliest grievance as master ticket
    master_grievance = cluster_grievances[0]
    master_vec = cluster_vectors[0]
    quality_score = _compute_cluster_quality(cluster_vectors)

    # Reuse existing cluster row for master_grievance if present, else create
    cluster = db.execute(
        select(DuplicateCluster).where(
            DuplicateCluster.master_grievance_id == master_grievance.id
        )
    ).scalar_one_or_none()
    if cluster is None:
        cluster = DuplicateCluster(
            master_grievance_id=master_grievance.id,
            department_id=grievance.department_id,
            district_id=grievance.district_id,
            category=master_grievance.category or grievance.category,
            member_count=len(cluster_grievances),
            cluster_quality_score=quality_score,
        )
        db.add(cluster)
        db.flush()
    else:
        cluster.member_count = len(cluster_grievances)
        cluster.cluster_quality_score = quality_score
        cluster.category = cluster.category or grievance.category

    is_new_membership = False
    for g_item, g_vec in zip(cluster_grievances, cluster_vectors):
        sim = round(_cosine_similarity(master_vec, g_vec), 4)
        member_row = db.execute(
            select(DuplicateClusterMember).where(
                DuplicateClusterMember.grievance_id == g_item.id
            )
        ).scalar_one_or_none()
        if member_row is None:
            db.add(
                DuplicateClusterMember(
                    cluster_id=cluster.id,
                    grievance_id=g_item.id,
                    similarity_score=sim,
                )
            )
            if g_item.id == grievance.id:
                is_new_membership = True
        else:
            if member_row.cluster_id != cluster.id and g_item.id == grievance.id:
                is_new_membership = True
            member_row.cluster_id = cluster.id
            member_row.similarity_score = sim

    if is_new_membership:
        db.add(
            AuditLog(
                grievance_id=grievance.id,
                action="cluster_merged",
                actor="ai",
                model_version=model_name,
                confidence_at_action=quality_score,
                reason=(
                    f"Grouped into duplicate cluster #{cluster.id} "
                    f"(master={master_grievance.ticket_id}, members={len(cluster_grievances)}, "
                    f"quality={quality_score:.2f})"
                ),
            )
        )

    db.commit()
    return cluster.id
