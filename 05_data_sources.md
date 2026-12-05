# SANKET — Data Sources & Transparency Ledger

**Principle:** Every record in SANKET’s 24-hour MVP (~1,500 complaints + 150 gold evaluation cases) is either publicly available government reference data, openly licensed civic text, or explicitly labelled synthetic/team-created data. **Zero private citizen PII is collected, stored, or processed.**

---

## 1. Summary of Data Sources

| # | Source Name | Access Method | Primary Purpose | Approx. Volume |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **CPGRAMS Public Grievance Listings** | Public web pages (respectfully rate-limited) | Authentic Indian grievance phrasing & category patterns | ~400 records |
| 2 | **Jansunwai UP Portal Taxonomy** | Public portal pages (`jansunwai.up.nic.in`) | Official UP department & sub-category hierarchy | 6 departments (core MVP) |
| 3 | **UP LGD (Local Government Directory)** | Public government directory (`lgdirectory.gov.in`) | Official District & Block LGD codes for routing | 5 districts, ~55 blocks |
| 4 | **Open Government Data (data.gov.in)** | Public API / CSV downloads | Civic infrastructure & public grievance metadata | ~200 records |
| 5 | **Synthetic Augmentation (LLM-Assisted)** | Generated in-house & explicitly tagged | Awadhi/Bhojpuri dialect variants & edge cases | ~900 records |
| 6 | **Self-Recorded Audio Clips** | Recorded by SANKET team members | Live Awadhi/Bhojpuri ASR & dialect normalization demo | 10–15 voice clips |
| 7 | **Self-Captured Civic Photos** | Photographed by team members | Vision LLM evidence tagging demo | 10–15 photos |

---

## 2. Detailed Source Documentation

### Source 1: CPGRAMS Public Grievance Listings
- **Source Name & URL:** Centralized Public Grievance Redress and Monitoring System (CPGRAMS) — `https://pgportal.gov.in` (publicly accessible grievance category & sample descriptions).
- **What We Use It For:** Capturing authentic Indian citizen complaint phrasing, multi-clause sentence structures, and department-to-issue mapping patterns.
- **How We Access It:** Publicly visible pages only, fetched with respectful rate limiting (`>= 2s` delay between requests).
- **License / Terms Compliance:** Used strictly for non-commercial hackathon research and evaluation benchmarking; all personal identifiers (if any appear in public samples) are stripped before ingestion.
- **Volume:** ~400 anonymized grievance text records.

### Source 2: Jansunwai Portal Public Taxonomy
- **Source Name & URL:** Jansunwai — Samadhan UP (`https://jansunwai.up.nic.in`).
- **What We Use It For:** Grounding SANKET’s YAML domain adapter (`up_1076.yaml`) in the exact department names, codes, and sub-category structure used by UP Government officers.
- **How We Access It:** Publicly accessible portal pages and department dropdown listings (no authenticated portal access).
- **License / Terms Compliance:** Public administrative reference metadata; no citizen ticket data is accessed.
- **Volume:** 6 core departments and ~35 sub-categories mapped for the 24-hour MVP (expandable to full portal taxonomy via YAML).

### Source 3: UP LGD (Local Government Directory)
- **Source Name & URL:** Local Government Directory, Ministry of Panchayati Raj (`https://lgdirectory.gov.in`).
- **What We Use It For:** Authoritative District and Block LGD integer codes (e.g., Lucknow `157`, Sultanpur `179`) so SANKET’s `GrievanceObject` routes to official administrative jurisdictions rather than ambiguous text strings.
- **How We Access It:** Public LGD directory export (CSV/public lookup).
- **License / Terms Compliance:** Open Government Data (Government of India).
- **Volume:** 5 MVP districts (`Lucknow`, `Varanasi`, `Sultanpur`, `Gorakhpur`, `Chitrakoot`) and their constituent blocks (~55 blocks).

### Source 4: Open Government Data (`data.gov.in`)
- **Source Name & URL:** Open Government Data Platform India (`https://data.gov.in`).
- **What We Use It For:** Supplementary civic infrastructure datasets (water supply, road works, health center directories) to ground synthetic complaint locations in real block/ward names and realistic SLA priors.
- **How We Access It:** Public CSV/JSON downloads via `data.gov.in`.
- **License / Terms Compliance:** Government Open Data License – India (GODL).
- **Volume:** ~200 reference rows used for grounding and feature priors.

### Source 5: Synthetic Augmentation (LLM-Assisted)
- **Source Name & URL:** Generated internally by the SANKET team (`source_type: "synthetic_augmented"`).
- **What We Use It For:**
  1. Creating realistic **Awadhi and Bhojpuri** dialect variations of standard Hindi complaints (which are underrepresented in public portals).
  2. Generating controlled **duplicate clusters** (e.g., 47 variations of a Ward 12 handpump failure) to test `BGE-M3` + `HDBSCAN` cluster purity.
  3. Creating **edge cases** (multi-department complaints, ultra-short inputs, ambiguous urgency) for the 150-case gold evaluation set.
- **How We Access It:** Generated via structured LLM prompts and manually reviewed/edited by UP-native team members.
- **License / Terms Compliance:** 100% synthetic; every record is explicitly tagged `is_synthetic: true` in metadata so it is never confused with real citizen submissions.
- **Volume:** ~900 records (including the majority of the 1,500-record demo corpus and dialect stress-test cases).

### Source 6: Self-Recorded Awadhi & Bhojpuri Audio Clips
- **Source Name & URL:** Recorded directly by SANKET team members (native UP speakers).
- **What We Use It For:** End-to-end testing and live demonstration of `Whisper large-v3` / `IndicConformer` ASR and the dialect normalizer under realistic microphone conditions.
- **How We Access It:** Self-generated `.wav` / `.ogg` recordings (10–30 seconds each).
- **License / Terms Compliance:** Created with full consent of team members; contains fictionalized civic scenarios with zero real PII.
- **Volume:** 10–15 audio clips.

### Source 7: Self-Captured Civic Issue Photos
- **Source Name & URL:** Photographed directly by SANKET team members in local surroundings.
- **What We Use It For:** End-to-end testing and live demonstration of `Qwen2.5-VL` visual evidence tagging (e.g., unfinished construction, waterlogging, roadside garbage).
- **How We Access It:** Self-captured `.jpg` images with EXIF GPS/device metadata stripped prior to ingestion.
- **License / Terms Compliance:** Team-owned photography; no identifiable faces or private property plates are included.
- **Volume:** 10–15 photographs.

---

## 3. What We Explicitly Do NOT Use

To maintain strict legal, ethical, and privacy compliance:
- **No Login-Bypass Scraping:** We do not scrape authenticated officer portals, password-protected Jansunwai dashboards, or internal 1076 operator consoles.
- **No Private Citizen Data:** We do not use leaked, proprietary, or unredacted citizen grievance dumps.
- **No Real Citizen PII:** Zero real Aadhaar numbers, real citizen phone numbers, or real personal names exist in our 1,500-record corpus or 150-case gold evaluation set. Any phone/Aadhaar strings used to test the PII Redactor are synthetic dummy patterns (e.g., `9999000011`, `0000-0000-0000`).
