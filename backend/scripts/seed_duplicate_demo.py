"""Idempotent Phase 9 duplicate-cluster demo seed script.

Seeds 16 synthetic variations (Hindi, Awadhi-influenced Hindi, and Hinglish) of
the Ward 12 broken handpump complaint in Lucknow so HDBSCAN clusters them into
a single master ticket, plus 1 identical complaint in Varanasi to prove
cross-district isolation.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_session_factory
from app.models import (
    AuditLog,
    Department,
    District,
    Grievance,
    GrievanceFieldConfidence,
    GrievanceStatusEnum,
    InputModeEnum,
)
from app.services.deduplicator import embed_and_deduplicate

WARD_12_VARIANTS = [
    ("SANKET-DUP-LKO-001", "hi", "लखनऊ के वार्ड 12 में मुख्य चौराहे का हैंडपंप 3 महीने से खराब है, गंदा पानी आ रहा है।"),
    ("SANKET-DUP-LKO-002", "hi", "वार्ड 12 लखनऊ का सरकारी हैंडपंप कई महीनों से टूटा पड़ा है, पानी नहीं निकलता।"),
    ("SANKET-DUP-LKO-003", "awadhi", "भैया हमार वार्ड 12 मा नल एकदम बिगड़ बा, 3 महीने से पानी नाही मिलत बा।"),
    ("SANKET-DUP-LKO-004", "hi", "Ward 12 Lucknow ka handpump 3 mahine se kharab hai, log ganda paani peene ko majboor hain."),
    ("SANKET-DUP-LKO-005", "awadhi", "हमार मोहल्ला वार्ड 12 मा सरकारी नल खराब होय गवा बा, पेयजल की बड़ी दिक्कत है।"),
    ("SANKET-DUP-LKO-006", "hi", "कृपया वार्ड 12 का खराब हैंडपंप ठीक कराएं, तीन महीने से पीने का पानी बंद है।"),
    ("SANKET-DUP-LKO-007", "en", "Ward 12 public handpump is broken and non-functional for 3 months, dirty water issue."),
    ("SANKET-DUP-LKO-008", "hi", "वार्ड 12 में पानी की टंकी के पास लगा हैंडपंप खराब है, गंदा पानी आता है।"),
    ("SANKET-DUP-LKO-009", "awadhi", "वार्ड 12 मा नल टूट गवा बा, 3 महीने से कोई मरम्मत नहीं हुई।"),
    ("SANKET-DUP-LKO-010", "hi", "Ward 12 ka sarkari handpump band pada hai, drinking water problem for months."),
    ("SANKET-DUP-LKO-011", "hi", "लखनऊ वार्ड 12 में हैंडपंप की मरम्मत तुरंत कराई जाए, 3 महीने से खराब है।"),
    ("SANKET-DUP-LKO-012", "awadhi", "साहब वार्ड 12 का हैंडपंप बिगड़ बा, मोहल्ले में पीने का पानी नहीं है।"),
    ("SANKET-DUP-LKO-013", "hi", "वार्ड 12 का हैंडपंप खराब होने से लोग गंदा पानी पीने को मजबूर हैं।"),
    ("SANKET-DUP-LKO-014", "en", "Handpump repair needed urgently in Ward 12, broken for 3 months."),
    ("SANKET-DUP-LKO-015", "hi", "वार्ड 12 में पीने के पानी का हैंडपंप 3 महीने से बंद पड़ा है।"),
    ("SANKET-DUP-LKO-016", "awadhi", "हमार वार्ड 12 मा नल खराब बा, गंदा पानी निकलत बा।"),
]

VARANASI_ISOLATION_CASE = (
    "SANKET-DUP-VNS-001",
    "hi",
    "वार्ड 12 में मुख्य चौराहे का हैंडपंप 3 महीने से खराब है, गंदा पानी आ रहा है।",
)


def seed_duplicate_demo(session: Session) -> dict[str, int]:
    jal = session.execute(
        select(Department).where(Department.code == "JAL_NIGAM")
    ).scalar_one()
    lucknow = session.execute(
        select(District).where(District.name == "Lucknow")
    ).scalar_one()
    varanasi = session.execute(
        select(District).where(District.name == "Varanasi")
    ).scalar_one()

    cluster_id = None
    created_count = 0

    for ticket_id, lang, text in WARD_12_VARIANTS:
        g = session.execute(
            select(Grievance).where(Grievance.ticket_id == ticket_id)
        ).scalar_one_or_none()
        if g is None:
            g = Grievance(
                ticket_id=ticket_id,
                raw_text_redacted=text,
                input_mode=InputModeEnum.text,
                language=lang,
                department_id=jal.id,
                district_id=lucknow.id,
                category="Handpump Repair",
                subcategory="Broken Handpump",
                urgency_score=4,
                sla_days=2,
                status=GrievanceStatusEnum.auto_routed,
            )
            session.add(g)
            session.flush()
            for field, val in (("department", 0.94), ("category", 0.92), ("district", 0.95)):
                session.add(
                    GrievanceFieldConfidence(
                        grievance_id=g.id, field_name=field, confidence_value=val
                    )
                )
            session.add(
                AuditLog(
                    grievance_id=g.id,
                    action="routed",
                    actor="ai",
                    model_version="demo-seed-v1",
                    confidence_at_action=0.92,
                    reason="Routed to UP Jal Nigam (Lucknow district) — Ward 12 handpump failure",
                )
            )
            session.commit()
            created_count += 1
        cid = embed_and_deduplicate(
            g.id,
            session,
            summary_text="Ward 12 handpump broken and dirty water for 3 months in Lucknow.",
        )
        if cid is not None:
            cluster_id = cid

    # Seed 1 identical text in Varanasi to prove cross-district isolation
    v_ticket, v_lang, v_text = VARANASI_ISOLATION_CASE
    gv = session.execute(
        select(Grievance).where(Grievance.ticket_id == v_ticket)
    ).scalar_one_or_none()
    if gv is None:
        gv = Grievance(
            ticket_id=v_ticket,
            raw_text_redacted=v_text,
            input_mode=InputModeEnum.text,
            language=v_lang,
            department_id=jal.id,
            district_id=varanasi.id,
            category="Handpump Repair",
            urgency_score=4,
            sla_days=2,
            status=GrievanceStatusEnum.auto_routed,
        )
        session.add(gv)
        session.flush()
        for field, val in (("department", 0.94), ("category", 0.92), ("district", 0.95)):
            session.add(
                GrievanceFieldConfidence(
                    grievance_id=gv.id, field_name=field, confidence_value=val
                )
            )
        session.commit()
    embed_and_deduplicate(
        gv.id,
        session,
        summary_text="Ward 12 handpump broken and dirty water for 3 months in Varanasi.",
    )

    return {"created": created_count, "lucknow_cluster_id": cluster_id or 0}


def main() -> None:
    session_factory = get_session_factory()
    with session_factory() as session:
        res = seed_duplicate_demo(session)
    print(f"Duplicate demo seed complete: {res}")


if __name__ == "__main__":
    main()
