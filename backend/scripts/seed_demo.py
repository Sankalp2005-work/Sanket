"""One-command idempotent demo seed script for SANKET (Phase 18).

Resets application tables cleanly, seeds:
- 10 departments (jansunwai_1076), 75 UP districts, 12 blocks
- 2 validated domain configs (jansunwai_1076 active, up_tourism inactive)
- 1,500 synthetic grievances across 10 depts x 75 districts x text/voice/photo
  including a 47-complaint Ward 12 broken handpump duplicate cluster & 48h spike
- 150-case stratified gold evaluation set + baseline/scorecard run
- Rolling 24h AI telemetry traces for the live Cost Meter

Zero real citizen PII exists anywhere in this seed dataset.
"""

import argparse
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
    GrievanceResolution,
    GrievanceStatusEnum,
    InputModeEnum,
)
from app.services.domain_loader import (
    DOMAINS_DIR,
    activate_domain_config,
    seed_default_domain_configs,
)
from app.services.embedder import get_embedder, used_model_name
from app.services.eval_harness import load_gold_cases_from_jsonl, run_evaluation_harness
from app.services.llm_client import LLMCallError
from app.services.resolution_integrity import assess_resolution
from app.services.sentinel import sentinel_for_domain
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
    "POLICE_UP": [
        ("FIR Not Registered", "hi", "{dist} थाने में चोरी की रिपोर्ट दर्ज नहीं की जा रही, हफ्ते भर से चक्कर लगा रहा हूँ।", 4, 2),
        ("Theft & Crime", "awadhi", "{dist} मोहल्ले मा रोज रात के बाइक चोरी होत बा, पुलिस गश्त नाही होत।", 4, 2),
        ("Police Misconduct", "en", "Police station refused to register theft complaint in {dist} without bribe.", 4, 2),
    ],
    "SOCIAL_WELFARE": [
        ("Old Age Pension", "hi", "{dist} में वृद्धावस्था पेंशन आठ महीने से खाते में नहीं आई है।", 2, 10),
        ("Widow Pension", "bhojpuri", "{dist} में निराश्रित महिला पेंशन की किस्त तीन तिमाही से नइखे आइल।", 2, 10),
        ("Scholarship", "en", "Post-matric SC scholarship fee reimbursement pending in {dist}.", 2, 10),
    ],
    "NAGAR_NIGAM": [
        ("Garbage Collection", "hi", "{dist} नगर निगम की कूड़ा गाड़ी दस दिन से कचरा उठाने नहीं आई है।", 3, 3),
        ("Street Cleaning", "awadhi", "{dist} वार्ड मा सफाई कर्मचारी झाड़ू लगावे नाही आवत बाड़न।", 2, 3),
        ("Public Toilets", "en", "Municipal public toilet near {dist} bus stand is locked and uncleaned.", 2, 3),
    ],
    "RURAL_DEV": [
        ("PM Awas Yojana", "hi", "{dist} ग्राम पंचायत में प्रधानमंत्री आवास की दूसरी किस्त महीनों से रुकी है।", 2, 10),
        ("MGNREGA Wages", "bhojpuri", "{dist} में मनरेगा मजदूरी तीन महीने से खाते में नइखे आइल।", 2, 10),
        ("Gram Panchayat Works", "en", "Gram panchayat kharanja road payment released without work in {dist}.", 2, 10),
    ],
}


class _OfflineSeedLLM:
    """LLM stand-in for seed time: always unreachable, so the scorecard is honest.

    The seeded scorecard therefore measures the real offline Sentinel engine on the
    held-out gold set (no network, no API key, no hand-written answers). Click
    "Re-run Evaluation" on /eval with LLM_API_KEY configured to measure the LLM +
    dual-key pipeline instead.
    """

    model_version = "offline-seed (LLM not called)"

    def complete(self, messages: list[dict[str, str]]) -> str:
        raise LLMCallError("Seed-time evaluation runs offline; LLM intentionally not called")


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


# Officer replies for the resolution loop. {date}, {n}, {w} are filled per ticket.
_SPECIFIC_REPLIES: dict[str, tuple[str, ...]] = {
    "JAL_NIGAM": (
        "JE Jal Nigam ne {date} ko sthal nirikshan kiya, handpump ka cylinder aur {n} pipe badal kar chalu kar diya gaya. Photo sanlagn.",
        "दिनांक {date} को अवर अभियंता द्वारा पाइपलाइन लीकेज की मरम्मत कराई गई, {n} मीटर नई पाइप डाली गई, जलापूर्ति बहाल।",
        "Water sample tested on {date}; chlorination done in ward {w} and {n} tankers supplied until the line repair.",
    ),
    "PWD_ROADS": (
        "Pothole patch work completed on {date} over {n} metres of road by the PWD gang; JE inspected. Photo attached.",
        "दिनांक {date} को सड़क के {n} गड्ढे गिट्टी और तारकोल से भरवा दिए गए, सहायक अभियंता ने निरीक्षण किया।",
    ),
    "UPPCL_POWER": (
        "Lineman ne {date} ko jala hua transformer badal kar {n}5 KVA naya transformer lagaya, bijli supply chalu.",
        "दिनांक {date} को लाइनमैन द्वारा ढीले तार कसे गए और {n} नए खंभे लगाए गए। फोटो संलग्न।",
        "Electricity bill revised on {date} after a fresh meter reading; excess of Rs {n}40 adjusted. Receipt no {n}{w}.",
    ),
    "HEALTH_CMO": (
        "MOIC ne {date} ko PHC ka nirikshan kiya; doctor roster lagaya gaya aur {n} dawaiyon ka stock uplabdh karaya gaya.",
        "दिनांक {date} को वार्ड {w} में फॉगिंग और लार्वा रोधी छिड़काव कराया गया, {n} संदिग्ध मरीजों की जांच की गई।",
    ),
    "EDUCATION_BSA": (
        "BEO ne {date} ko vidyalaya ka nirikshan kiya; anupasthit shikshak ka {n} din ka vetan roka gaya aur roster lagaya gaya.",
        "दिनांक {date} को विद्यालय की छत की मरम्मत कराई गई और {n} नए शौचालय चालू किए गए। फोटो संलग्न।",
    ),
    "REVENUE_DM": (
        "Lekhpal ne {date} ko sthal par paimaish ki; {n} bigha sarkari bhoomi se atikraman hataya gaya, report tehsil ko bheji.",
        "दिनांक {date} को तहसीलदार के आदेश से खतौनी में नाम संशोधित कर दर्ज किया गया, आदेश संख्या {n}{w}।",
    ),
    "POLICE_UP": (
        "Thana prabhari ne {date} ko FIR sankhya {n}{w}/2026 darj ki aur beat constable ki gasht badhayi gayi.",
        "दिनांक {date} को थाने में प्रकरण पंजीकृत कर उपनिरीक्षक द्वारा विवेचना प्रारंभ की गई, रसीद संख्या {n}{w}।",
    ),
    "SOCIAL_WELFARE": (
        "Social welfare officer verified Aadhaar seeding on {date}; pending {n} months pension arrears released to bank account.",
        "दिनांक {date} को समाज कल्याण अधिकारी द्वारा सत्यापन पूर्ण कर {n} किस्त की धनराशि खाते में अंतरित की गई।",
    ),
    "NAGAR_NIGAM": (
        "Nagar Nigam sanitary inspector deployed {n} safai workers and tipper vehicle in ward {w} on {date}; garbage cleared. Photo attached.",
        "दिनांक {date} को नगर निगम की टीम द्वारा वार्ड {w} से कचरा उठवाकर स्वच्छता निरीक्षक द्वारा निरीक्षण किया गया।",
    ),
    "RURAL_DEV": (
        "BDO inspected gram panchayat on {date}; {n} days MGNREGA wage muster roll cleared and payment credited.",
        "दिनांक {date} को खंड विकास अधिकारी द्वारा पीएम आवास की जियो-टैगिंग पूर्ण कराकर दूसरी किस्त जारी की गई।",
    ),
}
# The stock replies that make "98% disposed" meaningless; SANKET's integrity check flags them.
_STOCK_REPLIES = (
    "शिकायत का निस्तारण कर दिया गया है।",
    "आवश्यक कार्यवाही कर दी गई है।",
    "Necessary action taken. Complaint disposed of.",
    "Prakaran nistarit kar diya gaya hai.",
    "Jaanch karke jald hi karyavahi ki jayegi.",
)
# Share of replies that are stock phrases, per department (illustrative demo data).
_STOCK_RATE = {
    "JAL_NIGAM": 0.15, "PWD_ROADS": 0.25, "UPPCL_POWER": 0.15,
    "HEALTH_CMO": 0.20, "EDUCATION_BSA": 0.40, "REVENUE_DM": 0.50,
    "POLICE_UP": 0.35, "SOCIAL_WELFARE": 0.30, "NAGAR_NIGAM": 0.25, "RURAL_DEV": 0.40,
}


def _seed_resolutions(session: Session, general_grievances, dept_by_code, rng: random.Random) -> int:
    """Resolve ~22% of older assigned tickets, grade every reply with the real checker, and
    record citizen verdicts. Stock replies are reopened far more often, as on the ground."""
    from app.services.domain_loader import get_domain_runtime_by_name

    runtime = get_domain_runtime_by_name(session, "jansunwai_1076")
    sentinel = sentinel_for_domain(runtime) if runtime is not None else None
    names = {d.code: d.name for d in runtime.departments} if runtime is not None else {}
    code_of = {d.id: code for code, d in dept_by_code.items()}
    prior: list[str] = []
    count = 0
    for g, _conf in general_grievances:
        if g.status not in (GrievanceStatusEnum.auto_routed, GrievanceStatusEnum.overridden):
            continue
        if rng.random() > 0.22:
            continue
        code = code_of.get(g.department_id)
        if code not in _SPECIFIC_REPLIES:
            continue
        stock = rng.random() < _STOCK_RATE.get(code, 0.2)
        if stock:
            note = rng.choice(_STOCK_REPLIES)
        else:
            note = rng.choice(_SPECIFIC_REPLIES[code]).format(
                date=f"{rng.randint(1, 6):02d}/12/2026", n=rng.randint(2, 9), w=rng.randint(1, 40)
            )
        report = assess_resolution(note, g.raw_text_redacted, code, sentinel, prior[-300:], names)
        prior.append(note)
        res = GrievanceResolution(
            grievance_id=g.id,
            officer_id=f"officer_{code.lower()}_{rng.randint(1, 9):02d}",
            note_redacted=note,
            integrity_score=report.score,
            integrity_verdict=report.verdict,
            integrity_flags=[f.as_dict() for f in report.flags],
            integrity_version=report.version,
            flags_acknowledged=bool(report.flags),
        )
        session.add(res)
        session.add(
            AuditLog(
                grievance_id=g.id,
                action="resolved",
                actor=res.officer_id,
                model_version=report.version,
                confidence_at_action=round(report.score / 100.0, 2),
                reason=f"Resolution reported, integrity {report.score}/100 ({report.verdict}). "
                f"Awaiting citizen confirmation. Reply: {note}",
            )
        )
        verdict_roll = rng.random()
        confirm_p, reopen_p = (0.25, 0.50) if report.verdict != "specific" else (0.70, 0.08)
        if verdict_roll < confirm_p:
            res.citizen_satisfied, g.status = True, GrievanceStatusEnum.closed
            session.add(AuditLog(grievance_id=g.id, action="closed", actor="citizen",
                                 reason="Citizen confirmed the problem is resolved."))
        elif verdict_roll < confirm_p + reopen_p:
            reason = rng.choice(["no_site_visit", "not_resolved", "partially_resolved"])
            res.citizen_satisfied, res.feedback_reason = False, reason
            g.status = GrievanceStatusEnum.reopened
            session.add(AuditLog(grievance_id=g.id, action="reopened", actor="citizen",
                                 reason=f"Citizen says not resolved: {reason.replace('_', ' ')}."))
        else:
            g.status = GrievanceStatusEnum.resolved
        if res.citizen_satisfied is not None:
            res.feedback_at = datetime.now(timezone.utc)
        count += 1
    session.flush()
    return count


def reset_and_seed_demo(session: Session) -> dict[str, int]:
    """Reset application tables and populate a deterministic 1,500-complaint demo state."""
    session.execute(
        text(
            "TRUNCATE TABLE otp_challenges, citizen_contacts, grievance_resolutions, ai_call_traces, eval_runs, eval_gold_cases, "
            "duplicate_cluster_members, duplicate_clusters, grievance_embeddings, "
            "grievance_field_confidence, audit_log, grievances RESTART IDENTITY CASCADE;"
        )
    )
    session.commit()
    return _seed_demo(session)


def _seed_demo(session: Session) -> dict[str, int]:
    rng = random.Random(20261205)
    now = datetime.now(timezone.utc)

    # 2. Reference data, all 75 UP districts & domain configs (ensure jansunwai_1076 is active)
    seed_reference_data(session)
    ensure_all_75_up_districts(session)
    seed_reference_data(session)
    seed_default_domain_configs(session)
    # A demo reset re-syncs stored adapters with config/domains/*.yaml (e.g. new Sentinel examples).
    for cfg in session.query(DomainConfig).all():
        disk_yaml = DOMAINS_DIR / f"{cfg.domain_name}.yaml"
        if disk_yaml.exists():
            cfg.yaml_content = disk_yaml.read_text(encoding="utf-8")
    session.commit()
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
        "Allahabad": 7,  # GeoJSON/DB name; shown as Prayagraj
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
    # The configured embedder (hosted BGE-M3 when set), so live filings can join this cluster.
    embedder = get_embedder()
    cluster_vec = np.asarray(
        embedder.embed("Ward 12 handpump broken and dirty water in Lucknow for 3 months."),
        dtype=np.float32,
    ).tolist()
    cluster_model = used_model_name(embedder)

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
    # The deduplicator elects the earliest-filed member as master; match it, or the first live
    # duplicate would start a second Ward 12 cluster and leave this one without members.
    master_g = min(cluster_grievances, key=lambda c: (c.created_at, c.id))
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
                model_name=cluster_model,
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

    # 5b. Close the loop on older tickets: officer replies, integrity check, citizen verdicts
    n_resolutions = _seed_resolutions(session, general_grievances, dept_by_code, rng)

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
    eval_res = run_evaluation_harness(session, llm_client=_OfflineSeedLLM())

    total_g = session.query(Grievance).count()
    return {
        "grievances": total_g,
        "ward12_cluster_members": master_cluster.member_count,
        "gold_cases": eval_res.gold_set_size,
        "eval_run_id": eval_res.id,
        "resolutions": n_resolutions,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Load the synthetic SANKET demo dataset.")
    parser.add_argument("--if-empty", action="store_true", help="Seed only an empty grievance table without resetting it.")
    args = parser.parse_args()
    session_factory = get_session_factory()
    if args.if_empty:
        # Hold the table lock through the outer transaction, even when the seed calls commit.
        # This serializes first-time seeds and keeps intake writes outside the initialization.
        engine = session_factory.kw["bind"]
        with engine.begin() as connection, session_factory(bind=connection, join_transaction_mode="rollback_only") as session:
            connection.execute(text("LOCK TABLE grievances IN SHARE ROW EXCLUSIVE MODE"))
            if session.query(Grievance.id).first() is not None:
                print("Demo seed skipped: complaints already exist.")
                return
            summary = _seed_demo(session)
    else:
        with session_factory() as session:
            summary = reset_and_seed_demo(session)
    print(f"Demo seed complete: {summary}")


if __name__ == "__main__":
    main()
