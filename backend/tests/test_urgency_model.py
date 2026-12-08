from app.services.urgency_model import SCORING_PATH, safety_signals, score_urgency_and_sla


def test_critical_safety_scores_5_and_1_day_sla():
    pred = score_urgency_and_sla(
        "Live wire sparking near school gate, electrocution danger.",
        department_code="UPPCL_POWER",
        category="Power Hazard",
        default_sla_days=1,
    )
    assert pred.urgency_score == 5
    assert pred.sla_days == 1
    assert pred.scoring_path == SCORING_PATH == "rule_based_v2"
    assert pred.safety_signals == []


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


def test_safety_signals_trigger_urgency_5_across_scripts_and_skip_admin_claims():
    for text in (
        "Padosi jaan se maarne ki dhamki de raha hai aur maar peet karta hai",
        "ससुराल वाले दहेज के लिए मारपीट कर रहे हैं",
        "Several villagers are trapped in baadh water and need rescue",
    ):
        sigs = safety_signals(text)
        assert sigs, text
        pred = score_urgency_and_sla(text, department_code="POLICE_UP", default_sla_days=2)
        assert pred.urgency_score == 5
        assert pred.sla_days == 1
        assert pred.safety_signals

    # Administrative pension / certificate / relief claims must not falsely warn 112.
    for benign in (
        "Pati ki maut ke baad vidhwa pension ke liye do saal se chakkar laga rahi hoon",
        "Father's death certificate not issued by tehsil yet",
        "Flood relief compensation muavza not paid to farmers",
        "Please repair the well pump before summer",
        "The knife shop next door is blocking the pavement",
        "The electricity cable on the pole needs replacement next month",
    ):
        assert safety_signals(benign) == [], benign


def test_word_boundaries_and_stems():
    # "aag" (fire) must not match inside "aage" (ahead)
    assert score_urgency_and_sla("Aage kya hoga meri shikayat ka?").urgency_score == 1
    # Stem matching: "electrocut*" matches "electrocuted"
    pred = score_urgency_and_sla("A cow got electrocuted by a fallen wire.")
    assert pred.urgency_score == 5 and pred.sla_days == 1
    # POLICE_UP fallback prior when no keywords match
    pol = score_urgency_and_sla("Complaint regarding station register copy.", department_code="POLICE_UP", default_sla_days=2)
    assert pol.urgency_score == 4 and pol.sla_days == 2
