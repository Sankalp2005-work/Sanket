# SANKET — Data Sources & Transparency Ledger

**Principle:** every record in SANKET is either public reference information or **synthetic text written by the team** and labelled as such. **No real citizen complaint and no real personal data is collected, stored or processed.** This ledger lists only what is actually in the repository; anything not yet done is marked as planned.

---

## 1. Summary

| # | Data | File(s) in the repo | Origin | Volume |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Department and category taxonomy (CM Helpline 1076) | `config/domains/jansunwai_1076.yaml` | Team-written, modelled on the public Jansunwai / IGRS department structure | 10 departments, 41 categories |
| 2 | Second domain taxonomy (UP Tourism) | `config/domains/up_tourism.yaml` | Team-written | 6 departments, 20 categories |
| 3 | Sentinel training examples | `examples:` blocks in the two YAML files | Team-written (Hindi, Hinglish, Awadhi, Bhojpuri, English; no district names) | 257 (1076), 120 (Tourism) |
| 4 | District boundaries for the heatmap | `backend/assets/up_districts.geojson` | Simplified public boundary file, bundled for offline use | 75 districts |
| 5 | Place-name gazetteer | `backend/app/services/geo_gazetteer.py`, `backend/assets/up_localities.tsv` | Team-curated district aliases and Local Government Directory snapshots dated 8 December 2026 | 75 districts, 826 development blocks, 350 tehsils |
| 6 | Reference districts and blocks | `backend/scripts/seed_db.py` | Team-written; LGD codes are **placeholders** (`PLACEHOLDER_LGD_*`) | 5 districts, 12 blocks |
| 7 | Gold evaluation set | `eval/gold_set.jsonl` (`eval/build_gold_set.py`) | Synthetic, generated from team-written templates | 150 cases |
| 8 | Adversarial stress set | `eval/stress_set.jsonl` | Team-written after the Sentinel training examples were frozen. Emergency misses informed safety-rule fixes. | 74 cases |
| 9 | Demo corpus | generated at seed time by `backend/scripts/seed_demo.py` (not stored as a file) | Synthetic | 1,500 complaints + officer replies, citizen outcomes, AI-call traces |

There are **no audio recordings, no photographs and no scraped or downloaded grievance records** in the repository.

---

## 2. Details

### 2.1 Taxonomy and training examples (sources 1–3)
- **What:** department codes and names, categories, default SLA days, urgency priors, spike thresholds, the abstention threshold (0.78 for 1076) and, per category, short example complaints.
- **Reference:** the department list follows the public structure of UP's Jansunwai / IGRS portal (`jansunwai.up.nic.in`), viewed as public pages only. No portal data, ticket or login-protected page was used; the category names and examples are the team's own.
- **Use:** the YAML drives the LLM prompt, the router and the offline Sentinel, which is trained only on these `examples:`. They deliberately avoid district names, and the highest word overlap between any training example and any gold case is 0.30, so the gold set stays held out.
- **Changing it:** officers upload a new YAML at `/admin/domain`; it is validated, activated, and the Sentinel retrains automatically.

### 2.2 District boundaries and gazetteer (sources 4–5)
- **What:** 75 district polygons (properties `name`, `lgd_code`, `centroid`) for the offline Leaflet choropleth, and a deterministic gazetteer that resolves district and block mentions in either script.
- **Names:** the boundary file uses pre-rename names (e.g. *Allahabad*, *Faizabad*); the gazetteer maps them to current official names, which the UI shows.
- **Localities:** the TSV combines the LGD development-block and subdistrict snapshots for Uttar Pradesh (state code 9). District names were reconciled with the existing boundary names. The rows retain their source locality codes. The gazetteer uses an explicit block or tehsil marker to infer a district and sends ambiguous matches to review. This lookup does not create block records in the database. [Ministry of Panchayati Raj LGD](https://panchayat.gov.in/lgd/) · [Block snapshot](https://ramseraph.github.io/opendata/lgd/data/blocks.92b0af2b1dae262e.parquet) · [Subdistrict snapshot](https://ramseraph.github.io/opendata/lgd/data/subdistricts.a88e85776929b503.parquet)
- **Open item:** the boundary file's original source and licence are not recorded in the repository, and its `lgd_code` values have not been checked against the Local Government Directory (`lgdirectory.gov.in`). Both must be done before any use beyond the hackathon.

### 2.3 Reference districts and blocks (source 6)
- **What:** Lucknow, Varanasi, Sultanpur, Gorakhpur and Chitrakoot, each with 2–3 blocks (12 in total, e.g. Chinhat and Bakshi Ka Talab in Lucknow, Kurebhar in Sultanpur).
- **LGD codes:** every code is the literal placeholder `PLACEHOLDER_LGD_DIST_*` / `PLACEHOLDER_LGD_BLK_*`. Routing uses the database IDs, so the placeholders do not affect the demo; real LGD codes are a data-loading step for production.

### 2.4 Gold evaluation set (source 7)
- **What:** 150 cases on a 6 departments × 5 districts × 5 templates grid. Languages: Hindi 60, Awadhi 30, Bhojpuri 30, English 30. 51 edge cases (dialect extremes, ambiguous urgency, multi-department, very short input, duplicates).
- **Labels:** taken from the templates, not from independent annotators. Every record carries `is_synthetic: true`, and every eval run records `gold_set_provenance = "synthetic_stratified_150"`.
- **Limitation:** the templates are keyword-rich, so every method scores high, including the keyword baseline. See `03_eval_plan.md`.

### 2.5 Adversarial stress set (source 8)
- **What:** 74 hard cases: paraphrases (37), misleading cues (7), typos (2), prompt injections (4), out-of-scope requests (14), and emergencies (10). Each record has `kind` and `provenance` fields.
- **Use:** Sentinel training examples were frozen before these cases were added. Four emergency misses prompted changes to the deterministic safety rules, so the emergency score is a regression result. STRESS-014 has 0.45 word overlap with a Sentinel training example.

### 2.6 Demo corpus (source 9)
- **What:** `npm start -- --seed` (or `cd backend; python -m scripts.seed_demo`) resets the application tables and generates, deterministically:
  - 1,500 synthetic complaints across the 10 departments and all 75 districts, in text, voice and photo modes. Voice and photo records carry **synthetic** transcripts, transcription confidences and evidence tags; no audio or image file exists behind them;
  - a 47-complaint duplicate cluster (a broken handpump in Ward 12, Lucknow) that also triggers the 48-hour spike alert;
  - synthetic officer replies (specific and stock) and citizen confirmations and reopenings, so the disposal-quality panel has data;
  - 24 hours of AI-call traces for the cost meter, and one evaluation run.
- **Live demo inputs:** voice notes and photos shown on stage are recorded or taken live by the team; they are processed in memory (EXIF stripped, text redacted) and only the redacted result is stored.

---

## 3. Personal data
- **None real:** no real Aadhaar number, phone number or name appears in the YAML, the gold or stress sets, the seed or the tests. Strings used to test the PII redactor are made-up patterns.
- **At runtime:** anything a user types, says or photographs is redacted locally (Aadhaar, phone numbers, names) before storage and before any AI call; photo EXIF is stripped. See `06_responsible_ai.md` §2.1.

## 4. What we do not use
- No scraping of CPGRAMS, Jansunwai or any other portal, and no use of login-protected officer dashboards or 1076 operator consoles.
- No leaked, purchased or unredacted citizen grievance data.
- No real citizen recordings or photographs in the repository.

## 5. Planned, not done
- **Real annotated 1076 tickets**, under a data-sharing agreement, to replace the synthetic gold set (same file format).
- **Verified LGD district and block codes** from `lgdirectory.gov.in`, and the boundary file's source and licence cited.
- **More Awadhi examples**: Awadhi is the weakest language slice (70.0% auto-route coverage on the gold set).
- **A consented audio set** of telephony-quality Awadhi and Bhojpuri recordings to measure ASR accuracy.
