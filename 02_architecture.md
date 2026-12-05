# SANKET — Technical Architecture Document

**Project:** SANKET (Structured AI for Natural-language Knowledge Extraction & Triage)  
**Target Environment:** UP Government / CM Helpline 1076 & Multi-Department Intake  

---

## 1. System Overview

SANKET transforms unstructured, multilingual, multimodal citizen inputs into structured, deduplicated, confidence-gated routing decisions.

### High-Level Pipeline
```
[Voice (Awadhi/Bhojpuri/Hindi)] ──► ASR + Dialect Normalizer ──┐
[Text (Hindi/English/Urdu)]     ──► Script Detector          ──┼──► PII Redactor ──► LLM Canonicaliser
[Photo (Civic Issue)]           ──► Vision LLM Tagger        ──┘         │
                                                                         ▼
┌────────────────────── Output Layer ──────────────────────┐    GrievanceObject (Pydantic)
│ • Next.js Officer Queue & Override UI                    │             │
│ • Leaflet District Heatmap & Spike Alerts                │◄────────────┼──► Deduplicator (BGE-M3 + HDBSCAN)
│ • Auto-Generated Hindi Daily Briefing (Dainik Samiksha)  │             ├──► Urgency + SLA (LightGBM)
│ • Live Eval Scorecard & ₹/1000 Cost Meter                │             └──► Router + Abstention Gate
└──────────────────────────────────────────────────────────┘                         │
                                                                                     ▼
                                                                   PostgreSQL + pgvector + Audit Log
```

### Key Design Principles
1. **Confidence-Gated (Abstention-First):** High-precision automation beats high-coverage misrouting. Every extracted field carries a calibrated confidence score; uncertain tickets route to human operators with explicit uncertainty explanations.
2. **Audit-First & Privacy-Preserving:** PII is stripped *before* LLM inference. Every routing decision, model version, latency, and human override is persisted in an append-only audit table.
3. **Domain-Agnostic via Configuration:** Department taxonomies, LGD geographic hierarchies, SLA priors, and routing rules live in declarative YAML domain adapters—allowing the exact same codebase to serve CM Helpline 1076, UP Tourism, or Health.

---

## 2. Component-by-Component Breakdown

### 2.1 Whisper ASR + Dialect Normalizer
- **What it does:** Transcribes citizen voice notes (`.wav`, `.ogg`, `.mp3`) in Hindi, Awadhi, and Bhojpuri into normalized Devanagari text.
- **Why this choice:** `Whisper large-v3` provides strong multilingual robustness against background street noise, while `AI4Bharat IndicConformer` excels on Indian phonetic patterns. A lightweight LLM/rule-based dialect normalizer maps regional vocabulary (e.g., Awadhi *"hamar gaon ma nal bigad ba"* → *"hamare gaon mein handpump kharab hai"*) without erasing location or urgency cues.
- **Key technical detail:** Audio is chunked at 30s boundaries with Voice Activity Detection (VAD) to keep p95 transcription under 1.8s for short clips; outputs both `raw_transcript` and `normalized_text` for auditability.

### 2.2 Vision LLM Tagger (`Qwen2.5-VL`)
- **What it does:** Extracts structured civic-issue tags, severity indicators, and visible text (e.g., ward signboards, mile markers) from uploaded photographs.
- **Why this choice:** `Qwen2.5-VL` handles Indian urban/rural visual contexts and Devanagari signboard OCR accurately at low inference cost.
- **Key technical detail:** Outputs a constrained JSON tag array rather than free-form prose, e.g.:  
  `{"tags": ["unfinished_construction", "no_roof", "exposed_rebar"], "visible_text": ["Ward 12", "Anganwadi Kendra"], "severity_visual": 4}`.

### 2.3 PII Redactor
- **What it does:** Deterministically detects and masks Aadhaar numbers (12-digit / Verhoeff-validated), 10-digit Indian mobile numbers (`+91` / `0` prefixes), email addresses, and personal citizen names before any text reaches an LLM.
- **Why this choice:** Zero-trust compliance—citizen PII must never leak into external LLM provider logs or prompt traces.
- **Key technical detail:** Runs regex + spaCy/Presidio Indian-entity patterns locally in `< 15ms`. Replaces entities with typed tokens (`[AADHAAR_REDACTED]`, `[PHONE_REDACTED]`, `[PERSON_REDACTED]`) while storing an encrypted reference map in the local secure vault only if officer callback is required.

### 2.4 LLM Canonicaliser & `GrievanceObject` Schema
- **What it does:** Converts redacted text + visual tags into a strictly validated `GrievanceObject` using structured JSON decoding, mapped to the active YAML domain taxonomy and UP LGD codes.
- **Why this choice:** Enforcing a Pydantic schema eliminates downstream parsing failures and forces the model to emit per-field confidence scores and written justifications.
- **Key technical detail:** Below is the complete Pydantic schema used across the pipeline:

```python
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class InputMode(str, Enum):
    TEXT = "text"
    VOICE = "voice"
    IMAGE = "image"
    MULTIMODAL = "multimodal"


class RoutingDecision(str, Enum):
    AUTO_ROUTED = "auto_routed"
    ABSTAINED_HUMAN_REVIEW = "abstained_human_review"
    MERGED_DUPLICATE = "merged_duplicate"


class FieldConfidence(BaseModel):
    department: float = Field(..., ge=0.0, le=1.0)
    category: float = Field(..., ge=0.0, le=1.0)
    district: float = Field(..., ge=0.0, le=1.0)
    block: float = Field(..., ge=0.0, le=1.0)
    urgency: float = Field(..., ge=0.0, le=1.0)


class GrievanceObject(BaseModel):
    ticket_id: str
    domain_id: str = Field(..., description="Active YAML adapter ID, e.g. 'up_1076' or 'up_tourism'")
    input_mode: InputMode
    detected_language: str = Field(..., description="hi, awadhi, bhojpuri, en, ur")
    raw_redacted_text: str
    canonical_summary_hi: str = Field(..., description="Clean 1-2 line Hindi summary for officers")
    visual_evidence_tags: List[str] = Field(default_factory=list)

    # Taxonomy Mapping
    department_code: str = Field(..., description="Official Jansunwai / Domain dept code")
    department_name: str
    category: str
    subcategory: Optional[str] = None

    # UP LGD Geography
    district_name: str
    district_lgd_code: int = Field(..., description="Official UP LGD District Code")
    block_name: Optional[str] = None
    block_lgd_code: Optional[int] = None
    ward_or_village: Optional[str] = None

    # Triage & SLA
    urgency_score: int = Field(..., ge=1, le=5)
    estimated_sla_hours: int = Field(..., ge=1)

    # Calibration & Routing
    confidence: FieldConfidence
    overall_confidence: float = Field(..., ge=0.0, le=1.0)
    routing_decision: RoutingDecision
    routing_reason: str = Field(..., description="Human-readable explanation citing evidence")
    abstention_reason: Optional[str] = None

    # Deduplication
    master_ticket_id: Optional[str] = None
    cluster_heat_score: int = Field(default=1, ge=1)

    # Metadata
    model_version: str
    created_at: datetime
```

### 2.5 Deduplicator (`BGE-M3` + `HDBSCAN`)
- **What it does:** Identifies semantically identical complaints within the same geographic block/ward and time window, merging them into a single master ticket with an incrementing `cluster_heat_score`.
- **Why this choice:** `BGE-M3` produces strong dense multilingual embeddings across Hindi, English, and transliterated variants in one 1024-d vector space. `HDBSCAN` discovers dense local clusters without requiring a pre-specified number of clusters `k`.
- **Key technical detail:** Candidate retrieval queries `pgvector` (cosine similarity `>= 0.82`) filtered by `district_lgd_code` and a 14-day sliding window; `HDBSCAN` (`min_cluster_size=3`) groups recurring civic spikes (e.g., 200 handpump complaints in Ward 12).

### 2.6 Urgency + SLA Model (`LightGBM`)
- **What it does:** Predicts urgency (`1–5`) and expected resolution SLA (hours) using structured features: department, category, visual severity tags, temporal duration cues (e.g., *"3 mahine se"*), safety/health keywords (e.g., *"bijli ka taar"*, *"bachche"*), and cluster heat score.
- **Why this choice:** `LightGBM` is fast (`< 5ms`), interpretable via feature importance, and avoids LLM drift on numeric scoring.
- **Key technical detail:** Trained on 1,500 labelled public + synthetic cases with monotonic constraints on cluster heat score and safety flags.

### 2.7 Router & Abstention Gate
- **What it does:** Combines jurisdiction lookup (LGD district/block → Nodal Officer) with a calibrated confidence threshold (`overall_confidence >= 0.78` and `confidence.department >= 0.80`).
- **Why this choice:** Guarantees that uncertain or multi-department edge cases are flagged for human review rather than misrouted for 15+ days.
- **Key technical detail:** Supports top-3 department candidate ranking so even when abstaining, the officer sees the top 3 suggested departments with probabilities and evidence.

### 2.8 PostgreSQL + `pgvector` & Redis Schema
- **What it does:** Single unified database for relational tickets, 1024-d `BGE-M3` vectors, and immutable audit logs, paired with Redis for async voice/image job queuing.
- **Key technical detail (Core Tables):**
  - `grievances`: `ticket_id (PK)`, `domain_id`, `department_code`, `district_lgd_code`, `block_lgd_code`, `urgency_score`, `routing_decision`, `master_ticket_id (FK)`, `embedding VECTOR(1024)`, `payload JSONB`, `created_at`.
  - `audit_logs` (append-only, `REVOKE UPDATE, DELETE`): `audit_id (PK)`, `ticket_id`, `event_type` (`AI_ROUTED | ABSTAINED | HUMAN_OVERRIDE | CLUSTER_MERGED`), `actor`, `model_version`, `confidence_snapshot JSONB`, `reason_text`, `created_at`.

### 2.9 Officer Dashboard (Next.js + Leaflet)
- **What it does:** Operational interface with Queue View, one-click Department Override (with mandatory reason dropdown), Master Ticket heat badges, UP District Heatmap (Leaflet), and an auto-generated **Hindi Daily Briefing** (*Dainik Samiksha*).
- **Why this choice:** Next.js App Router provides fast SSR + real-time queue updates; Leaflet renders lightweight district GeoJSON choropleths without heavy licensing.

### 2.10 Domain Adapter (YAML Structure)
- **What it does:** Decouples SANKET’s core engine from any single government department. Swapping the active YAML file immediately updates the taxonomy, LGD/zone mapping, SLA priors, and abstention thresholds.

#### Example YAML 1: `adapters/up_1076.yaml` (CM Helpline 1076)
```yaml
domain_id: up_1076
display_name: "CM Helpline 1076 — Jansunwai"
default_language: hi
abstention_threshold:
  overall: 0.78
  department: 0.80
  geography: 0.75
geography_scheme: up_lgd_district_block
departments:
  - code: JAL_NIGAM
    name: "UP Jal Nigam / Rural Water Supply"
    sla_hours_default: 72
    keywords_hint: ["handpump", "paani", "nal", "waterlogging", "pipeline"]
  - code: PWD_ROADS
    name: "Public Works Department (PWD)"
    sla_hours_default: 120
    keywords_hint: ["sadak", "gaddha", "road", "bridge", "pul"]
  - code: UPPCL_POWER
    name: "UP Power Corporation (UPPCL)"
    sla_hours_default: 24
    keywords_hint: ["bijli", "transformer", "taar", "meter", "outage"]
  - code: WCD_ANGANWADI
    name: "Women & Child Development (ICDS)"
    sla_hours_default: 96
    keywords_hint: ["anganwadi", "poshan", "building", "kendra"]
  - code: HEALTH_CMO
    name: "Medical & Health Services"
    sla_hours_default: 24
    keywords_hint: ["hospital", "dawai", "doctor", "PHC", "dengue"]
  - code: NAGAR_NIGAM
    name: "Urban Development / Nagar Nigam"
    sla_hours_default: 48
    keywords_hint: ["kachra", "naali", "safai", "streetlight", "drain"]
```

#### Example YAML 2: `adapters/up_tourism.yaml` (UP Tourism Feedback & Assistance)
```yaml
domain_id: up_tourism
display_name: "UP Tourism — Pilgrim & Heritage Grievance Engine"
default_language: hi
abstention_threshold:
  overall: 0.75
  department: 0.78
  geography: 0.70
geography_scheme: up_tourism_circuits
departments:
  - code: HERITAGE_MAINT
    name: "Heritage Site & Monument Maintenance"
    sla_hours_default: 48
    keywords_hint: ["ghat", "mandir", "fort", "cleanliness", "signage"]
  - code: TOURIST_POLICE
    name: "Tourist Safety & Police Assistance"
    sla_hours_default: 4
    keywords_hint: ["tout", "harassment", "theft", "scam", "security"]
  - code: TRANSPORT_SHUTTLE
    name: "E-Bus, Parking & Last-Mile Transit"
    sla_hours_default: 24
    keywords_hint: ["shuttle", "e-rickshaw", "parking", "overcharging"]
  - code: ACCOMMODATION_REG
    name: "Dharamshala, Homestay & Hotel Licensing"
    sla_hours_default: 72
    keywords_hint: ["hotel", "booking", "homestay", "hygiene", "tariff"]
```

### 2.11 Eval Harness (`pytest` + Langfuse)
- **What it does:** Runs all 150 gold-labelled cases through the live pipeline, compares outputs against expected labels, logs every LLM span and ₹ cost to Langfuse, and renders the live Eval Scorecard in the dashboard.

---

## 3. Data Flow Narrative (3 Complete Examples)

### Example A: Hindi Text Input
> **Input:** *"CM sahib ward 12 ka handpump 3 mahine se kharab hai, log ganda paani peene ko majboor hain."* (Lucknow district)

1. **Intake:** Text detector identifies Devanagari/Latin Hindi (`detected_language: "hi"`).
2. **PII Redactor:** Scans string; no phone, Aadhaar, or personal name found (`0 redactions`).
3. **LLM Canonicaliser:** Extracts `department_code: "JAL_NIGAM"`, `district_lgd_code: 157` (Lucknow), `ward_or_village: "Ward 12"`, duration cue `"3 months"`. Confidence: `department=0.94`, `district=0.91`, `overall=0.92`.
4. **Deduplicator:** `BGE-M3` vector matches 46 existing Ward 12 handpump complaints within 14 days (cosine `0.89`). `HDBSCAN` assigns `master_ticket_id: "TKT-LKO-0041"` and increments `cluster_heat_score` to `47`.
5. **Urgency + SLA:** `LightGBM` scores `urgency=4` (chronic 3-month duration + drinking water risk + high cluster heat), `estimated_sla_hours=48`.
6. **Router & Audit:** Confidence (`0.92 >= 0.78`) passes gate → `MERGED_DUPLICATE` & auto-routed to Lucknow Jal Nigam Nodal Officer. Audit log records written reason: *"Drinking water handpump failure in Ward 12 persisting 3 months; merged with 46 nearby reports."*

### Example B: 30-Second Awadhi Voice Note
> **Input:** 30s `.ogg` audio: *"Bhaiya hamre Sultanpur ke Kurebhar block ma sadak poori tarah toot gayi ba, barsaat ma paani bhar jaat hai, gaadi nikalat nahi."*

1. **Intake (ASR + Normalizer):** Whisper/IndicConformer transcribes Awadhi speech; dialect normalizer maps *"toot gayi ba / nikalat nahi"* to standard Hindi while preserving *"Sultanpur"* and *"Kurebhar"*.
2. **PII Redactor:** Strips any spoken phone number if present; passes clean transcript forward.
3. **LLM Canonicaliser:** Maps `district_name: "Sultanpur"` (`LGD: 179`), `block_name: "Kurebhar"` (`LGD: 1842`), `department_code: "PWD_ROADS"` (`confidence=0.87`), `category: "Road Damage & Waterlogging"`.
4. **Deduplicator:** No prior cluster in Kurebhar within 14 days → creates new master ticket.
5. **Urgency + SLA:** `LightGBM` assigns `urgency=3`, `estimated_sla_hours=120`.
6. **Router & Audit:** `overall_confidence=0.84 >= 0.78` → `AUTO_ROUTED` to PWD Sultanpur (Kurebhar Block). Both `raw_transcript` and `normalized_text` are linked in the audit trail.

### Example C: Photo of Unfinished Anganwadi Building
> **Input:** Citizen uploads `.jpg` of an incomplete brick structure with a faded wall sign *"Anganwadi Kendra — Ward 12"* and short caption *"2 saal se adhoora pada hai"*.

1. **Intake (Vision LLM):** `Qwen2.5-VL` outputs tags `["unfinished_construction", "no_roof", "exposed_brickwork"]` and OCR text `["Anganwadi Kendra", "Ward 12"]`.
2. **PII Redactor:** Redacts caption text; strips EXIF GPS/device metadata from image before storage (retaining only ward-level location if consented).
3. **LLM Canonicaliser:** Fuses visual tags + caption → `department_code: "WCD_ANGANWADI"`, `category: "Incomplete Infrastructure"`, `ward_or_village: "Ward 12"`. However, district is missing from both caption and photo → `confidence.district = 0.42`, `overall_confidence = 0.61`.
4. **Router & Abstention Gate:** Because `overall_confidence (0.61) < 0.78`, SANKET **abstains** (`ABSTAINED_HUMAN_REVIEW`) with `abstention_reason: "Department identified as WCD (0.91), but District LGD code could not be verified from photo/caption."`
5. **Officer Queue:** Ticket appears at top of human review queue with the photo, visual tags, and pre-selected `WCD_ANGANWADI` suggestion—saving the operator 80% of triage effort while preventing a wrong-district misroute.

---

## 4. Scalability Design (5 Districts → 75 Districts)

Scaling SANKET from the 5-district MVP to all **75 districts and 826 blocks of Uttar Pradesh** requires **zero architectural or code changes**:
1. **LGD Lookup Expansion:** Load all 75 districts and 826 blocks into the `up_lgd_district_block` reference table and YAML config.
2. **Partitioned `pgvector` Indexes:** Partition `grievances` by `district_lgd_code` and `created_at` (monthly) with `HNSW` vector indexes so nearest-neighbor dedup stays `< 25ms` even at 1M+ rows.
3. **Horizontal Worker Scaling:** Redis intake queues decouple ASR/Vision GPU workers from fast CPU/API canonicalization workers.

### Cost Projection at 1 Lakh (100,000) Complaints / Month
- **Assumptions:** 70% text, 20% voice (avg 25s), 10% image; compact prompt (`~650` input tokens, `~220` output tokens); `BGE-M3` & `LightGBM` hosted on single GPU/CPU node.
- **Estimated Inference Cost:** ~₹35–₹45 per 1,000 complaints → **₹3,500–₹4,500 per month** for 100,000 complaints (under ₹0.05 per grievance), compared to tens of lakhs in manual operator rework.

---

## 5. Built vs. Needs Department Partnership

| Component | Status in 24h MVP | What Is Needed for Production |
| :--- | :--- | :--- |
| Multimodal Intake (Text, Awadhi Voice, Photo) | **Built & Live** | Scale GPU ASR workers for peak 1076 call bursts |
| PII Redactor & Immutable Audit Log | **Built & Live** | Security audit by CERT-In / UPSDC compliance team |
| `GrievanceObject` Canonicaliser & LGD Mapper | **Built (5 districts, 6 depts)** | Full 75-district / 826-block LGD table & all Jansunwai depts |
| `BGE-M3` + `HDBSCAN` Deduplicator | **Built & Live** | Tune 14-day window per department (e.g., 48h for power, 30d for roads) |
| `LightGBM` Urgency & SLA Model | **Built (1,500 public+synth)** | Retrain on anonymized historical 1076 resolution timestamps |
| Officer Queue, Override, Heatmap & Hindi Brief | **Built & Live** | NIC SSO integration & live Jansunwai write-back API |
| Zero-Code YAML Domain Adapter | **Built (1076 ↔ Tourism)** | Onboarding workshops with Health, Revenue, and Police nodal teams |
