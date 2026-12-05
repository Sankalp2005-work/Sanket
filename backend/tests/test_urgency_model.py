from app.services.urgency_model import score_urgency_and_sla


def test_critical_safety_scores_5_and_1_day_sla():
    pred = score_urgency_and_sla(
        "Live wire sparking near school gate, electrocution danger.",
        department_code="UPPCL_POWER",
        category="Power Hazard",
        default_sla_days=1,
    )
    assert pred.urgency_score == 5
    assert pred.sla_days == 1
    assert pred.scoring_path == "rule_based_v1"


def test_high_chronic_water_outage_scores_4():
    pred = score_urgency_and_sla(
        "वार्ड 12 का हैंडपंप 3 महीने से खराब है, गंदा पानी आ रहा है।",
        department_code="JAL_NIGAM",
        category="Water Supply",
        default_sla_days=3,
    )
    assert pred.urgency_score == 4
    assert 1 <= pred.sla_days <= 3


def test_medium_road_damage_scores_3():
    pred = score_urgency_and_sla(
        "Sultanpur mein sadak mein bada gaddha hai.",
        department_code="PWD_ROADS",
        category="Road Repair",
        default_sla_days=5,
    )
    assert pred.urgency_score == 3
    assert 1 <= pred.sla_days <= 5


def test_low_routine_request_scores_1_or_2():
    pred = score_urgency_and_sla(
        "Request for duplicate copy of old land record.",
        department_code="REVENUE_DM",
        category="General Query",
        default_sla_days=7,
    )
    assert pred.urgency_score in {1, 2}
    assert pred.sla_days >= 5
