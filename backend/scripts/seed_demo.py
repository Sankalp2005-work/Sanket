"""One-command idempotent demo seed script for SANKET (Phase 18).

Resets application tables cleanly, seeds:
- 6 departments (jansunwai_1076), 5 UP demo districts, 12 blocks
- 2 validated domain configs (jansunwai_1076 active, up_tourism inactive)
- 1,500 synthetic grievances across 6 depts x 5 districts x text/voice/photo
  including a 47-complaint Ward 12 broken handpump duplicate cluster & 48h spike
- 150-case stratified gold evaluation set + baseline/scorecard run
- Rolling 24h AI telemetry traces for the live Cost Meter

Zero real citizen PII exists anywhere in this seed dataset.
"""

from datetime import datetime, timedelta, timezone
import json
import random
from pathlib import Path

import numpy as np
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.db import get_session_factory
from app.core.tracing import compute_call_cost_inr
from app.models import (
    AICallTrace,
    AuditLog,
    Department,
    District,
    DomainConfig,
    DuplicateCluster,
    DuplicateClusterMember,
    Grievance,
    GrievanceEmbedding,
    GrievanceFieldConfidence,
    GrievanceStatusEnum,
    InputModeEnum,
)
from app.services.domain_loader import activate_domain_config, seed_default_domain_configs
from app.services.embedder import LocalMultilingualCivicEmbedder
from app.services.eval_harness import load_gold_cases_from_jsonl, run_evaluation_harness
from scripts.seed_db import seed_reference_data

TOTAL_DEMO_COMPLAINTS = 1500
WARD12_CLUSTER_SIZE = 47

_CATEGORY_TEMPLATES: dict[str, list[tuple[str, str, str, int, int]]] = {
    "JAL_NIGAM": [
        ("Handpump Repair", "hi", "{dist} में हैंडपंप कई दिनों से खराब है, पीने के पानी की समस्या है।", 4, 2),
        ("Contaminated Water", "awadhi", "{dist} मा गंदा पानी आवत बा, नल से बदबू आ रही है।", 4, 2),
        ("Pipeline Leakage", "en", "Main drinking water pipeline leakage reported in {dist}.", 3, 3),
    ],
    "PWD_ROADS": [
        ("Road Damage", "hi", "{dist} के मुख्य मार्ग पर गड्ढे होने से आवागमन बाधित है।", 3, 5),
        ("Waterlogging", "hi", "{dist} वार्ड 12 में सड़क पर जलभराव की गंभीर समस्या है।", 4, 3),
        ("Bridge / Culvert", "bhojpuri", "{dist} क्षेत्र में पुलिया टूट गइल बा, मरम्मत करावल जाव।", 4, 4),
    ],
    "UPPCL_POWER": [
        ("Power Outage", "awadhi", "{dist} मा 24 घंटे से बत्ती गुल बा, बिजली सप्लाई बंद है।", 4, 1),
        ("Transformer Burnout", "hi", "{dist} में ट्रांसफार्मर जल गया है, तुरंत बदला जाए।", 4, 1),
        ("Live Wire Hazard", "hi", "{dist} बाजार में बिजली का लाइव तार लटक रहा है, करंट का खतरा।", 5, 1),
    ],
    "HEALTH_CMO": [
        ("Hospital / PHC Services", "hi", "{dist} स्वास्थ्य केंद्र पर डॉक्टर समय से उपलब्ध नहीं रहते।", 4, 1),
        ("Medicine Availability", "bhojpuri", "{dist} अस्पताल में जरूरी दवाई उपलब्ध नइखे।", 3, 2),
        ("Disease Outbreak / Dengue", "en", "Rising dengue cases in {dist}, fogging and medical camp needed.", 5, 1),
    ],
    "EDUCATION_BSA": [
        ("School Infrastructure", "hi", "{dist} प्राथमिक विद्यालय की छत और शौचालय की मरम्मत कराएं।", 3, 4),
        ("Teacher Attendance", "awadhi", "{dist} स्कूल मा शिक्षक नियमित नाही आवत बाड़न।", 3, 4),
        ("Mid-Day Meal", "hi", "{dist} विद्यालय में मध्याह्न भोजन वितरण बाधित है।", 2, 4),
    ],
    "REVENUE_DM": [
        ("Land Mutation", "hi", "{dist} तहसील में दाखिल खारिज का मामला महीनों से लंबित है।", 2, 7),
        ("Land Encroachment", "bhojpuri", "{dist} में सरकारी जमीन पर अतिक्रमण हटावल जाव।", 3, 6),
        ("Certificate Issuance", "en", "Income certificate verification pending at {dist} tehsil.", 1, 7),
    ],
}


class _DemoSeedEvalLLM:
    """Deterministic seed-time evaluator producing realistic gold-set metrics."""

    model_version = "gpt-4o-mini-demo-seed"

    def __init__(self) -> None:
        self.last_usage = {"input_tokens": 580, "output_tokens": 160}

    def complete(self, messages: list[dict[str, str]]) -> str:
        from app.services.baseline_router import baseline_keyword_route

        user_msg = messages[-1]["content"]
        base = baseline_keyword_route(user_msg)
        dept = base.predicted_department
        if "चापाकल" in user_msg or "नल" in user_msg:
            dept = "JAL_NIGAM"
        elif "बत्ती" in user_msg or "बिजली" in user_msg:
            dept = "UPPCL_POWER"
        elif "मास्टर" in user_msg or "विद्यालय" in user_msg or "स्कूल" in user_msg:
            dept = "EDUCATION_BSA"
        elif "लेखपाल" in user_msg or "दाखिल" in user_msg or "भूमि" in user_msg:
            dept = "REVENUE_DM"
        elif "अस्पताल" in user_msg or "स्वास्थ्य" in user_msg or "डेंगू" in user_msg:
            dept = "HEALTH_CMO"
        elif "सड़क" in user_msg or "पुलिया" in user_msg:
            dept = "PWD_ROADS"

        # Reflect realistic dialect confidence drop (equity gap visible for Phase 17)
        is_dialect = any(tok in user_msg for tok in ("मा ", "बा,", "बा।", "गइल"))
        conf = 0.74 if is_dialect else 0.91
        dist = next(
            (d for d in ("Lucknow", "Varanasi", "Sultanpur", "Gorakhpur", "Chitrakoot") if d in user_msg),
            "Lucknow",
        )
        return json.dumps(
            {
                "department": dept,
                "category": "Demo Eval",
                "subcategory": None,
                "district": dist,
                "block": None,
                "summary": "Seed evaluation summary.",
                "field_confidence": {
                    "department": conf,
                    "category": 0.90,
                    "district": 0.92,
                    "block": 0.55,
                },
            }
        )


def ensure_all_75_up_districts(session: Session) -> None:
    """Populate all 75 Uttar Pradesh districts from up_districts.geojson if missing."""
    geojson_path = Path(__file__).resolve().parents[1] / "assets" / "up_districts.geojson"
    if not geojson_path.exists():
        return
    geojson = json.loads(geojson_path.read_text(encoding="utf-8"))
    existing_names = {
        name.lower(): True
        for (name,) in session.query(District.name).all()
    }
    existing_lgds = {
        code
        for (code,) in session.query(District.lgd_code).all()
    }
    added = False
    for feat in geojson.get("features", []):
        props = feat.get("properties") or {}
        name = str(props.get("name", "")).strip()
        raw_lgd = str(props.get("lgd_code", "")).strip()
        if not name or name.lower() in existing_names:
            continue
        if not raw_lgd or raw_lgd.upper() in {"NA", "N/A", "NONE", "NULL"} or raw_lgd in existing_lgds:
            lgd_code = f"UP_LGD_{name.upper().replace(' ', '_')}"
        else:
            lgd_code = raw_lgd
        session.add(
            District(
                name=name,
                lgd_code=lgd_code,
                state="Uttar Pradesh",
            )
        )
        existing_names[name.lower()] = True
        existing_lgds.add(lgd_code)
        added = True
    if added:
        session.commit()


def reset_and_seed_demo(session: Session) -> dict[str, int]:
    """Reset application tables and populate a deterministic 1,500-complaint demo state."""
    rng = random.Random(20261205)
    now = datetime.now(timezone.utc)

    # 1. Clean application tables (TRUNCATE bypasses row-level delete trigger safely for reset)
    session.execute(
        text(
            "TRUNCATE TABLE ai_call_traces, eval_runs, eval_gold_cases, "
            "duplicate_cluster_members, duplicate_clusters, grievance_embeddings, "
            "grievance_field_confidence, audit_log, grievances RESTART IDENTITY CASCADE;"
        )
    )
    session.commit()

    # 2. Reference data, all 75 UP districts & domain configs (ensure jansunwai_1076 is active)
    seed_reference_data(session)
    ensure_all_75_up_districts(session)
    seed_reference_data(session)
    seed_default_domain_configs(session)
    cfg_1076 = (
        session.query(DomainConfig)
        .filter(DomainConfig.domain_name == "jansunwai_1076")
        .first()
    )
    if cfg_1076 is not None:
        activate_domain_config(cfg_1076.id, session)

    depts = (
        session.query(Department)
        .filter(Department.domain == "jansunwai_1076")
        .order_by(Department.id.asc())
        .all()
    )
    districts = session.query(District).order_by(District.id.asc()).all()
    dept_by_code = {d.code: d for d in depts}
    dist_by_name = {d.name: d for d in districts}

    # Weight major hubs higher while distributing across all 75 UP districts
    hub_weights = {
        "Lucknow": 10,
        "Varanasi": 8,
        "Prayagraj": 7,
        "Kanpur Nagar": 7,
        "Agra": 6,
        "Gorakhpur": 6,
        "Sultanpur": 5,
        "Meerut": 5,
        "Ghaziabad": 5,
        "Chitrakoot": 4,
    }
    weighted_districts: list[District] = []
    for d in districts:
        weight = hub_weights.get(d.name, 1)
        weighted_districts.extend([d] * weight)

    # 3. Seed 47 Ward 12 broken handpump duplicates in Lucknow (last 24h) -> cluster + spike
    jal = dept_by_code["JAL_NIGAM"]
    lko = dist_by_name["Lucknow"]
    embedder = LocalMultilingualCivicEmbedder()
    cluster_vec = np.asarray(
        embedder.embed("Ward 12 handpump broken and dirty water in Lucknow for 3 months."),
        dtype=np.float32,
    ).tolist()

    cluster_grievances: list[Grievance] = []
    for idx in range(1, WARD12_CLUSTER_SIZE + 1):
        lang = ("hi", "awadhi", "hi", "en")[idx % 4]
        mode = (
            InputModeEnum.voice
            if idx % 7 == 0
            else (InputModeEnum.photo if idx % 11 == 0 else InputModeEnum.text)
        )
        created_ts = now - timedelta(hours=rng.randint(1, 24))
        g = Grievance(
            ticket_id=f"SANKET-2026-W12-{idx:03d}",
            raw_text_redacted=f"Lucknow वार्ड 12 का हैंडपंप 3 महीने से खराब है, गंदा पानी आ रहा है (#{idx}).",
            input_mode=mode,
            language=lang,
            domain="jansunwai_1076",
            department_id=jal.id,
            district_id=lko.id,
            category="Handpump Repair",
            subcategory="Broken Handpump",
            urgency_score=4,
            sla_days=2,
            transcription_confidence=0.89 if mode == InputModeEnum.voice else None,
            evidence_tags=["broken_handpump", "ward_12"] if mode == InputModeEnum.photo else None,
            tag_confidence=0.90 if mode == InputModeEnum.photo else None,
            status=GrievanceStatusEnum.auto_routed,
            created_at=created_ts,
            updated_at=created_ts,
        )
        session.add(g)
        cluster_grievances.append(g)

    # Also seed 34 Lucknow Waterlogging spike cases in last 36h
    pwd = dept_by_code["PWD_ROADS"]
    for idx in range(1, 35):
        created_ts = now - timedelta(hours=rng.randint(1, 36))
        g = Grievance(
            ticket_id=f"SANKET-2026-SPK-{idx:03d}",
            raw_text_redacted=f"Lucknow वार्ड 12 में भारी जलभराव और सड़क क्षति की शिकायत (#{idx}).",
            input_mode=InputModeEnum.text,
            language="hi",
            domain="jansunwai_1076",
            department_id=pwd.id,
            district_id=lko.id,
            category="Waterlogging",
            urgency_score=4,
            sla_days=3,
            status=GrievanceStatusEnum.auto_routed,
            created_at=created_ts,
            updated_at=created_ts,
        )
        session.add(g)

    # 4. Fill remaining up to TOTAL_DEMO_COMPLAINTS (1500 - 47 - 34 = 1419)
    remaining = TOTAL_DEMO_COMPLAINTS - WARD12_CLUSTER_SIZE - 34
    dept_codes = list(_CATEGORY_TEMPLATES.keys())
    general_grievances: list[tuple[Grievance, float]] = []

    for i in range(1, remaining + 1):
        dcode = dept_codes[i % len(dept_codes)]
        dept = dept_by_code[dcode]
        dist = weighted_districts[i % len(weighted_districts)]
        cat, lang, tmpl, urg, sla = _CATEGORY_TEMPLATES[dcode][i % 3]
        text_body = tmpl.format(dist=dist.name)

        roll = rng.random()
        if roll < 0.18:
            mode = InputModeEnum.voice
        elif roll < 0.28:
            mode = InputModeEnum.photo
        else:
            mode = InputModeEnum.text

        status_roll = rng.random()
        if status_roll < 0.62:
            st = GrievanceStatusEnum.auto_routed
            conf = round(rng.uniform(0.81, 0.96), 2)
        elif status_roll < 0.94:
            st = GrievanceStatusEnum.abstained
            conf = round(rng.uniform(0.45, 0.74), 2)
        else:
            st = GrievanceStatusEnum.overridden
            conf = round(rng.uniform(0.55, 0.76), 2)

        created_ts = now - timedelta(hours=rng.randint(2, 160))
        g = Grievance(
            ticket_id=f"SANKET-2026-{i:05d}",
            raw_text_redacted=text_body,
            input_mode=mode,
            language=lang,
            domain="jansunwai_1076",
            department_id=dept.id,
            district_id=dist.id,
            category=cat,
            urgency_score=urg,
            sla_days=sla,
            transcription_confidence=round(rng.uniform(0.65, 0.94), 2)
            if mode == InputModeEnum.voice
            else None,
            evidence_tags=["civic_issue", cat.lower().replace(" ", "_")]
            if mode == InputModeEnum.photo
            else None,
            tag_confidence=round(rng.uniform(0.62, 0.93), 2)
            if mode == InputModeEnum.photo
            else None,
            status=st,
            created_at=created_ts,
            updated_at=created_ts,
        )
        session.add(g)
        general_grievances.append((g, conf))

    session.flush()

    # 5. Create Master DuplicateCluster (47 members) + embeddings + confidences + audit_log
    master_g = cluster_grievances[0]
    master_cluster = DuplicateCluster(
        master_grievance_id=master_g.id,
        department_id=jal.id,
        district_id=lko.id,
        category="Handpump Repair",
        member_count=len(cluster_grievances),
        cluster_quality_score=0.9412,
    )
    session.add(master_cluster)
    session.flush()

    for cg in cluster_grievances:
        session.add(
            GrievanceEmbedding(
                grievance_id=cg.id,
                embedding=cluster_vec,
                model_name=embedder.model_name,
            )
        )
        session.add(
            DuplicateClusterMember(
                cluster_id=master_cluster.id,
                grievance_id=cg.id,
                similarity_score=0.96,
            )
        )
        session.add(
            GrievanceFieldConfidence(
                grievance_id=cg.id, field_name="department", confidence_value=0.94
            )
        )
        session.add(
            GrievanceFieldConfidence(
                grievance_id=cg.id, field_name="district", confidence_value=0.95
            )
        )
        session.add(
            AuditLog(
                grievance_id=cg.id,
                action="routed",
                actor="ai",
                model_version="gpt-4o-mini",
                confidence_at_action=0.94,
                reason="Routed to UP Jal Nigam (Lucknow) — merged into Ward 12 master cluster.",
            )
        )

    for g, conf in general_grievances:
        session.add(
            GrievanceFieldConfidence(
                grievance_id=g.id, field_name="department", confidence_value=conf
            )
        )
        session.add(
            GrievanceFieldConfidence(
                grievance_id=g.id, field_name="category", confidence_value=min(0.96, conf + 0.04)
            )
        )
        session.add(
            GrievanceFieldConfidence(
                grievance_id=g.id, field_name="district", confidence_value=0.90 if g.status == GrievanceStatusEnum.auto_routed else conf
            )
        )
        action = "routed" if g.status == GrievanceStatusEnum.auto_routed else "abstained"
        reason = (
            f"Routed to {dept_by_code['JAL_NIGAM'].name if g.department_id == jal.id else 'assigned department'} (conf={conf:.2f})"
            if action == "routed"
            else f"Abstained — overall confidence ({conf:.2f}) below threshold 0.78; queued for officer review."
        )
        session.add(
            AuditLog(
                grievance_id=g.id,
                action=action,
                actor="ai",
                model_version="gpt-4o-mini",
                confidence_at_action=conf,
                reason=reason,
            )
        )
        if g.status == GrievanceStatusEnum.overridden:
            session.add(
                AuditLog(
                    grievance_id=g.id,
                    action="overridden",
                    actor="officer_lucknow_01",
                    confidence_at_action=None,
                    reason="Wrong Department: Reassigned after manual officer review.",
                )
            )

    # 6. Populate rolling 24h AI telemetry traces for live Cost Meter
    canonical_cost = compute_call_cost_inr("canonicalise", "gpt-4o-mini", 620, 190)
    for idx in range(300):
        session.add(
            AICallTrace(
                grievance_id=general_grievances[idx][0].id,
                call_type="canonicalise",
                model_version="gpt-4o-mini",
                input_tokens=620,
                output_tokens=190,
                latency_ms=float(rng.randint(380, 1150)),
                cost_inr=canonical_cost,
                success=True,
                created_at=now - timedelta(hours=rng.randint(0, 20)),
            )
        )

    session.commit()

    # 7. Load 150 gold cases & compute baseline + scorecard EvalRun
    load_gold_cases_from_jsonl(session)
    eval_res = run_evaluation_harness(session, llm_client=_DemoSeedEvalLLM())

    total_g = session.query(Grievance).count()
    return {
        "grievances": total_g,
        "ward12_cluster_members": master_cluster.member_count,
        "gold_cases": eval_res.gold_set_size,
        "eval_run_id": eval_res.id,
    }


def main() -> None:
    session_factory = get_session_factory()
    with session_factory() as session:
        summary = reset_and_seed_demo(session)
    print(f"Demo seed complete: {summary}")


if __name__ == "__main__":
    main()
