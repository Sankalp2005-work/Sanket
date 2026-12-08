import uuid

from fastapi.testclient import TestClient

from app.core.db import get_session_factory
from app.main import app
from app.models import (
    Department,
    District,
    DuplicateCluster,
    DuplicateClusterMember,
    Grievance,
    GrievanceStatusEnum,
    InputModeEnum,
)
from app.services.deduplicator import embed_and_deduplicate
from scripts.seed_duplicate_demo import seed_duplicate_demo

client = TestClient(app)


def _create_classified_grievance(
    session,
    *,
    dept_id: int,
    district_id: int,
    category: str,
    text: str,
) -> Grievance:
    g = Grievance(
        ticket_id=f"SANKET-DEDUP-{uuid.uuid4().hex[:6].upper()}",
        raw_text_redacted=text,
        input_mode=InputModeEnum.text,
        language="hi",
        department_id=dept_id,
        district_id=district_id,
        category=category,
        urgency_score=4,
        sla_days=2,
        status=GrievanceStatusEnum.auto_routed,
    )
    session.add(g)
    session.commit()
    session.refresh(g)
    return g


def test_near_duplicates_cluster_and_dissimilar_or_cross_district_stay_separate():
    """Verify same-district duplicates cluster, dissimilar stay out, cross-district never merge."""
    session_factory = get_session_factory()
    with session_factory() as session:
        dept = session.query(Department).filter(Department.code == "UPPCL_POWER").first()
        dist_a = session.query(District).filter(District.name == "Chitrakoot").first()
        dist_b = session.query(District).filter(District.name == "Gorakhpur").first()
        assert dept is not None and dist_a is not None and dist_b is not None

        ward_num = (uuid.uuid4().int % 8000) + 1000
        g1 = _create_classified_grievance(
            session,
            dept_id=dept.id,
            district_id=dist_a.id,
            category="Transformer Burnout",
            text=f"Ward {ward_num} transformer burnt and sparking for 2 days, bijli outage.",
        )
        g2 = _create_classified_grievance(
            session,
            dept_id=dept.id,
            district_id=dist_a.id,
            category="Transformer Burnout",
            text=f"Ward {ward_num} mein bijli transformer jal gaya hai, sparking aur outage.",
        )
        g_dissimilar = _create_classified_grievance(
            session,
            dept_id=dept.id,
            district_id=dist_a.id,
            category="Billing Issue",
            text="Wrong electricity meter billing amount on monthly invoice certificate.",
        )
        g_other_dist = _create_classified_grievance(
            session,
            dept_id=dept.id,
            district_id=dist_b.id,
            category="Transformer Burnout",
            text=f"Ward {ward_num} transformer burnt and sparking for 2 days, bijli outage.",
        )

        embed_and_deduplicate(g1.id, session, summary_text=g1.raw_text_redacted)
        c2 = embed_and_deduplicate(g2.id, session, summary_text=g2.raw_text_redacted)
        c_dis = embed_and_deduplicate(
            g_dissimilar.id, session, summary_text=g_dissimilar.raw_text_redacted
        )
        c_other = embed_and_deduplicate(
            g_other_dist.id, session, summary_text=g_other_dist.raw_text_redacted
        )

        assert c2 is not None
        assert c_dis != c2
        assert c_other != c2

        m1 = (
            session.query(DuplicateClusterMember)
            .filter(DuplicateClusterMember.grievance_id == g1.id)
            .first()
        )
        m2 = (
            session.query(DuplicateClusterMember)
            .filter(DuplicateClusterMember.grievance_id == g2.id)
            .first()
        )
        assert m1 is not None and m2 is not None
        assert m1.cluster_id == m2.cluster_id

        cluster = session.get(DuplicateCluster, m1.cluster_id)
        assert cluster is not None
        assert cluster.master_grievance_id == g1.id
        assert cluster.member_count >= 2
        assert 0.5 < cluster.cluster_quality_score <= 1.0


def test_seed_duplicate_demo_clusters_ward12_handpump_and_api_returns_it():
    """Seeded Ward 12 handpump variants cluster into 1 master ticket with 16+ members."""
    session_factory = get_session_factory()
    with session_factory() as session:
        res = seed_duplicate_demo(session)
        cid = res["lucknow_cluster_id"]
        assert cid > 0

    r_list = client.get("/clusters")
    assert r_list.status_code == 200
    clusters = r_list.json()
    target = next((c for c in clusters if c["id"] == cid), None)
    assert target is not None
    assert target["member_count"] >= 16
    assert target["district_name"] == "Lucknow"
    assert 0.6 <= target["cluster_quality_score"] <= 1.0

    r_detail = client.get(f"/clusters/{cid}")
    assert r_detail.status_code == 200
    detail = r_detail.json()
    member_tickets = {m["ticket_id"] for m in detail["members"]}
    assert "SANKET-DUP-LKO-001" in member_tickets
    assert "SANKET-DUP-VNS-001" not in member_tickets


class _FixedEmbedder:
    """Returns the same unit vector for every text, labelled as a given model."""

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * 1024
        vec[7] = 1.0
        return vec


def test_vectors_from_different_embedding_models_never_cluster_together():
    """A hosted BGE-M3 vector and a local-fallback vector share no space: do not compare them."""
    session_factory = get_session_factory()
    with session_factory() as session:
        dept = session.query(Department).filter(Department.code == "UPPCL_POWER").first()
        dist = session.query(District).filter(District.name == "Chitrakoot").first()
        ward = (uuid.uuid4().int % 8000) + 1000
        a = _create_classified_grievance(
            session, dept_id=dept.id, district_id=dist.id, category="Transformer Burnout",
            text=f"Ward {ward} transformer burnt, no power.",
        )
        b = _create_classified_grievance(
            session, dept_id=dept.id, district_id=dist.id, category="Transformer Burnout",
            text=f"Ward {ward} transformer burnt, no power since yesterday.",
        )
        model_a = f"model-a-{uuid.uuid4().hex[:6]}"
        model_b = f"model-b-{uuid.uuid4().hex[:6]}"
        assert embed_and_deduplicate(a.id, session, embedder=_FixedEmbedder(model_a)) is None
        # Identical vector, different model: must not merge.
        assert embed_and_deduplicate(b.id, session, embedder=_FixedEmbedder(model_b)) is None
        # Same model: identical vectors do merge.
        assert embed_and_deduplicate(b.id, session, embedder=_FixedEmbedder(model_a)) is not None


def test_hosted_embedder_labels_fallback_vectors_with_the_fallback_model():
    from app.services.embedder import HostedBGEM3Embedder, LocalMultilingualCivicEmbedder, used_model_name

    down = HostedBGEM3Embedder(api_url="http://127.0.0.1:9/v1/embeddings", api_key="", timeout_seconds=0.5)
    vec = down.embed("Ward 12 handpump kharab")
    assert len(vec) == 1024
    assert used_model_name(down) == LocalMultilingualCivicEmbedder.model_name
    assert used_model_name(LocalMultilingualCivicEmbedder()) == LocalMultilingualCivicEmbedder.model_name
