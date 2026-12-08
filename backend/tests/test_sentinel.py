"""Unit tests for the offline Sentinel model, district gazetteer and calibration maths.

These tests need scikit-learn but no database.
"""

from pathlib import Path

import pytest

from app.services.domain_loader import DOMAINS_DIR, parse_and_validate_domain_yaml
from app.services.eval_harness import calibration_report, coverage_at_precision, risk_coverage_curve
from app.services.geo_gazetteer import (
    CONF_AMBIGUOUS,
    CONF_EXPLICIT,
    CONF_VIA_BLOCK,
    detect_district,
    display_name,
    known_districts,
)
from app.services.sentinel import (
    SENTINEL_VERSION,
    analyse,
    content_tokens,
    sentinel_for_domain,
    specs_from_domain,
)
from app.services.text_norm import consonant_skeleton, normalise_text, phonetic_key, tokenize

DISTRICTS = known_districts()


@pytest.fixture(scope="module")
def jansunwai():
    text = (Path(DOMAINS_DIR) / "jansunwai_1076.yaml").read_text(encoding="utf-8")
    return parse_and_validate_domain_yaml(text)


@pytest.fixture(scope="module")
def model(jansunwai):
    return sentinel_for_domain(jansunwai)


# ----------------------------------------------------------------- text handling
def test_devanagari_words_are_not_shredded():
    """Python's \\w misses matras; our tokenizer must keep Hindi words whole."""
    tokens = content_tokens("पीने का पानी नहीं आ रहा")
    assert "पानी" in tokens
    assert "पीने" in tokens
    assert "का" not in tokens  # stop word


def test_department_neutral_words_are_dropped_in_both_scripts():
    """Negations and generic office words appear in every department's complaints."""
    for text in ("paani nahi aa raha", "पानी नहीं आ रहा", "sarkari adhikari", "सरकारी अधिकारी"):
        tokens = content_tokens(text)
        assert not {"nahi", "नहीं", "sarkari", "सरकारी", "adhikari", "अधिकारी"} & set(tokens)


@pytest.mark.parametrize(
    "devanagari, latin",
    [("खतौनी", "khatauni"), ("बिजली", "bijli"), ("पानी", "paani"), ("सड़क", "sadak"),
     ("लेखपाल", "lekhpal"), ("राशन", "rashan"), ("गड्ढा", "gaddha"), ("दवाई", "dawai")],
)
def test_script_bridge_maps_both_spellings_to_one_key(devanagari, latin):
    assert phonetic_key(tokenize(devanagari)[0]) == phonetic_key(latin)


@pytest.mark.parametrize(
    "devanagari, latin",
    [("ट्रांसफार्मर", "transformer"), ("हैंडपंप", "handpump"), ("डॉक्टर", "doctor")],
)
def test_consonant_skeleton_bridges_loanwords(devanagari, latin):
    assert consonant_skeleton(phonetic_key(tokenize(devanagari)[0])) == consonant_skeleton(
        phonetic_key(latin)
    )


def test_word_seen_in_one_script_is_recognised_in_the_other(model):
    """Training has "खतौनी" only in Devanagari; Hinglish "khatauni" must still read as revenue."""
    pred = model.predict("khatauni mein naam galat chadha hai")
    assert pred.department == "REVENUE_DM"


def test_cross_validated_accuracy_floor(model):
    """Guards the YAML examples: a careless edit that degrades Sentinel fails here."""
    card = model.card()
    assert card["cv_department_accuracy"] >= 0.80
    assert card["train_examples"] >= 150


def test_normalisation_folds_nukta_and_chandrabindu():
    assert normalise_text("ज़िला") == normalise_text("जिला")
    assert normalise_text("बदायूँ") == normalise_text("बदायूं")
    assert "[NAME_REDACTED]" not in normalise_text("Mera naam [NAME_REDACTED] hai")


def test_concepts_bridge_scripts():
    latin = {f for f in analyse("handpump kharab hai") if f.startswith("k:")}
    hindi = {f for f in analyse("चापाकल खराब है") if f.startswith("k:")}
    assert "k:concept_handpump" in latin and "k:concept_handpump" in hindi


# ----------------------------------------------------------------- gazetteer
def test_gazetteer_latin_and_devanagari():
    assert detect_district("Lucknow ke ward 12 mein", DISTRICTS).district == "Lucknow"
    m = detect_district("लखनऊ में पानी नहीं", DISTRICTS)
    assert m.district == "Lucknow" and m.confidence == CONF_EXPLICIT and m.via == "district"


def test_gazetteer_renamed_districts_and_longest_match():
    assert detect_district("Prayagraj mein sadak kharab", DISTRICTS).district == "Allahabad"
    assert detect_district("अयोध्या में बिजली नहीं", DISTRICTS).district == "Faizabad"
    assert detect_district("Kanpur Dehat ke gaon mein", DISTRICTS).district == "Kanpur Dehat"
    assert detect_district("Rae Bareli ke hospital mein", DISTRICTS).district == "Rae Bareli"


def test_gazetteer_common_words_need_context():
    # "basti" = neighbourhood in everyday Hinglish; only counts next to a district cue.
    assert detect_district("hamari basti mein naali band hai", DISTRICTS).district is None
    assert detect_district("Basti jila ke gaon mein naali band hai", DISTRICTS).district == "Basti"
    assert detect_district("Basti tehsil mein praman patra pending hai", DISTRICTS).district == "Basti"
    assert detect_district("Banda block mein sadak kharab hai", ["Banda"]).district == "Banda"
    assert detect_district("ek banda sadak rok raha hai", ["Banda"]).district is None


def test_lgd_localities_infer_district_without_inventing_block_records():
    from app.services.geo_gazetteer import known_districts

    names = known_districts()
    for text, district in (
        ("tehsil Mohanlalganj mein aavedan pending hai", "Lucknow"),
        ("मोहनलालगंज तहसील में प्रमाणपत्र नहीं मिला", "Lucknow"),
        ("Saltaua block mein handpump kharab hai", "Basti"),
        ("block Saltaua Gopal Pur mein paani nahi hai", "Basti"),
    ):
        found = detect_district(text, names)
        assert (found.district, found.via, found.block) == (district, "locality", None)
    assert detect_district("sadar tehsil mein aavedan pending hai", names).district is None
    ambiguous = detect_district("Mohanlalganj tehsil aur Saltaua block", names)
    assert ambiguous.via == "ambiguous" and ambiguous.candidates == ("Basti", "Lucknow")


def test_gazetteer_matches_devanagari_block_names_stored_in_latin():
    """Blocks exist in Latin only; the phonetic key bridges "चिनहट" to "Chinhat"."""
    blocks = {"Chinhat": "Lucknow", "Sarojini Nagar": "Lucknow"}
    m = detect_district("गाँव में ट्रांसफार्मर फुंक गइल बा, चिनहट ब्लॉक", DISTRICTS, blocks)
    assert (m.district, m.block, m.via, m.confidence) == ("Lucknow", "Chinhat", "block", CONF_VIA_BLOCK)
    assert detect_district("सरोजिनी नगर में पानी नहीं", DISTRICTS, blocks).block == "Sarojini Nagar"
    # The phonetic pass must not invent places in ordinary text.
    assert detect_district("sadak tooti hai, gaon ke paas nala hai", DISTRICTS, blocks).district is None


def test_display_name_uses_current_official_names():
    m = detect_district("Ayodhya mein sadak tooti", DISTRICTS)
    assert m.district == "Faizabad" and m.as_dict()["display_name"] == "Ayodhya"
    assert display_name("Allahabad") == "Prayagraj"
    assert display_name("Lucknow") == "Lucknow" and display_name(None) is None


def test_gazetteer_ambiguity_and_blocks():
    m = detect_district("Lucknow se Varanasi tak sadak kharab", DISTRICTS)
    assert m.via == "ambiguous" and m.confidence == CONF_AMBIGUOUS
    assert set(m.candidates) == {"Lucknow", "Varanasi"}

    blocks = {"Chinhat": "Lucknow", "Kurebhar": "Sultanpur"}
    m = detect_district("Chinhat mein handpump kharab", DISTRICTS, blocks)
    assert m.district == "Lucknow" and m.via == "block" and m.confidence == CONF_VIA_BLOCK
    m = detect_district("Sultanpur ke Kurebhar mein sadak", DISTRICTS, blocks)
    assert m.district == "Sultanpur" and m.block == "Kurebhar" and m.confidence == CONF_EXPLICIT

    assert detect_district("kuch samasya hai", DISTRICTS).confidence == 0.0


# ----------------------------------------------------------------- domain YAML
def test_examples_must_reference_known_categories():
    bad = """
domain_name: test_domain
display_name: Test
abstention_threshold: 0.8
departments:
  - code: WATER
    name: Water
    categories: ["Supply"]
    examples:
      Not A Category: ["some text"]
"""
    with pytest.raises(ValueError):
        parse_and_validate_domain_yaml(bad)


def test_both_shipped_domains_have_examples_for_every_department():
    for path in Path(DOMAINS_DIR).glob("*.yaml"):
        parsed = parse_and_validate_domain_yaml(path.read_text(encoding="utf-8"))
        for spec in specs_from_domain(parsed):
            assert len(spec.examples) >= 3, f"{parsed.domain_name}/{spec.code} needs examples"


# ----------------------------------------------------------------- model
def test_model_card_is_complete(model):
    card = model.card()
    assert card["model_version"] == SENTINEL_VERSION
    assert card["departments"] == 10
    assert card["train_examples"] >= 60
    assert card["temperature"] > 0
    assert card["cv_department_accuracy"] is not None


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Gali ka handpump do hafte se kharab pada hai", "JAL_NIGAM"),
        ("सड़क पर बहुत बड़े गड्ढे हैं", "PWD_ROADS"),
        ("Bijli ka taar toot kar gir gaya hai, current aa raha hai", "UPPCL_POWER"),
        ("PHC mein doctor nahi aate aur dawai nahi milti", "HEALTH_CMO"),
        ("School mein teacher roz absent rehte hain", "EDUCATION_BSA"),
        ("Lekhpal khatauni mein naam sahi nahi kar raha", "REVENUE_DM"),
        ("Thane mein daroga chori ki FIR likhne se mana kar rahe hain", "POLICE_UP"),
        ("Vridhavastha pension aath mahine se bank khate mein nahi aayi", "SOCIAL_WELFARE"),
        ("Nagar nigam ki kooda gaadi mohalle se kachra uthane nahi aayi", "NAGAR_NIGAM"),
        ("Gram panchayat mein manrega mazdoori aur pm awas kist ruki hai", "RURAL_DEV"),
    ],
)
def test_model_routes_clear_complaints(model, text, expected):
    pred = model.predict(text)
    assert pred.informative
    assert pred.department == expected
    assert pred.top_k(1) == [expected]


def test_probabilities_are_a_distribution(model):
    pred = model.predict("handpump kharab hai")
    total = sum(p for _, p in pred.ranking)
    assert abs(total - 1.0) < 1e-3
    assert [p for _, p in pred.ranking] == sorted((p for _, p in pred.ranking), reverse=True)
    assert 0.0 <= pred.category_confidence <= 1.0
    assert pred.probability_of("JAL_NIGAM") == pred.department_confidence


def test_no_signal_means_no_department(model):
    pred = model.predict("asdf qwerty zxcv")
    assert pred.informative is False
    assert pred.department is None
    assert pred.department_confidence == 0.0


def test_evidence_names_the_words_that_mattered(model):
    pred = model.predict("Mohalle ka handpump kharab hai aur paani nahi aa raha")
    supporting = [e.token for e in pred.evidence if e.weight > 0]
    assert "handpump" in supporting
    assert all(e.token not in {"ka", "hai", "aur"} for e in pred.evidence)


def test_redaction_placeholders_carry_no_signal(model):
    with_pii = model.predict("[NAME_REDACTED] [PHONE_REDACTED] transformer jal gaya")
    without = model.predict("transformer jal gaya")
    assert with_pii.ranking == without.ranking


def test_tourism_domain_trains_without_code_changes():
    text = (Path(DOMAINS_DIR) / "up_tourism.yaml").read_text(encoding="utf-8")
    tourism = sentinel_for_domain(parse_and_validate_domain_yaml(text))
    assert tourism.predict("Parking wale ne bina raseed 300 rupaye le liye").department == "TRANSPORT_ACCESS"


# ----------------------------------------------------------------- calibration maths
def test_calibration_report_perfect_and_overconfident():
    perfect = [(0.8, True)] * 8 + [(0.8, False)] * 2
    assert calibration_report(perfect)["ece"] == pytest.approx(0.0, abs=1e-9)

    overconfident = [(0.95, True)] * 5 + [(0.95, False)] * 5
    report = calibration_report(overconfident)
    assert report["ece"] == pytest.approx(0.45, abs=1e-6)
    assert report["bins"][0]["count"] == 10

    assert calibration_report([])["ece"] is None


def test_risk_coverage_and_coverage_at_precision():
    scored = [(0.9, True)] * 6 + [(0.6, True)] * 2 + [(0.55, False)] * 2
    curve = {p["tau"]: p for p in risk_coverage_curve(scored)}
    assert curve[0.0]["coverage"] == 1.0 and curve[0.0]["precision"] == 0.8
    assert curve[0.85]["coverage"] == 0.6 and curve[0.85]["precision"] == 1.0
    assert coverage_at_precision(scored, n_total=10) == 0.8  # tau=0.56 keeps the 8 correct ones
