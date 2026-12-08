# SANKET — Technical Architecture Document

**Project:** SANKET (Structured AI for Natural-language Knowledge Extraction & Triage)  
**Target Environment:** UP Government / CM Helpline 1076 & Multi-Department Intake  
**Code:** FastAPI + PostgreSQL 16/pgvector backend, React + Vite frontend. Every component below names its file.

---

## 1. System Overview

SANKET turns unstructured, multilingual, multimodal citizen input into a structured, audited record;
routes it only when two independent models agree; and follows it until the citizen confirms the fix.

### High-Level Pipeline
```
[Voice (Awadhi/Bhojpuri/Hindi)] ──► ASR + Dialect Normaliser ──┐
[Text (Hindi/English/Urdu/…)]   ──► Script Detector          ──┼──► PII Redactor (local) ──► store ticket
[Photo (Civic Issue)]           ──► EXIF strip + Vision Tags ──┘                                │
                                                                                                ▼
                         ┌──────────── LLM reachable? ────────────┐
                         │ yes                                     │ no
                         ▼                                         ▼
         LLM Canonicaliser (fenced, JSON, validated)     Offline Sentinel + Gazetteer
                         │                                         │
             Injection guard + Dual-key check                Injection guard
                         └──────────────────┬──────────────────────┘
                                            ▼
                     Urgency/SLA (rules) ──► Router gate: weakest of dept/category/district ≥ threshold?
                                            │                 │
                                      auto_routed         abstained → officer (suggestions pre-filled)
                                            │                 │ override (reason required)
                                            ▼                 ▼
                     Embeddings + HDBSCAN duplicate clusters · heatmap · spikes · Hindi briefing
                                            │
                     Officer reply ──► Resolution Integrity Check ──► resolved (awaiting citizen)
                                                                           │
                                     /track: citizen confirms → closed  |  reopens with reason → reopened
                                            │
                     PostgreSQL + pgvector · append-only audit_log · ai_call_traces (₹, latency)
```

### Key Design Principles
1. **Abstention-first:** precision on what is automated beats coverage. The gate uses the *weakest* critical field, and a second model can veto.
2. **Two keys, two failure modes:** an LLM and a small local model (Sentinel) with different weaknesses check each other; the local one also keeps triage running offline.
3. **Audit-first and privacy-preserving:** PII is removed before storage and before any model. Every decision, veto, override, reply and citizen response goes into an append-only log.
4. **Measured, not claimed:** calibration, coverage-precision and an adversarial stress set are computed by the same harness that judges see on `/eval`.
5. **Domain-agnostic via configuration:** taxonomy, SLAs, threshold and the offline model's training examples live in one YAML file.

---

## 2. Component-by-Component Breakdown

### 2.1 ASR + Dialect Normaliser (`services/asr.py`, `services/dialect_normaliser.py`)
- **What it does:** two ways in. (a) **Browser dictation** (`/grievances/voice-transcript`): the browser's speech service (Web Speech API, hi-IN / en-IN) produces the text, the citizen sees and may correct it, then submits; no ASR key needed. (b) **Audio clip** (`/grievances/voice`): transcribed by Whisper large-v3 on any OpenAI-compatible endpoint (Groq in the demo), with an optional AI4Bharat IndicConformer endpoint as dialect fallback. Both then map common Awadhi/Bhojpuri phrases to standard Hindi while keeping place names.
- **Key detail:** the recogniser's confidence joins the router's `min()`; a transcript the citizen corrected carries none (it is their own text). An audio clip without a working ASR provider is still filed and goes to an officer (tested). `ASR_API_KEY` falls back to `LLM_API_KEY`, so one Groq key serves both.

### 2.2 Vision Tagger (`services/vision_tagger.py`)
- **What it does:** strips EXIF (GPS, device) with Pillow, then asks a vision model (`qwen/qwen3.8-27b` on Groq in the demo, a preview model there) for constrained JSON: `{"evidence_tags": [...], "visible_signage": [...], "confidence": 0–1}`. The prompt forbids describing people.
- **Key detail:** tags are fused into the canonicaliser prompt and into Sentinel's input; the vision confidence joins the router's `min()`. Needs `VISION_API_KEY`; otherwise the ticket goes to an officer.

### 2.3 PII Redactor (`services/pii_redactor.py`)
- **What it does:** deterministically masks Aadhaar numbers (12 digits, 4-4-4 with spaces/hyphens or continuous), Indian mobile numbers, and personal names found through Hindi and English context cues ("mera naam…", "श्री…") plus a curated name gazetteer.
- **Key detail:** pure regex + rules, no network, run before the ticket is stored. Typed placeholders (`[AADHAAR_REDACTED]`, `[PHONE_REDACTED]`, `[NAME_REDACTED]`). Overlaps resolved by priority (Aadhaar > phone > name). Known gap: rare names with no context cue (see `docs/KNOWN_LIMITATIONS.md`).

### 2.4 LLM Canonicaliser (`services/canonicaliser.py`, `models/grievance_object.py`)
- **What it does:** sends the redacted text to any OpenAI-compatible model (`temperature=0`, JSON mode) with the active taxonomy and district list, and validates the answer strictly.
- **Prompt-injection handling:** the complaint is wrapped in `<complaint>…</complaint>` with `<`/`>` neutralised, and the system prompt says nothing inside is an instruction.
- **Validation:** Pydantic schema plus taxonomy membership (department code, category within that department, known district). One retry with the validation error fed back; two failures → abstain.

```python
class GrievanceObject(BaseModel):
    """Validated structured output produced by the LLM canonicaliser."""
    department: str                      # must match a seeded department code
    category: str                        # must belong to that department
    subcategory: Optional[str] = None
    district: Optional[str] = None       # seeded district name or LGD code
    block: Optional[str] = None
    summary: str                         # neutral restatement, ≤ 220 chars
    field_confidence: dict[str, float]   # department, category, district, block ∈ [0, 1]
```

The stored ticket (`models/grievance.py`) adds ticket ID, input mode, detected language, redacted text,
evidence tags, urgency score, SLA, status (`pending | auto_routed | abstained | overridden | resolved |
reopened | closed`) and cluster links; per-field confidences live in `grievance_field_confidence`
(raw model value plus the value after dual-key, which is what gates).

### 2.5 Offline Sentinel (`services/sentinel.py`, `services/text_norm.py`)
- **What it does:** a small local classifier over department × category, trained in about a second from the `examples:` in the domain YAML (257 for 1076 across 10 departments, 120 for Tourism). It is the second key and the offline fallback.
- **Features:** TF-IDF over words, **phonetic words and bigrams that bridge scripts** (Devanagari romanised with Hindi schwa deletion, then folded: aa→a, w→v, z→j, ph→f, c→k), consonant skeletons for spelling variation, character 3–4-grams on the phonetic key, and civic concept tokens ("handpump", "हैंडपंप", "चापाकल" → one concept). One stop-list covers both scripts.
- **Model:** multinomial logistic regression, **temperature-scaled on out-of-fold logits** so its probabilities are calibrated on data it did not train on. 5-fold accuracy 0.91 (1076), 0.71 (Tourism).
- **Explanations:** leave-one-word-out evidence in log-odds, shown as chips in the UI.

### 2.6 District Gazetteer (`services/geo_gazetteer.py`)
- All 75 districts in Latin and Devanagari, renamed districts (Prayagraj, Ayodhya, Hathras…), block → district inference, and a phonetic fallback for names written in the other script ("चिनहट" → Chinhat → Lucknow).
- Everyday-word names ("basti", "banda") need a district cue nearby. Confidence policy: 0.95 named, 0.85 via block, 0.40 ambiguous. The UI shows current names.

### 2.7 Dual-Key Check and Injection Guard
- **Dual-key (`dual_key_check`):** if Sentinel is at least 0.50 confident in a *different* department, the department confidence is capped at the probability Sentinel gives the LLM's choice, which sends the case to an officer. A district named in the text that contradicts the LLM is capped too; a district the LLM missed is filled in. Audit actions `dual_key_verified | dual_key_disagreement | dual_key_unverified` (actor `sentinel`).
- **Injection guard (`services/injection_guard.py`):** deterministic patterns in English, Hinglish and Hindi (override instructions, role reassignment, prompt probing, output tampering, markup). When it fires, department and category confidence are capped at 0.20 on both the LLM and offline paths, and the audit log records `prompt_injection_suspected` (actor `guard`). A plain request like "please send this to the electricity department" does not fire.

### 2.8 Urgency + SLA (`services/urgency_model.py`)
- **What it does:** transparent rules (`rule_based_v2`). Whole-word and stem-matched keyword tiers (safety signals + critical safety/health → U5 with 1-day SLA; high → U4, ≤ 2 days; medium → U3; routine → U2) plus each department's `default_urgency_prior` and `default_sla_days` from YAML. Every score lists the signals it matched (e.g. `["ganda paani", "handpump", "3 mahine"]`). Safety signals (violence, threats, harassment, floods, trapped people, sudden deaths, snake bites — excluding administrative widow-pension/certificate/relief claims) force officer review and show the 112 emergency number across `/intake`, `/track`, `/dashboard/:id`, and Sahayak.
- **Why rules:** explainable to officers today. A learned model needs real 1076 resolution timestamps, which is a partnership item. Gold-set MAE: 0.37.

### 2.9 Router & Abstention Gate (`services/router.py`)
- `overall = min(department, category, district [, transcription] [, vision])`, using the dual-key-adjusted values. Auto-route if `overall ≥ abstention_threshold` (0.78 for 1076, 0.75 for Tourism); otherwise abstain.
- Every decision writes a reason naming the weakest field, e.g. *"district confidence 0.00 is below 0.78 (no district named)."* Abstained tickets keep the suggested department and category for the officer.

### 2.10 Deduplicator (`services/embedder.py`, `services/deduplicator.py`)
- **Embeddings:** hosted BGE-M3 (1,024-d) when `EMBEDDING_API_URL` is set; otherwise a deterministic local 1,024-d embedder from civic concepts and character n-grams.
- **Clustering:** `HDBSCAN(metric="cosine", min_cluster_size=2, min_samples=1)` over tickets in the **same department and district within 30 days**; a member must also have cosine ≥ 0.78 to the new ticket. The cluster gets a master ticket and a heat count shown as "N similar merged".

### 2.11 Closing the Loop (`services/resolution_integrity.py`, `api/resolution.py`)
- **Resolution Integrity Check (`sanket-ric-v1`):** grades the officer's reply 0–100 (pass at 60). Strengths: a concrete action, a date, a number, an official or reference, photo evidence, the place. Flags: `too_short`, `generic_only`, `promise_not_done`, `copy_paste` (5-gram character Jaccard ≥ 0.75 with digits folded, against replies on other complaints), `off_topic` (Sentinel reads the reply as another department's work at ≥ 0.60), `no_overlap`. A flagged reply needs an audited acknowledgement.
- **Lifecycle:** `auto_routed | overridden | reopened` → `resolved` (awaiting citizen) → `closed` when the citizen confirms, or `reopened` with a reason. Exactly one function sets `closed`, called only from citizen feedback; a test parses the source to enforce it.
- **`/track/{ticket}`:** public and PII-free: stage in Hindi and English, timeline, SLA due date and overdue flag, the department's reply. Citizen comments are redacted.

### 2.11a Sahayak 24×7: the citizen's AI helpline (`services/sahayak.py`, `api/sahayak.py`, `config/sahayak/guidance.yaml`)
- **Who starts it:** only the citizen, from the receipt, `/track/:ticket` or `/sahayak`, with the ticket number (same key and same PII-free view as `/track`). SANKET never calls anyone.
- **Voice:** the browser does speech recognition (Web Speech API, hi-IN / en-IN) and speech synthesis (best installed Hindi voice, sentence by sentence). The API exchanges text only: `POST /sahayak/{ticket}/start` (greeting, stage, due date) and `POST /sahayak/{ticket}/turn` (`{message, history}` → `{reply, language, intent, engine, note_added}`). Half-duplex with barge-in; typing works everywhere.
- **What the agent knows:** stage, department, district, category, SLA and due date, overdue flag, times reopened, how many other reports joined the same duplicate cluster, the department's redacted reply, and the department's `next_steps` / `citizen_tips` from the YAML. Never the complaint text.
- **Engines:** the configured LLM (Groq `openai/gpt-oss-120b`, `reasoning_effort=low`) with voice-call speaking rules (reply in the caller's language, one or two short sentences, numbers as digits, no promises or invented dates) and JSON output `{reply, note}`; on failure the optional `LLM_FALLBACK_MODEL`; then deterministic Hindi/English intents (status, by when, next steps, add detail, talk to an officer → 1076, reopen help, goodbye). Every LLM turn is traced with cost (`call_type="sahayak"`).
- **Safety:** each message and the browser-sent history are PII-redacted and run through the injection guard (a hit gets a fixed reply). Details the citizen adds become `citizen_added_detail` audit entries (redacted, at most 5 per ticket, none on closed tickets) that the officer sees on `/dashboard/:id`; the citizen's timeline shows only the label. The agent cannot route, resolve, close or reopen.

### 2.12 Storage (`models/`, `migrations/versions/0001…0008`)
- `grievances`, `grievance_field_confidence`, `audit_log` (append-only: SQLAlchemy `before_update/before_delete` guard **and** PostgreSQL trigger `trg_audit_log_append_only`), `grievance_embeddings` (`vector(1024)`), `duplicate_clusters` + members, `grievance_resolutions`, `domain_configs`, `eval_gold_cases`, `eval_runs` (+ `extra_metrics` JSON), `ai_call_traces`, reference `departments`, `districts`, `blocks`.
- `audit_log` columns: `grievance_id`, `action`, `actor`, `model_version`, `confidence_at_action`, `reason`, `created_at`.
- Intake currently runs the AI steps in FastAPI background tasks; Redis is provisioned in `docker-compose.yml` for a worker queue at scale.

### 2.13 Officer Dashboard and Citizen Page (React + Vite + react-router, Leaflet, Recharts)
- `/intake` with a live triage panel (department bars, gate meter, district, urgency, PII count, evidence chips, injection alert); `/dashboard` queue with abstained-first and the disposal-quality panel; `/dashboard/:id` with the second-key explanation, override (mandatory reason) and the close-the-loop panel; `/heatmap` (75-district choropleth, spikes, backlog, cost meter); `/briefing` (Hindi *Dainik Samiksha*, every number checked against SQL facts, template fallback); `/eval`; `/admin/domain`; public `/track` and `/sahayak/:ticket` (voice call).

### 2.14 Domain Adapter (`config/domains/*.yaml`, `services/domain_loader.py`)
Validated by Pydantic, stored in `domain_configs`, activated live from `/admin/domain`. Switching retrains Sentinel automatically.

```yaml
domain_name: jansunwai_1076
display_name: "CM Helpline 1076 — Jansunwai UP"
abstention_threshold: 0.78
confidence_aggregation: min_dept_category_district
dual_key_verification: true
spike_detection: { window_hours: 48, min_count: 10 }
departments:
  - code: JAL_NIGAM
    name: "UP Jal Nigam / Water Supply"
    default_sla_days: 3
    default_urgency_prior: 2
    categories: ["Water Supply", "Handpump Repair", "Contaminated Water", "Pipeline Leakage", "Drainage"]
    examples:                     # train the offline Sentinel; written apart from the gold set
      Handpump Repair:
        - "गांव का इकलौता इंडिया मार्क हैंडपंप खराब है, मिस्त्री नहीं आया"
        - "टोला वाला चापाकल महीना भर से बेकार पड़ल बा, मिस्त्री ना आइल"
        - "Public hand pump handle is broken and nobody has come to repair it"
  # … PWD_ROADS, UPPCL_POWER, HEALTH_CMO, EDUCATION_BSA, REVENUE_DM, POLICE_UP, SOCIAL_WELFARE, NAGAR_NIGAM, RURAL_DEV (10 departments, 41 categories)
```

`up_tourism.yaml` uses the same shape with threshold 0.75 and departments `TOURIST_FACILITIES`,
`HERITAGE_MAINT`, `GUIDE_OPERATORS`, `TOURIST_SAFETY`, `HOSPITALITY_STD`, `TRANSPORT_ACCESS`.

### 2.15 Evaluation Harness (`services/eval_harness.py`, `scripts/stress_eval.py`)
Runs the 150-case gold set through the production engines (LLM + dual-key, or Sentinel when no LLM key)
and stores top-1/top-3, coverage at ≥ 95% precision, ECE + reliability bins, risk-coverage, urgency MAE,
cluster purity, p95 latency, ₹/1,000, per-language and per-district slices, dual-key statistics, and the
56-case adversarial stress summary with the keyword baseline alongside. Details in `03_eval_plan.md`.

---

## 3. Data Flow Narrative (3 Examples, outputs from the running system)

### Example A: Hinglish text
> *"CM sahib ward 12 ka handpump 3 mahine se kharab hai, log ganda paani peene ko majboor hain. Lucknow"*

1. **Intake + PII:** script detected; nothing to redact.
2. **Classification:** JAL_NIGAM / Handpump Repair (Sentinel p = 1.00); district Lucknow, named in text (0.95).
3. **Urgency:** U4, SLA 2 days; signals `ganda paani`, `handpump`, `3 mahine`.
4. **Gate:** weakest critical field 0.95 ≥ 0.78 → **auto-routed**, with that reason in the audit log.
5. **Dedup:** compared with Lucknow Jal Nigam tickets from the last 30 days. The seeded Ward 12 handpump cluster ("47 similar merged") shows the result at scale and drives the Lucknow spike alert.

### Example B: Awadhi voice note (shown here as its transcript)
> *"Bhaiya hamre Sultanpur ke Kurebhar block ma sadak poori tarah toot gayi ba, barsaat ma paani bhar jaat hai, gaadi nikalat nahi"*

1. **ASR + normaliser** (with keys) produce the transcript; PII redaction runs on it.
2. **Classification:** PWD_ROADS / Road Damage (p = 0.95; category 0.89); district Sultanpur (0.95), block Kurebhar.
3. **Urgency:** U3, SLA 5 days; signal `sadak`.
4. **Gate:** weakest field (category 0.89) ≥ 0.78 → **auto-routed**; the ASR confidence also joins the `min()`.

### Example C: Photo of an unfinished Anganwadi building
> Photo with tags `unfinished_construction`, `no_roof` and signage *"Anganwadi Kendra — Ward 12"*; caption *"2 saal se adhoora pada hai"*.

1. **Vision:** EXIF stripped, tags and signage extracted (with a vision key).
2. **Classification:** EDUCATION_BSA / Anganwadi Building (p = 1.00).
3. **Gate:** no district in caption or photo → district confidence 0.00 < 0.78 → **human review**, reason *"no district named"*.
4. **Officer:** sees the photo, tags and the pre-filled department and category; adds the district; the override is audited with a mandatory reason.

### After routing (any example)
The officer writes what was done. *"शिकायत का निस्तारण कर दिया गया है"* scores 0 (too short, stock phrase, copy-paste) and cannot be sent without an acknowledgement; *"दिनांक 06/12 को अवर अभियंता ने वार्ड 9 का निरीक्षण कर हैंडपंप का सिलेंडर और 2 पाइप बदलकर चालू कराया। फोटो संलग्न।"* scores 100. The citizen sees it on `/track` and confirms (closed) or reopens.

---

## 4. Scalability Design

All 75 districts are already seeded with GeoJSON and the gazetteer. The remaining steps to statewide production:
1. **Real LGD codes** for all districts and blocks (current codes are placeholders), and the full block list for the gazetteer.
2. **Planned, not yet built:** monthly partitions of `grievances` by `created_at`, and an HNSW index on `grievance_embeddings` once volume needs it (today's dedup query is already scoped to one department + district + 30 days).
3. **Workers:** move background AI steps to a Redis queue so ASR/vision workers scale separately from the API.
4. **CPU-only second key:** Sentinel trains in about a second and classifies in milliseconds, so the offline path needs no GPU.

### Cost estimate at 1 lakh (100,000) complaints / month
Computed from the cost meter's own price table (`core/tracing.py`, ₹85/USD), assuming 70% text, 20% voice
(about 25 s), 10% photo, and ~650 input / ~220 output tokens per LLM call:

| Item | Groq (demo setup) | OpenAI (gpt-4o-mini, whisper-1) |
|---|---|---|
| LLM canonicalisation, all 1,000 (`openai/gpt-oss-120b`, ~100 extra reasoning tokens at low effort) | ≈ ₹37.5 | ≈ ₹19.5 |
| ASR, 200 clips of ~25 s (`whisper-large-v3`) | ≈ ₹13 | ≈ ₹42.5 |
| Vision tagging, 100 photos (~2,300 input tokens each) | ≈ ₹18 | ≈ ₹4 |
| Browser dictation, Sentinel, gazetteer, urgency, redaction | ₹0 | ₹0 |
| **Total** | **≈ ₹68** → about ₹6,800 / month | **≈ ₹66** |

Groq's free tier bills nothing; the figures are its paid list prices (checked 8 Dec 2026). Self-hosting ASR (IndicConformer) removes most of the voice cost. In offline mode classification is ₹0.
The live cost meter on `/heatmap` and `/eval` reports the real figure from per-call token counts.

---

## 5. Built vs. Needs Department Partnership

| Component | Status | What Is Needed for Production |
| :--- | :--- | :--- |
| Text intake, PII redaction, append-only audit | **Built & live** | Security audit (CERT-In / UPSDC); separate DB role without UPDATE/DELETE |
| Voice and photo intake | **Built & live**: browser dictation and photo captions work without keys; Whisper and vision with a Groq (or any OpenAI-compatible) key | ASR/vision capacity for 1076 call bursts, or self-hosted models; telephony audio for 1076 calls |
| LLM canonicaliser + dual-key + offline Sentinel | **Built & live** (offline mode in the demo without a key) | LLM provider agreement; dual-key numbers on real tickets |
| Prompt-injection guard | **Built & live** | Red-team review; extend the pattern list from real traffic |
| Gazetteer (75 districts) | **Built** with placeholder LGD codes | Real LGD codes and full block lists |
| Urgency / SLA | **Built (rules)** | Learned model on anonymised 1076 resolution timestamps |
| Deduplication (embeddings + HDBSCAN) | **Built & live** | Hosted BGE-M3; tune the 30-day window per department |
| Resolution integrity, `/track`, citizen confirm/reopen | **Built & live** | OTP to the registered mobile; SMS/IVR notices; reopen escalation matrix |
| Sahayak 24×7 voice helpline (citizen-initiated, browser speech) | **Built & live** (Groq or offline) | 1076 IVR / telephony bridge so feature-phone callers reach the same agent; self-hosted Hindi ASR/TTS; department-approved guidance text |
| Dashboard, heatmap, Hindi briefing, eval, cost meter | **Built & live** | NIC SSO; Jansunwai write-back API |
| YAML domain adapter | **Built (1076 ↔ Tourism live switch)** | Onboarding workshops with each department's nodal team |
