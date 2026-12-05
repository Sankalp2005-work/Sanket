from app.services.baseline_router import baseline_keyword_route


def test_baseline_router_matches_obvious_keywords_and_never_abstains():
    r_water = baseline_keyword_route("Ward 12 ka handpump kharab hai, paani nahi aa raha.")
    assert r_water.predicted_department == "JAL_NIGAM"
    assert len(r_water.top3_departments) == 3

    r_power = baseline_keyword_route("Transformer jal gaya hai, bijli outage hai.")
    assert r_power.predicted_department == "UPPCL_POWER"

    r_road = baseline_keyword_route("Sadak mein bada gaddha hai, road repair needed.")
    assert r_road.predicted_department == "PWD_ROADS"

    # Unknown / ambiguous text still produces a guess (no abstention)
    r_unknown = baseline_keyword_route("Kuch samasya hai kripya dekhen.")
    assert r_unknown.predicted_department in {
        "JAL_NIGAM",
        "PWD_ROADS",
        "UPPCL_POWER",
        "HEALTH_CMO",
        "EDUCATION_BSA",
        "REVENUE_DM",
    }
    assert r_unknown.matched_hits == 0
