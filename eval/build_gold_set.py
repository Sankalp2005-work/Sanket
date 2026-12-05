"""Generate the stratified 150-case synthetic gold evaluation set (eval/gold_set.jsonl).

Composition per 03_eval_plan.md:
- 6 seeded departments x 5 seeded districts x 5 cases = 150 cases
- Languages: hi, awadhi, bhojpuri, en
- 50 explicit edge cases (dialect_extreme, multi_department, ambiguous_urgency, duplicate_stress, short_input)
- All records explicitly marked is_synthetic=True (zero real citizen PII).
"""

import json
from pathlib import Path

DEPARTMENTS = [
    "JAL_NIGAM",
    "PWD_ROADS",
    "UPPCL_POWER",
    "HEALTH_CMO",
    "EDUCATION_BSA",
    "REVENUE_DM",
]

DISTRICTS = ["Lucknow", "Varanasi", "Sultanpur", "Gorakhpur", "Chitrakoot"]

TEMPLATES: dict[str, list[tuple[str, str, int, bool, str | None]]] = {
    "JAL_NIGAM": [
        ("hi", "{dist} के वार्ड 12 में सरकारी हैंडपंप 3 महीने से खराब है, लोग गंदा पानी पीने को मजबूर हैं।", 4, False, None),
        ("awadhi", "भैया हमार {dist} के वार्ड 12 मा नल बिगड़ बा, 2 महीने से पीने का पानी नाही मिलत बा।", 4, True, "dialect_extreme"),
        ("bhojpuri", "हमार {dist} के वार्ड 12 में चापाकल टूट गइल बा, गंदा पानी आ रहल बा।", 4, False, None),
        ("en", "Drinking water handpump broken in {dist} Ward 12 causing dirty water issue.", 4, False, None),
        ("hi", "{dist} में पानी की टंकी की सफाई और नल मरम्मत करानी है।", 2, False, None),
    ],
    "PWD_ROADS": [
        ("hi", "{dist} के मुख्य मार्ग पर गहरे गड्ढे हो गए हैं, सड़क पूरी तरह क्षतिग्रस्त है।", 3, False, None),
        ("awadhi", "हमार {dist} मा सड़क टूट गवा बा, बरसात मा जलभराव हो जात बा।", 3, True, "dialect_extreme"),
        ("bhojpuri", "{dist} के मेन रोड पर गड्ढा भर गइल बा, गाडी निकलत नाही बा।", 3, False, None),
        ("en", "Bridge culvert damaged in {dist}, urgent road repair needed before collapse.", 5, True, "ambiguous_urgency"),
        ("hi", "{dist} में सड़क निर्माण कार्य अधूरा पड़ा है और पुलिया टूटी है।", 3, False, None),
    ],
    "UPPCL_POWER": [
        ("hi", "{dist} के बाजार में बिजली का लाइव तार टूटकर गिर गया है, करंट फैलने का खतरा है।", 5, False, None),
        ("awadhi", "साहब {dist} मा तीन दिन से बत्ती गुल बा, ट्रांसफार्मर जल गवा बा।", 4, True, "dialect_extreme"),
        ("bhojpuri", "{dist} में ट्रांसफार्मर खराब हो गइल बा, 48 घंटा से बिजली नाही बा।", 4, False, None),
        ("en", "Frequent power outage and wrong meter billing issue in {dist} division.", 2, False, None),
        ("hi", "{dist} में जल निगम की खुदाई से बिजली का खंभा झुक गया है और तार लटक रहे हैं।", 5, True, "multi_department"),
    ],
    "HEALTH_CMO": [
        ("hi", "{dist} के प्राथमिक स्वास्थ्य केंद्र में डॉक्टर और डेंगू की दवाइयां उपलब्ध नहीं हैं।", 4, False, None),
        ("awadhi", "{dist} अस्पताल मा आपात स्थिति बा, एम्बुलेंस समय से नाही पहुंचत बा।", 5, True, "dialect_extreme"),
        ("bhojpuri", "{dist} में डेंगू बीमारी फैल रहल बा, सरकारी अस्पताल में डॉक्टर नइखन।", 5, False, None),
        ("en", "PHC clinic in {dist} has shortage of essential medicines and medical staff.", 3, False, None),
        ("hi", "कृपया {dist} स्वास्थ्य केंद्र में जांच सुविधा सुधारें, मरीज परेशान हैं।", 3, True, "ambiguous_urgency"),
    ],
    "EDUCATION_BSA": [
        ("hi", "{dist} के प्राथमिक विद्यालय में शिक्षक नियमित रूप से नहीं आते और मिड डे मील बंद है।", 3, False, None),
        ("awadhi", "{dist} के स्कूल भवन की छत गिर गई है, बच्चे बाहर पढ़ने को मजबूर हैं।", 5, False, None),
        ("bhojpuri", "{dist} में आंगनवाड़ी केंद्र अधूरा पड़ा बा, स्कूल में मास्टर नाही आवत बाड़न।", 3, True, "dialect_extreme"),
        ("en", "Government school roof damaged in {dist}, teacher attendance is irregular.", 3, False, None),
        ("hi", "{dist} विद्यालय की चाहरदीवारी और शौचालय निर्माण की आवश्यकता है।", 2, False, None),
    ],
    "REVENUE_DM": [
        ("hi", "{dist} तहसील में मेरी जमीन के दाखिल खारिज का मामला 6 महीने से लंबित है।", 2, False, None),
        ("awadhi", "{dist} मा लेखपाल भूमि की नाप नाही करत बाड़न, अतिक्रमण बढ़त बा।", 2, True, "dialect_extreme"),
        ("bhojpuri", "{dist} तहसील में आय प्रमाणपत्र और राशन कार्ड दस्तावेज लंबित बा।", 2, False, None),
        ("en", "Land mutation record correction pending with Lekhpal in {dist} tehsil.", 2, False, None),
        ("hi", "{dist} में सरकारी भूमि पर अतिक्रमण हटाने हेतु त्वरित कार्रवाई करें।", 3, True, "short_input"),
    ],
}


def build_gold_set(output_path: Path) -> int:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    records = []
    idx = 1
    dup_anchor_by_dist: dict[str, str] = {}

    for dept in DEPARTMENTS:
        dept_templates = TEMPLATES[dept]
        for dist in DISTRICTS:
            for case_i, (lang, tmpl, urg, is_edge, edge_type) in enumerate(dept_templates):
                cid = f"EVAL-{idx:03d}"
                text = tmpl.format(dist=dist)

                # Mark same-district Ward 12 duplicate stress pairs (EVAL-002..004 -> EVAL-001 in Lucknow, etc.)
                is_dup = False
                dup_of = None
                if dept == "JAL_NIGAM" and case_i == 0:
                    dup_anchor_by_dist[dist] = cid
                elif dept == "JAL_NIGAM" and case_i in {1, 2, 3} and dist == "Lucknow":
                    is_dup = True
                    dup_of = dup_anchor_by_dist[dist]
                    if case_i == 2:
                        is_edge = True
                        edge_type = "duplicate_stress"

                records.append(
                    {
                        "case_id": cid,
                        "raw_input": text,
                        "input_mode": "text",
                        "language": lang,
                        "expected_department": dept,
                        "expected_urgency": urg,
                        "expected_district": dist,
                        "is_duplicate": is_dup,
                        "duplicate_of": dup_of,
                        "is_edge_case": is_edge,
                        "edge_case_type": edge_type,
                        "is_synthetic": True,
                    }
                )
                idx += 1

    with output_path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return len(records)


if __name__ == "__main__":
    target = Path(__file__).resolve().parent / "gold_set.jsonl"
    count = build_gold_set(target)
    print(f"Generated {count} gold cases at {target}")
