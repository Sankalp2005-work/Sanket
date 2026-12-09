# SANKET — MASTER IMPLEMENTATION PLAYBOOK

**Structured AI for Natural-language Knowledge Extraction & Triage**
*"Har complaint ek signal hai — SANKET usse samajhta hai."*

Prepared for: AI Kaushal Hackathon 2026 (InMobi + Government of Uttar Pradesh)
Execution target: Google Antigravity, phase-by-phase
Document type: Implementation blueprint and copy-paste prompt library (no application code is written in this document)

---

## HOW TO USE THIS PLAYBOOK

1. Read **Part A** once, in full, before starting Phase 0. It is the shared context every phase assumes.
2. Open **Part B**, find **Phase 0**, copy the contents of its "Antigravity Master Prompt" code block, and paste it into Google Antigravity exactly as written.
3. Let Antigravity inspect, implement, and self-test the phase.
4. Walk through that phase's **Testing Checklist** and **Acceptance Criteria** yourself before moving on. Do not trust a phase is done because Antigravity says so — verify it.
5. Read Antigravity's **Completion Report** (format specified per phase) and file it mentally — later phases refer back to what earlier phases actually built, not what they were supposed to build.
6. Repeat for Phase 1, Phase 2, ... Phase 19, in order. Do not skip ahead. Phases are ordered so that each one only depends on phases before it.
7. Use **Part C** on demo day as your run-of-show.
8. Use **Part D** the night before judging as your final go/no-go gate.

Every Antigravity Master Prompt is self-contained: it restates the project, the architecture decided so far, and the specific phase scope, so that it can be pasted into a **fresh** Antigravity conversation if your session resets, without losing context.

---

## TABLE OF CONTENTS

**PART A — PROJECT EXECUTION OVERVIEW**
- A1. Project Overview
- A2. Final Product Vision
- A3. Complete Feature Inventory
- A4. Functional Requirements
- A5. Non-Functional Requirements
- A6. Technology Stack & Justification
- A7. System Architecture
- A8. Frontend/Backend Architecture
- A9. Database Architecture
- A10. AI Architecture
- A11. External Dependencies
- A12. Environment Requirements
- A13. Development Prerequisites
- A14. Phase Dependency Map

**PART B — PHASE-WISE IMPLEMENTATION PLAN**
- Phase 0 — Repository Inspection & Project Planning
- Phase 1 — Project Foundation
- Phase 2 — UI Foundation & Design System
- Phase 3 — Database & Data Models
- Phase 4 — Core Grievance Intake (Text)
- Phase 5 — PII Redaction
- Phase 6 — AI Canonicalisation & Extraction
- Phase 7 — Urgency, SLA & Routing Engine
- Phase 8 — Officer Dashboard
- Phase 9 — Duplicate Detection
- Phase 10 — District Analytics & Heatmap
- Phase 11 — Hindi Daily Briefing
- Phase 12 — Voice Intake
- Phase 13 — Image Intake
- Phase 14 — Zero-Code Domain Adapter
- Phase 15 — Evaluation Harness
- Phase 16 — Observability & Cost Monitoring
- Phase 17 — Responsible AI & Security Validation
- Phase 18 — Integration Testing & Demo Preparation
- Phase 19 — Deployment & Production Readiness

**PART C — LIVE DEMONSTRATION PLAN**

**PART D — FINAL VALIDATION**
- D1. Project-Wide Acceptance Checklist
- D2. Feature-to-Phase Traceability Matrix
- D3. API Testing Checklist
- D4. Security Checklist
- D5. Responsible AI Checklist
- D6. Performance Checklist
- D7. Deployment Checklist
- D8. Hackathon Demonstration Checklist
- D9. Known Limitations & Production-Readiness Gaps
- D10. Final GO / NO-GO Checklist

---

# PART A — PROJECT EXECUTION OVERVIEW

## A1. Project Overview

SANKET is a universal multimodal intake, triage, and routing engine for citizen grievances. It is being built for the AI Kaushal Hackathon 2026 under the "Universal Intake, Triage & Routing Engine" use case issued by the CM Office and the IT & Electronics Department of Uttar Pradesh.

The problem it targets: UP's CM Helpline 1076 and the Jansunwai portal receive hundreds of thousands of grievances every month across 75 districts. Routing today is manual, there is no systemic visibility into recurring problems or seasonal spikes, citizens write in Hindi, Awadhi, and Bhojpuri with no unified intake path, and a misrouted grievance costs a citizen 15+ extra days. The same shape of problem — unstructured citizen input that needs to be sorted, prioritised, and sent to the right desk — recurs in other departments (Tourism, Health, etc.), which is why SANKET is built as one reusable pipeline rather than a single-department tool.

SANKET accepts three input modes — typed text (Hindi/English/Urdu), voice notes (Awadhi/Bhojpuri/Hindi), and photos of civic issues — and converts each into a structured, validated `GrievanceObject` carrying department, district/block, category, urgency, SLA estimate, and a per-field confidence score. Below a calibrated confidence threshold, the system abstains and routes the case to a human reviewer instead of guessing. This document is the execution plan for building that system as a working MVP inside a 24-hour hackathon window, using Google Antigravity as the implementation agent.

## A2. Final Product Vision

At the end of the build, SANKET must be a live, demo-able web application with:

- A citizen-facing **Intake Interface** accepting Hindi/English text, a recorded or uploaded Awadhi/Bhojpuri voice note, and an uploaded civic-issue photo, each producing a routed ticket with a visible confidence score and SLA estimate.
- A pipeline that silently redacts PII (Aadhaar numbers, phone numbers, names) from every input **before** it reaches any external LLM or vision API.
- An **Officer Dashboard** showing a prioritised queue, routing reasons in plain language, a human override control with mandatory reason capture, and a duplicate-cluster indicator ("47 similar complaints merged").
- A **district heatmap and insights view** showing complaint density across a demo set of UP districts, category trends, backlog bars, and a spike alert.
- An auto-generated **Hindi daily briefing** summarising the day's grievance load for a department head.
- A **zero-code domain adapter**: a YAML file switch that retargets the entire pipeline from CM Helpline 1076 grievance taxonomy to UP Tourism complaint taxonomy, with no code deployment, demonstrated live.
- A live **evaluation scorecard** reporting top-1/top-3 routing accuracy, coverage-at-precision, urgency MAE, cluster purity, p95 latency, and cost per 1,000 complaints against a 150-case hand-labelled gold set, compared against a keyword-router baseline.
- An **immutable audit log** of every routing decision (model version, timestamp, confidence, reason), visible to officers, never editable.
- A documented, defensible **Responsible AI posture**: no auto-closure of grievances, ever; confidence never hidden; abstention instead of silent misrouting; language- and district-wise accuracy reporting.

## A3. Complete Feature Inventory

| # | Feature | MVP / Advanced / Future |
|---|---|---|
| 1 | Hindi/English/Urdu text intake | MVP |
| 2 | PII redaction (Aadhaar, phone, name) pre-LLM | MVP |
| 3 | LLM canonicalisation into Pydantic `GrievanceObject` | MVP |
| 4 | Department/category/subcategory classification | MVP |
| 5 | District/block mapping to UP LGD codes | MVP (demo subset: 5 districts) |
| 6 | Per-field confidence scoring | MVP |
| 7 | Urgency scoring (1–5) + SLA estimate | MVP |
| 8 | Confidence-gated abstention → human review queue | MVP |
| 9 | Written routing reasons | MVP |
| 10 | Officer dashboard: queue, filters, detail view | MVP |
| 11 | Human override with mandatory reason | MVP |
| 12 | Immutable audit log | MVP |
| 13 | Duplicate detection (BGE-M3 embeddings) | MVP |
| 14 | Geo-temporal clustering (HDBSCAN) | MVP |
| 15 | Master ticket with duplicate count | MVP |
| 16 | District heatmap | MVP (demo subset: 5 districts) |
| 17 | Category trend / backlog visualisation | MVP |
| 18 | Spike detection alert | MVP (rule-based threshold) |
| 19 | Hindi daily briefing generation | MVP |
| 20 | Voice intake (Awadhi/Bhojpuri/Hindi ASR) | MVP (1 dialect path demoed live, others pre-seeded) |
| 21 | Image intake (civic-issue vision tagging) | MVP (1 category path demoed live) |
| 22 | Zero-code YAML domain adapter (1076 ↔ UP Tourism) | MVP — core differentiator |
| 23 | Evaluation harness (150 gold cases, pytest) | MVP — core differentiator |
| 24 | Live evaluation scorecard in UI | MVP |
| 25 | Keyword-router baseline for comparison | MVP |
| 26 | Langfuse tracing on every LLM call | MVP |
| 27 | Cost-per-1000-complaints meter (measured, not estimated) | MVP |
| 28 | Language-wise and district-wise accuracy breakdown | MVP |
| 29 | One-command demo seed script | MVP |
| 30 | 75-district full rollout | Future (config-only change, not rebuilt here) |
| 31 | Real 1076/Jansunwai write-back API integration | Future (needs government API access) |
| 32 | Live telephony (IVR) integration | Future |
| 33 | Mobile app | Future |
| 34 | Multi-tenant authentication / RBAC | Future |
| 35 | Fine-tuned custom domain models | Future |

## A4. Functional Requirements

- FR1: The system shall accept grievance text in Hindi (Devanagari script) and English (Latin script) via a web form, and detect script/language automatically.
- FR2: The system shall redact Aadhaar numbers, phone numbers, and personal names from raw input before any text leaves the system boundary to an external LLM/vision API.
- FR3: The system shall extract a structured `GrievanceObject` (department, category, subcategory, district, block, urgency, SLA, per-field confidence) from redacted input using an LLM with a strictly validated Pydantic schema.
- FR4: The system shall reject or repair malformed LLM output using schema validation with at least one retry, and shall never silently pass through invalid data.
- FR5: The system shall compute an urgency score (1–5) and an SLA-day estimate for every grievance.
- FR6: The system shall compare the overall confidence of a routing decision against a configurable threshold; below threshold, the system shall abstain from auto-routing and place the case in a human review queue with a written reason for the abstention.
- FR7: The system shall generate a short, human-readable routing reason for every routed or abstained case.
- FR8: The system shall persist every grievance, its extracted fields, its routing decision, and its confidence scores in PostgreSQL.
- FR9: The system shall provide an officer-facing dashboard listing grievances filterable by department, district, urgency, and date, each showing a confidence indicator.
- FR10: The system shall allow an officer to override the department/category of any grievance, and shall require a reason to be selected or entered before the override is saved.
- FR11: The system shall write an immutable audit record for every state change on a grievance (creation, AI routing, abstention, officer override), including model version, timestamp, and confidence at the time.
- FR12: The system shall never automatically close a grievance; closure is always a human action.
- FR13: The system shall compute multilingual embeddings for every grievance and cluster near-duplicate grievances using similarity + geo-temporal proximity, producing a master ticket with a duplicate count.
- FR14: The system shall provide a district-level heatmap of complaint density and a weekly top-category panel.
- FR15: The system shall detect and surface a "spike" when a district/category/time-window combination exceeds a configurable threshold.
- FR16: The system shall generate a Hindi-language daily briefing summarising department-wise load, top categories, emerging issues, and backlog.
- FR17: The system shall accept an uploaded or recorded voice note, transcribe it to text (with a visible transcription confidence), and feed the transcript into the same text pipeline (FR1–FR11).
- FR18: The system shall accept an uploaded photo of a civic issue, tag it with evidence labels via a vision LLM, and feed the tags into the grievance pipeline; low-confidence image tags shall route to human review rather than auto-close.
- FR19: The system shall support switching its department taxonomy, routing rules, and category labels via a YAML configuration file, with no code change and no redeploy, and shall validate the YAML before accepting the switch.
- FR20: The system shall maintain a 150-case hand-labelled gold evaluation set and shall be able to compute and display top-1/top-3 accuracy, coverage-at-precision, urgency MAE, cluster purity, p95 latency, and cost-per-1000 on demand.
- FR21: The system shall trace every LLM/vision/ASR call (model, tokens, latency, cost) for observability and shall expose an aggregate cost meter.

## A5. Non-Functional Requirements

- NFR1 (Latency): p95 latency from text submission to routing decision shall be under 2.5 seconds for text intake.
- NFR2 (Accuracy): Department routing top-1 accuracy shall reach at least 85% and top-3 at least 95% on the gold set; the keyword baseline (~40–45%) shall remain visible for contrast.
- NFR3 (Precision over coverage): Auto-route coverage shall be reported at a fixed precision threshold (target: 55–65% coverage at ≥95% precision; stretch target 62% at 96%), never the reverse.
- NFR4 (Availability for demo): The system shall run reliably end-to-end on a single demo machine/environment with no live network dependency that is not pre-verified the morning of the demo.
- NFR5 (Security): No API keys shall ever be present in frontend bundles or client-visible network calls; all secrets live server-side via environment variables.
- NFR6 (Data protection): No real citizen PII shall exist anywhere in demo data; all PII in the pipeline is synthetic or redacted.
- NFR7 (Auditability): Every routing decision must be reconstructable after the fact from the audit log alone.
- NFR8 (Modularity): Intake, PII redaction, canonicalisation, deduplication, routing, and presentation layers shall be independently replaceable services/modules, not entangled in one file.
- NFR9 (Equity): Accuracy and coverage metrics shall be computable broken down by language (Hindi/Awadhi/Bhojpuri) and by district, not only in aggregate.
- NFR10 (Cost visibility): Cost per 1,000 complaints shall be a measured value from traced API usage, not a static assumption, by the time Phase 16 is complete.
- NFR11 (Resilience): Failure of any external API (ASR, vision, LLM) shall degrade gracefully (clear error state + human-queue fallback), never crash the pipeline or silently drop a citizen's submission.

## A6. Technology Stack & Justification

| Layer | Choice | Why |
|---|---|---|
| Frontend | Next.js (React, TypeScript) | Server-rendered dashboard performance, file-based routing speeds up a 24h build, large ecosystem of chart/map components (Leaflet, Recharts) |
| Backend / API | Python + FastAPI | Native Pydantic support (needed for `GrievanceObject` schema validation), async I/O for calling ASR/vision/LLM APIs concurrently, fastest path to typed, validated endpoints |
| Primary database | PostgreSQL | Relational integrity for grievances/departments/districts/audit logs; mature, well-understood under hackathon time pressure |
| Vector storage | pgvector extension on the same PostgreSQL instance | Avoids standing up a second database for embeddings; keeps relational + vector data joinable in one query for dedup and dashboard queries |
| Async queue | Redis | Lightweight queue for intake jobs (ASR/vision/LLM calls are I/O-bound and should not block the request thread) |
| ASR (voice) | Whisper large-v3 (primary), AI4Bharat IndicConformer (dialect fallback/comparison) | Whisper has strong general Hindi support; IndicConformer is purpose-built for Indian languages/dialects and is the fallback path for Awadhi/Bhojpuri where Whisper degrades |
| Dialect normalisation | Lightweight post-ASR text normaliser (rule-based + LLM-assisted) | Awadhi/Bhojpuri transcripts need light normalisation toward standard Hindi vocabulary before canonicalisation for better extraction accuracy |
| Vision tagging | Qwen2.5-VL (vision-language model) | Strong at structured evidence tagging from a single photo ("unfinished_construction", "no_roof") without needing a custom-trained detector |
| LLM canonicalisation | Configurable LLM API behind a thin provider-abstraction layer (e.g., Anthropic Claude or an equivalent instruction-following model), called only with redacted text | Keeps the team free to swap providers under hackathon pricing/availability constraints without touching pipeline code; Pydantic schema + strict JSON mode is what actually guarantees structure, not the specific vendor |
| Embeddings (dedup) | BGE-M3 (multilingual) | Single embedding model covering Hindi/English/dialect text well, needed for cross-lingual duplicate matching |
| Clustering | HDBSCAN (+ geo-temporal pre-filtering) | Density-based clustering needs no pre-set cluster count, matches the real shape of "N complaints about one handpump" |
| Urgency/SLA model | LightGBM, trained on labelled/synthetic grievance features; rule-based fallback if training data is too thin at demo time | Fast to train on tabular + text-derived features within hackathon time; rule-based fallback keeps the feature demoable even if the model underperforms |
| Routing/abstention | Deterministic rule engine (jurisdiction + taxonomy) + confidence threshold gate | Routing must be explainable; a black-box classifier alone cannot produce the "written reason" requirement |
| Observability | Langfuse | Purpose-built for LLM call tracing, token/cost capture, and latency — directly answers the cost-per-1000 and p95-latency requirements |
| Testing | pytest | Standard, integrates cleanly with the gold-set evaluation harness |
| Maps | Leaflet (via react-leaflet) | Lightweight, works offline with a static UP district GeoJSON — no dependency on a paid maps API for the demo |
| Charts | Recharts | Simple, themeable bar/line charts for backlog and trend panels |

## A7. System Architecture

```
                         ┌─────────────────────────────┐
                         │        INTAKE LAYER          │
                         │  Text | Voice | Photo         │
                         └──────────────┬────────────────┘
                                        │
                              (async job via Redis)
                                        │
                         ┌──────────────▼────────────────┐
                         │      PROCESSING LAYER          │
                         │  1. PII Redactor (pre-LLM)     │
                         │  2. ASR + Dialect Normaliser    │
                         │     (voice path only)           │
                         │  3. Vision Tagger (photo path)  │
                         │  4. LLM Canonicaliser           │
                         │     → GrievanceObject (Pydantic)│
                         │  5. Deduplicator (BGE-M3 +      │
                         │     HDBSCAN)                    │
                         │  6. Urgency + SLA Model          │
                         │  7. Router + Abstention Gate     │
                         └──────────────┬────────────────┘
                                        │
                         ┌──────────────▼────────────────┐
                         │        STORAGE LAYER           │
                         │  PostgreSQL + pgvector          │
                         │  Redis (queue)                  │
                         │  Immutable audit_log table      │
                         └──────────────┬────────────────┘
                                        │
                         ┌──────────────▼────────────────┐
                         │        OUTPUT LAYER            │
                         │  Officer Dashboard (Next.js)    │
                         │  District Heatmap               │
                         │  Hindi Daily Briefing            │
                         │  Eval Scorecard                  │
                         │  Domain Adapter (YAML switch)    │
                         └─────────────────────────────────┘
                                        │
                         ┌──────────────▼────────────────┐
                         │        OBSERVABILITY            │
                         │  Langfuse traces | pytest eval  │
                         │  Cost meter                      │
                         └─────────────────────────────────┘
```

Key design principles:
- **Confidence-gated, not confidence-decorated.** Every downstream decision checks a real confidence value before acting; confidence is never computed after the fact to justify a decision already made.
- **Audit-first.** No write to a grievance's routing state happens without a corresponding audit log write in the same transaction.
- **Domain-agnostic core.** The canonicaliser, router, and dashboard read department/category taxonomy from configuration (YAML), never from hardcoded string literals, so the 1076 → UP Tourism switch is a data change, not a code change.
- **PII never crosses the external-API boundary.** Redaction is a hard gate before any network call to an LLM, vision, or ASR provider that is not self-hosted.

## A8. Frontend/Backend Architecture

**Frontend (Next.js, TypeScript):**
- `app/intake` — citizen-facing intake form (text/voice/photo), live processing status, result card.
- `app/dashboard` — officer queue, filters, detail panel, override modal, audit history view.
- `app/heatmap` — district map, category trends, backlog chart, spike alerts, Hindi briefing panel.
- `app/eval` — live scorecard (accuracy, coverage, urgency MAE, cluster purity, p95 latency, cost).
- `app/admin/domain` — domain adapter switcher (select/upload YAML, preview, confirm switch).
- Shared component library: status badges, confidence bars, urgency chips, loading/error/empty states — built once in Phase 2, reused everywhere after.
- All data access goes through a typed API client hitting the FastAPI backend; no direct DB access from the frontend; no provider API keys ever shipped to the browser.

**Backend (FastAPI, Python):**
- `api/intake` — `POST /grievances/text`, `POST /grievances/voice`, `POST /grievances/photo`.
- `api/grievances` — `GET /grievances`, `GET /grievances/{id}`, `PATCH /grievances/{id}/override`.
- `api/dedup` — `GET /clusters`, `GET /clusters/{id}`.
- `api/analytics` — `GET /districts/heatmap`, `GET /analytics/trends`, `GET /analytics/briefing`.
- `api/eval` — `GET /eval/scorecard`, `POST /eval/run`.
- `api/admin` — `GET /admin/domain-config`, `POST /admin/domain-config/switch`.
- `services/` — one module per processing-layer component (pii_redactor, asr, vision_tagger, canonicaliser, deduplicator, urgency_model, router), each independently testable and independently swappable.
- `models/` — Pydantic schemas (request/response + the `GrievanceObject` itself) and SQLAlchemy ORM models, kept in separate files to avoid conflating the API contract with the storage model.

## A9. Database Architecture

Core tables (PostgreSQL, with pgvector extension enabled):

- `departments` (id, name, code, taxonomy_version, domain) — domain-scoped so 1076 and UP Tourism department sets coexist.
- `districts` (id, name, lgd_code, state) and `blocks` (id, district_id, name, lgd_code).
- `grievances` (id, ticket_id, raw_text_redacted, input_mode [text/voice/photo], language, department_id, category, subcategory, district_id, block_id, urgency_score, sla_days, status [auto_routed/abstained/overridden/closed], created_at).
- `grievance_field_confidence` (grievance_id, field_name, confidence_value, calibrated_confidence_value).
- `audit_log` (id, grievance_id, action, actor [ai/officer_id], model_version, confidence_at_action, reason, created_at) — append-only, no UPDATE/DELETE grants at the application layer.
- `duplicate_clusters` (id, master_grievance_id, district_id, category, member_count, cluster_quality_score, created_at) and `duplicate_cluster_members` (cluster_id, grievance_id, similarity_score).
- `grievance_embeddings` (grievance_id, embedding vector(1024)) — pgvector column for BGE-M3 output.
- `eval_gold_cases` (id, raw_input, expected_department_id, expected_urgency, expected_district_id, is_duplicate, is_edge_case) and `eval_runs` (id, run_at, top1_accuracy, top3_accuracy, coverage_at_precision, urgency_mae, cluster_purity, p95_latency_ms, cost_per_1000).
- `domain_configs` (id, domain_name, yaml_content, is_active, activated_at).

Migrations are managed incrementally per phase (Phase 3 establishes the baseline schema; later phases add tables only as that phase needs them — no phase should pre-create tables for a feature it does not implement).

## A10. AI Architecture

- **PII Redactor**: regex + lightweight NER pass for Aadhaar (12-digit pattern with checksum awareness), phone numbers (Indian mobile patterns), and names (NER model or LLM-assisted entity tagging), executed in-process before any external call.
- **ASR + Normaliser**: Whisper large-v3 as default; IndicConformer path available for dialect-heavy audio; a post-ASR normalisation pass maps known Awadhi/Bhojpuri vocabulary toward standard Hindi terms the canonicaliser has seen more of, with a visible transcription confidence carried forward.
- **Vision Tagger**: Qwen2.5-VL produces a structured tag list (issue type, location hints, evidence descriptors) from a single photo; tags below a confidence floor are marked `uncertain` and forced to human review.
- **LLM Canonicaliser**: single LLM call per grievance, given redacted text (+ voice transcript or image tags where applicable) and the active domain's taxonomy, constrained to emit JSON matching the `GrievanceObject` Pydantic schema; invalid JSON triggers one repair retry before falling back to abstention.
- **Deduplicator**: BGE-M3 embedding of the canonicalised grievance text, pgvector similarity search restricted to the same district/category and a rolling time window, HDBSCAN clustering on the filtered candidate set.
- **Urgency/SLA Model**: LightGBM classifier/regressor over text-derived and categorical features; a documented rule-based fallback (keyword + category severity table) is implemented first and kept live if the trained model is not ready or is unstable by demo time.
- **Router + Abstention Gate**: deterministic jurisdiction mapping (department × district → responsible desk) combined with the overall confidence score; below threshold → abstain with a written reason; above threshold → auto-route with a written reason. The threshold and taxonomy are both read from the active domain's YAML config.

## A11. External Dependencies

| Dependency | Purpose | Risk | Fallback |
|---|---|---|---|
| LLM API (canonicalisation) | Structured extraction | Rate limit / outage / cost | Cached responses for demo script inputs; abstain-all fallback mode |
| Whisper / IndicConformer | ASR | Dialect accuracy gap, GPU availability | Pre-recorded transcript fallback for demo; visible confidence makes low-accuracy cases abstain correctly |
| Qwen2.5-VL (vision) | Image tagging | API availability, ambiguous photos | Pre-seeded tag set for the demo photo category; uncertain tags route to human review |
| BGE-M3 | Embeddings | Local inference load | Can run on CPU for demo volume (~1,500 complaints) |
| CPGRAMS / Jansunwai / UP LGD / data.gov.in | Reference taxonomy & district/block codes, training text | Public page structure changes | Data pulled and cached once during Phase 0/3, not re-fetched live during demo |
| Langfuse | Observability | Account/API key setup | Local trace logging fallback if cloud account is unavailable |

## A12. Environment Requirements

- Node.js 20+ and npm/pnpm for the Next.js frontend.
- Python 3.11+ for the FastAPI backend.
- PostgreSQL 15+ with the `pgvector` extension installed and enabled.
- Redis 7+ for the intake queue.
- `.env` files (never committed) for: LLM API key, ASR provider key (if hosted), vision API key, Langfuse keys, database URL, Redis URL — all read server-side only.
- GPU access is optional, not required: Whisper/BGE-M3/vision calls may run against hosted APIs for the hackathon build; local GPU inference is an optimisation, not a dependency.

## A13. Development Prerequisites

Before Phase 0 begins, the team should already have (per the brief's "research, not solution building" principle):
- The 150-case gold evaluation set drafted (even if not yet perfectly balanced).
- Reference district/block LGD codes for the 5 demo districts.
- The Jansunwai department taxonomy for the 6 demo departments, and a draft UP Tourism taxonomy for the domain-switch demo.
- 10–15 self-recorded Awadhi/Bhojpuri audio clips.
- A handful of self-captured civic-issue photos.
- API keys for the chosen LLM, ASR, and vision providers, provisioned and tested with a single manual call outside the app.

## A14. Phase Dependency Map

```
Phase 0 (Inspection/Planning)
   └─ Phase 1 (Foundation: FE+BE+DB+health checks)
         └─ Phase 2 (UI Design System)              Phase 3 (DB Schema & Models)
               │                                            │
               └───────────────┬────────────────────────────┘
                                ▼
                      Phase 4 (Core Text Intake)
                                │
                      Phase 5 (PII Redaction)  ← must precede Phase 6
                                ▼
                      Phase 6 (AI Canonicalisation)
                                ▼
                      Phase 7 (Urgency/SLA/Routing + Abstention)
                                ▼
                      Phase 8 (Officer Dashboard)
                                │
              ┌─────────────────┼─────────────────┐
              ▼                 ▼                 ▼
      Phase 9 (Dedup)   Phase 10 (Heatmap)   Phase 11 (Hindi Briefing)
              │                 │                 │
              └─────────────────┴─────────────────┘
                                ▼
              ┌─────────────────┬─────────────────┐
              ▼                 ▼
      Phase 12 (Voice Intake)   Phase 13 (Image Intake)
              └─────────────────┴─────────────────┘
                                ▼
                      Phase 14 (Domain Adapter)
                                ▼
                      Phase 15 (Evaluation Harness)
                                ▼
                      Phase 16 (Observability & Cost)
                                ▼
                      Phase 17 (Responsible AI & Security Validation)
                                ▼
                      Phase 18 (Integration Testing & Demo Prep)
                                ▼
                      Phase 19 (Deployment & Production Readiness)
```

Notes on the dependency map: Phase 5 (PII redaction) is a hard prerequisite for Phase 6 because the "redact before external AI" rule is non-negotiable — Antigravity must not be allowed to build Phase 6 against raw, unredacted text even temporarily. Phases 9, 10, and 11 can be built in any order relative to each other once Phase 8 exists, since they all read from the same grievance store but do not depend on each other. Phases 12 and 13 both feed into the Phase 4–7 pipeline rather than replacing it, which is why they are sequenced after the core pipeline and dashboard are proven, not before.


---

# PART B — PHASE-WISE IMPLEMENTATION PLAN

---

## Phase 0 — Repository Inspection & Project Planning

### A. Objective
Before any code is written, establish ground truth about the current state of the workspace, confirm the architecture from Part A is workable in this environment, and produce a concrete file/folder plan so every later phase has a stable structure to build into.

### B. Prerequisites
None — this is the first phase. The gold evaluation set, LGD codes, taxonomy drafts, and API keys described in A13 should exist outside the repo already.

### C. Expected Outcome
A written inspection report of the current workspace (even if empty), a confirmed top-level folder structure for frontend/backend/shared config, a confirmed list of provider API keys available, and an explicit go/no-go on the technology choices in A6 given what is actually available in this environment (e.g., if PostgreSQL/pgvector cannot be installed, this phase is where that is discovered and a fallback is decided — not Phase 6).

### D. Antigravity Master Prompt

```
You are working on SANKET (Structured AI for Natural-language Knowledge
Extraction & Triage), a universal multimodal grievance intake, triage, and
routing engine being built for a 24-hour hackathon (AI Kaushal Hackathon
2026, InMobi + Government of Uttar Pradesh). This is PHASE 0 of a 20-phase
build (Phase 0 through Phase 19). Do not implement any feature yet.

PROJECT CONTEXT (for your reference in every phase):
SANKET accepts Hindi/English/Urdu text, Awadhi/Bhojpuri/Hindi voice notes,
and civic-issue photos, redacts PII before any external AI call, extracts a
structured GrievanceObject via an LLM (department, category, district/block,
urgency, SLA, per-field confidence), routes it or abstains to a human queue
below a confidence threshold, detects duplicates via embeddings + clustering,
shows everything on an officer dashboard with override + audit log, and can
switch its entire department taxonomy via a YAML "domain adapter" with no
code change. Planned stack: Next.js + TypeScript frontend, Python + FastAPI
backend, PostgreSQL + pgvector, Redis queue, Whisper/IndicConformer for ASR,
Qwen2.5-VL for vision tagging, BGE-M3 embeddings, HDBSCAN clustering,
LightGBM for urgency/SLA, Langfuse for observability, pytest for evaluation.

YOUR TASK FOR PHASE 0 ONLY:
1. Inspect the current workspace from the root directory down. Report
   exactly what already exists: files, folders, package manifests,
   lockfiles, any partial frontend/backend code, any database or config
   files. Do not assume it is empty — check first.
2. If anything already exists, determine whether it is reusable toward the
   SANKET architecture described above, or whether it is unrelated/stale.
   Do not delete or overwrite anything you find without explicitly listing
   it in your report first.
3. Verify what is actually installable/runnable in this environment: Can
   you install Node.js 20+/npm? Can you install Python 3.11+? Can you
   install and run PostgreSQL with the pgvector extension? Can you install
   and run Redis? Report pass/fail for each with the exact error if one
   fails.
4. If PostgreSQL+pgvector is not installable here, propose the closest
   available fallback (e.g., SQLite for relational data with a separate
   in-process vector index such as FAISS or a plain numpy cosine-similarity
   fallback for embeddings) and clearly flag this as a deviation from the
   plan that the human must approve before Phase 3 begins.
5. Propose a top-level folder structure, for example:
   /frontend (Next.js app)
   /backend (FastAPI app, with /backend/app/api, /backend/app/services,
      /backend/app/models)
   /backend/migrations
   /config (domain adapter YAML files)
   /eval (gold dataset, eval harness)
   /scripts (demo seed script)
   Do not create all these folders yet if Phase 1 is meant to do that —
   only create a structure now if nothing exists and an empty skeleton
   would help, and say explicitly what you created versus what you only
   proposed.
6. Confirm which LLM, ASR, and vision provider environment variables are
   expected (do NOT ask for or print actual key values) and note which are
   present vs missing as environment variables in this workspace.
7. Produce a short risk list: anything in Part A's technology stack that
   you believe will NOT work smoothly in this specific environment, with a
   concrete fallback for each.
8. Do not write any application logic, API route, database schema, or UI
   component in this phase. This phase is inspection and planning only.

Report honestly. If something cannot be verified (e.g., no network access
to test an external API), say so explicitly rather than assuming it works.
```

### E. Expected Files
- A written inspection report (can be the chat response itself, or a committed `PHASE_0_INSPECTION_REPORT.md` if the workspace already has a docs convention).
- Possibly an empty top-level folder skeleton (`/frontend`, `/backend`, `/config`, `/eval`, `/scripts`) — only if nothing existed before.
- No application code, schema, or config content yet.

### F. Testing Checklist
- [ ] Confirm the report lists every top-level file/folder that existed before Phase 0 ran.
- [ ] Confirm Node.js, Python, PostgreSQL+pgvector, and Redis install status were each explicitly checked and reported (not assumed).
- [ ] If any fallback was proposed (e.g., SQLite instead of PostgreSQL), confirm it is clearly flagged, not silently adopted.
- [ ] Confirm no source files were deleted or overwritten without being listed first.

### G. Acceptance Criteria
- A complete, honest inspection report exists.
- Every technology in A6 has a confirmed "works here" / "does not work here, fallback = X" status.
- A folder structure is agreed (even if not yet created) that Phase 1 can build into without ambiguity.
- No functional code has been written.

### H. Common Failure Scenarios
- **PostgreSQL/pgvector unavailable in this environment** → Fallback: SQLite + FAISS/numpy cosine similarity; flag to human, revisit in Phase 3.
- **No GPU and hosted ASR/vision API unavailable** → Fallback: plan for pre-recorded transcript/tag fixtures for the demo, documented now so Phase 12/13 aren't surprised later.
- **Antigravity assumes an empty repo and starts scaffolding anyway** → Stop it: re-run inspection explicitly before allowing any file creation.

### I. Completion Report Format
Antigravity must report: workspace contents found; reusability decision per existing item; pass/fail per required technology with fallback where failed; proposed (and, if created, actual) folder structure; environment variables confirmed present vs missing (names only); risk list with fallbacks; explicit confirmation that no application code was written; whether Phase 1 can start immediately or requires a human decision first (e.g., approving a fallback stack).

---

## Phase 1 — Project Foundation

### A. Objective
Stand up the actual frontend and backend skeletons, folder structure, environment configuration, database connection, and a working health-check endpoint connecting both, so every later phase has a running application to build into rather than starting cold each time.

### B. Prerequisites
Phase 0 complete: workspace inspected, technology choices confirmed (or fallbacks approved), folder structure agreed.

### C. Expected Outcome
A Next.js app and a FastAPI app both run locally. The frontend can call a backend `/health` endpoint and render its result. The backend can connect to the database (PostgreSQL+pgvector, or the approved fallback) and to Redis, and `/health` reports both connections as healthy. `.env` files exist with placeholders for every required secret, are git-ignored, and no secret is referenced from frontend code.

### D. Antigravity Master Prompt

```
Continuing SANKET (see Phase 0 context: multimodal grievance intake/triage/
routing engine, Next.js+TypeScript frontend, Python+FastAPI backend,
PostgreSQL+pgvector (or the fallback approved in Phase 0), Redis queue).
This is PHASE 1 of 20. Phase 0 has already inspected the workspace and
agreed the folder structure and technology stack (re-inspect current state
before changing anything — do not assume your own memory of Phase 0 is
still accurate if this is a fresh session).

YOUR TASK FOR PHASE 1 ONLY — PROJECT FOUNDATION:
1. Re-inspect the current workspace state first. Reuse anything usable from
   Phase 0's output.
2. Set up the backend: a FastAPI application under /backend with the
   package layout /backend/app/api, /backend/app/services,
   /backend/app/models, /backend/app/core (for config/db/redis clients).
   Add a GET /health endpoint that checks: (a) the FastAPI process is up,
   (b) a database connection can be opened and a trivial query executed,
   (c) a Redis connection can be opened and a PING succeeds. Return a JSON
   object with per-component status, not just a blanket 200 OK.
3. Set up the frontend: a Next.js (TypeScript) application under /frontend
   with a minimal home page that calls the backend's /health endpoint via a
   typed API client (a single fetch wrapper, not ad-hoc fetch calls
   scattered around) and displays the three component statuses.
4. Create /backend/.env.example and /frontend/.env.example listing every
   required environment variable name with a placeholder value and a
   one-line comment on what it is for: DATABASE_URL, REDIS_URL, LLM_API_KEY,
   ASR_API_KEY (if applicable), VISION_API_KEY (if applicable),
   LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY. Do NOT put real secret values
   in any committed file. Ensure .env is listed in .gitignore for both
   frontend and backend.
5. Confirm no provider API key is ever referenced in any frontend
   (client-side) code path — all external API calls happen from the
   backend only.
6. Wire up database connectivity using the approach agreed in Phase 0
   (PostgreSQL+pgvector via SQLAlchemy, or the approved fallback). Do NOT
   create the grievance/department/district schema yet — that is Phase 3.
   For Phase 1, a connection pool and a single trivial health-check query
   is sufficient.
7. Wire up Redis connectivity with a simple client wrapper used by the
   /health check. Do not implement the actual intake queue yet — that
   belongs to Phase 4 onward.
8. Add a root README.md (or update the existing one) documenting: how to
   install dependencies, how to copy .env.example to .env, how to run the
   backend (uvicorn) and frontend (npm/pnpm dev) locally, and what /health
   should return when everything is working.
9. Run the backend and frontend locally yourself and verify /health
   actually returns healthy status for all three components (or honestly
   reports which one is not configured yet, e.g., missing real .env values
   in this sandboxed environment — that is expected and fine, just report
   it clearly rather than claiming full success).
10. Do not implement any grievance-specific feature, UI screen beyond the
    health check, or AI integration in this phase.

Report exactly what you created/modified, what you verified by actually
running it, and what you could not verify (e.g., real DB/Redis instances
not available in this sandbox) versus what passed.
```

### E. Expected Files
- `/frontend` — Next.js app skeleton, home page with health status display, `.env.example`, typed API client module.
- `/backend/app/api` — `health.py` route.
- `/backend/app/core` — `config.py`, `db.py`, `redis_client.py`.
- `/backend/.env.example`, `/frontend/.env.example`, updated `.gitignore`.
- `README.md` with setup/run instructions.

### F. Testing Checklist
- [ ] `uvicorn` starts the backend without error.
- [ ] `GET /health` returns a JSON body with independent status for API, database, and Redis.
- [ ] Frontend dev server starts and renders the health status fetched from the backend (not hardcoded).
- [ ] No API key string appears anywhere under `/frontend` (grep for key env var names in the frontend source).
- [ ] `.env` is excluded from version control; `.env.example` contains no real secrets.

### G. Acceptance Criteria
- Both apps run locally simultaneously.
- `/health` genuinely queries the DB and Redis rather than returning a hardcoded "ok".
- Secrets are server-side only, verified by inspection.
- README is accurate enough that a new developer could start both apps from it alone.

### H. Common Failure Scenarios
- **No real PostgreSQL/Redis instance available in the sandbox** → `/health` should report "not configured" for that component honestly, not fake a healthy response; note this as a known gap for the human to resolve with real infrastructure before Phase 3.
- **CORS blocking frontend→backend calls** → add explicit CORS middleware scoped to the known frontend origin, not a wildcard in anything resembling a production path.
- **Next.js and FastAPI port conflicts** → document the chosen ports clearly in README.

### I. Completion Report Format
Antigravity must report: files created/modified; exact commands used to run backend and frontend; actual `/health` response observed; which components were verified against real infrastructure vs reported as "not configured in this environment"; confirmation no secrets leaked to frontend; whether Phase 2 and Phase 3 can both start from this foundation without changes.

---

## Phase 2 — UI Foundation & Design System

### A. Objective
Build the shared visual language and reusable component set the entire officer-facing and citizen-facing UI will use, so every later frontend phase (4, 8, 10, 11, 12, 13, 14, 15) composes from the same primitives instead of each reinventing buttons, badges, and layout.

### B. Prerequisites
Phase 1 complete: Next.js app running, API client wired, health check working.

### C. Expected Outcome
A working navigation shell (sidebar/topbar) with routes stubbed for Intake, Dashboard, Heatmap, Eval, and Domain Admin (even if pages are placeholders beyond their nav entry), a dark, professional "government-tech" visual theme, and a component library covering: buttons, confidence bar, urgency badge, status chip, loading spinner/skeleton, error banner, empty state, and a basic data table shell — all built once and documented so later phases import them rather than re-implementing.

### D. Antigravity Master Prompt

```
Continuing SANKET (Phase 1 delivered a running Next.js frontend + FastAPI
backend with a working /health check). This is PHASE 2 of 20 — UI FOUNDATION
& DESIGN SYSTEM. Do not implement grievance logic, AI calls, or real data
fetching beyond what already exists (the health check). This phase is about
the shared visual system five later phases will depend on: Intake UI
(Phase 4/12/13), Officer Dashboard (Phase 8), Heatmap (Phase 10), Hindi
Briefing (Phase 11), Eval Scorecard (Phase 15), Domain Adapter admin screen
(Phase 14).

YOUR TASK FOR PHASE 2 ONLY — UI FOUNDATION & DESIGN SYSTEM:
1. Inspect the current /frontend structure from Phase 1 before changing
   anything; reuse the existing app shell and API client.
2. Establish a visual theme appropriate for a professional government
   operations dashboard: dark-mode-first (a dark navy/slate background,
   high-contrast text, restrained accent colour for primary actions, clear
   semantic colours for urgency levels — e.g., calm green/blue for low
   urgency, amber for medium, red for high/critical — and a distinct,
   non-alarming colour for "needs human review / abstained"). Implement
   this as CSS variables/design tokens, not hardcoded hex values scattered
   through components, so the theme can be adjusted once centrally.
3. Build the navigation shell: a persistent sidebar or topbar listing
   Intake, Officer Dashboard, District Heatmap, Hindi Briefing, Evaluation
   Scorecard, and Domain Adapter (admin). Each nav item routes to a page
   that may be a placeholder ("Coming in Phase X") for now except where a
   prior phase already built real content (the health check can live on
   a Status/About page).
4. Build the following reusable components, each in its own file, each
   accepting typed props (no `any`), each with a visible loading state, an
   error state, and an empty state where applicable:
   - Button (primary/secondary/destructive variants)
   - ConfidenceBar (0–100%, colour shifts at configurable thresholds)
   - UrgencyBadge (1–5 scale, colour-coded)
   - StatusChip (auto_routed / abstained / overridden / closed)
   - LoadingSkeleton (generic block skeleton for cards/rows)
   - ErrorBanner (dismissible, accepts a message)
   - EmptyState (icon/text/optional action button)
   - DataTable shell (headers, rows, pagination controls — no real data
     wiring yet beyond accepting props)
5. Make the whole shell responsive down to a reasonable tablet width (this
   is an officer operations tool, not expected to be optimised for small
   phones, but must not visibly break above ~768px width).
6. Document every component's props and usage in a short
   /frontend/COMPONENTS.md so later phases know what already exists before
   building something new that duplicates it.
7. Do not fetch or display any real grievance, department, or district
   data in this phase — placeholders and the existing health check are the
   only real data sources available right now.

Report every component created, the design tokens chosen (colour palette
with hex values and what each semantic colour means), and confirm the app
still builds/runs after your changes.
```

### E. Expected Files
- `/frontend/app/intake`, `/frontend/app/dashboard`, `/frontend/app/heatmap`, `/frontend/app/eval`, `/frontend/app/admin/domain` — route stubs.
- `/frontend/components/` — Button, ConfidenceBar, UrgencyBadge, StatusChip, LoadingSkeleton, ErrorBanner, EmptyState, DataTable.
- `/frontend/styles/tokens.css` (or equivalent) — design tokens.
- `/frontend/COMPONENTS.md`.

### F. Testing Checklist
- [ ] Every nav item routes to a rendering page (placeholder or real).
- [ ] Each shared component renders correctly in isolation with sample props (loading, error, empty, populated states all visibly different).
- [ ] No hardcoded colour literals outside the design-token file for themeable elements.
- [ ] App builds and runs with no console errors introduced by this phase.
- [ ] Layout does not break at common desktop/tablet widths.

### G. Acceptance Criteria
- A coherent, professional visual identity exists and is centrally controlled via tokens.
- All components required by later phases (confidence bar, urgency badge, status chip especially) exist and are documented before those phases begin.
- `COMPONENTS.md` accurately reflects what exists.

### H. Common Failure Scenarios
- **Component library grows ad hoc and inconsistently styled** → enforce token usage, review before marking complete.
- **Antigravity starts building real dashboard logic early ("might as well")** → explicitly stop it; Phase 2 is structure/style only, Phase 8+ wires real data.

### I. Completion Report Format
Antigravity must report: components created with prop signatures; design tokens and their semantic meaning; routes stubbed; confirmation the app builds cleanly; explicit statement that no real grievance data is wired yet; readiness for Phase 3 (parallel) and Phase 4 (depends on both Phase 2 and Phase 3).


---

## Phase 3 — Database & Data Models

### A. Objective
Implement the real relational schema (departments, districts/blocks, grievances, audit log) plus migrations and seed data, giving every later backend phase a stable, versioned data model to read and write against.

### B. Prerequisites
Phase 1 complete (DB connection working via `/health`). Can proceed in parallel with Phase 2.

### C. Expected Outcome
A migrated PostgreSQL (or approved fallback) database containing the core tables from A9 (except embeddings/eval/domain-config tables, which arrive in their owning phases: 9, 15, 14 respectively), seeded with the 6 demo departments, 5 demo districts and their blocks with real UP LGD codes, and an audit log table that the application role cannot UPDATE or DELETE against, only INSERT.

### D. Antigravity Master Prompt

```
Continuing SANKET (Phase 1 gave a working backend with DB connectivity via
/health). This is PHASE 3 of 20 — DATABASE & DATA MODELS. This phase
establishes the core relational schema other phases will build on; do not
add tables owned by later phases (embeddings/pgvector columns belong to
Phase 9, eval_gold_cases/eval_runs belong to Phase 15, domain_configs
belongs to Phase 14) — adding them now is premature and risks schema drift
before those phases define their exact needs.

YOUR TASK FOR PHASE 3 ONLY — DATABASE & DATA MODELS:
1. Inspect the current /backend structure and DB connection setup from
   Phase 1 before changing anything.
2. Set up a migration tool (Alembic, if using SQLAlchemy/PostgreSQL; the
   SQLite-fallback equivalent if Phase 0 approved a fallback stack).
3. Create migrations for these tables only, matching the field list below:
   - departments(id, name, code, domain, taxonomy_version, created_at)
     — "domain" distinguishes e.g. "jansunwai_1076" vs "up_tourism" so
     multiple domains' departments can coexist without deletion when the
     domain adapter (Phase 14) switches.
   - districts(id, name, lgd_code, state, created_at)
   - blocks(id, district_id FK, name, lgd_code, created_at)
   - grievances(id, ticket_id unique, raw_text_redacted, input_mode enum
     [text, voice, photo], language, department_id FK nullable,
     category, subcategory, district_id FK nullable, block_id FK nullable,
     urgency_score nullable, sla_days nullable,
     status enum [pending, auto_routed, abstained, overridden, closed],
     created_at, updated_at)
   - grievance_field_confidence(id, grievance_id FK, field_name,
     confidence_value float, calibrated_confidence_value float nullable,
     created_at)
   - audit_log(id, grievance_id FK, action, actor, model_version nullable,
     confidence_at_action nullable, reason, created_at) — append-only.
4. At the database role/permission level (not just application convention),
   ensure the role the application uses for audit_log has INSERT and
   SELECT privileges only — no UPDATE, no DELETE. If the chosen database
   cannot enforce this at the role level in this environment, implement it
   at minimum as a SQLAlchemy model-level guard that raises if an
   update/delete is attempted on an AuditLog row, and clearly flag that the
   hard DB-level guarantee is a production follow-up (see Phase 19).
5. Write seed data covering: 6 departments under the "jansunwai_1076"
   domain (choose realistic UP department names such as Public Works,
   Health, Water Supply, Electricity, Education, Revenue — confirm against
   whatever taxonomy reference the team has already gathered per A13), 5
   demo districts with real UP LGD codes, and 2–3 blocks per district with
   real LGD codes. Do not invent fictional LGD codes — if exact codes are
   not available in this environment, clearly mark them as PLACEHOLDER and
   flag for the human to replace with verified UP LGD data before the
   demo, rather than silently presenting invented codes as real.
6. Write a seed script (`/backend/scripts/seed_db.py` or similar) that is
   idempotent — running it twice should not duplicate rows.
7. Add basic model-level tests (pytest) confirming: migrations apply
   cleanly to an empty database, seed script populates expected row
   counts, and the audit_log append-only guard actually blocks an
   update/delete attempt.
8. Do not build any API endpoint that writes grievances yet — that is
   Phase 4. This phase only needs the schema, migrations, and seed data to
   exist and be verified.

Report the exact schema created, confirm migrations run cleanly from
empty, confirm seed data row counts, and confirm (or honestly flag as
unverified) the append-only enforcement on audit_log.
```

### E. Expected Files
- `/backend/migrations/` (Alembic versions or equivalent).
- `/backend/app/models/` — `department.py`, `district.py`, `block.py`, `grievance.py`, `grievance_field_confidence.py`, `audit_log.py`.
- `/backend/scripts/seed_db.py`.
- `/backend/tests/test_models.py`, `/backend/tests/test_audit_log_guard.py`.

### F. Testing Checklist
- [ ] Migrations apply cleanly to an empty database.
- [ ] Seed script produces exactly the expected department/district/block counts and is idempotent on re-run.
- [ ] Attempting to UPDATE or DELETE an `audit_log` row fails, verified by an actual test, not just a code comment.
- [ ] Foreign keys (district→block, grievance→department/district/block) enforce referential integrity.

### G. Acceptance Criteria
- Schema matches A9 for the tables owned by this phase.
- Seed data is real (or explicitly flagged placeholder) UP district/block/department data, not fictional.
- Append-only guarantee on `audit_log` is tested, not assumed.

### H. Common Failure Scenarios
- **LGD codes unavailable/unverifiable in this environment** → mark as `PLACEHOLDER_LGD` explicitly in seed data and flag loudly in the completion report; never present guessed codes as verified.
- **Database role permissions can't be restricted in the available environment (e.g., shared hosting)** → fall back to application-level guard and flag the gap for Phase 19 production hardening.

### I. Completion Report Format
Antigravity must report: migrations created; exact seed row counts; which LGD codes are verified vs placeholder; audit-log guard test result; confirmation no grievance-writing API was built in this phase; readiness for Phase 4.

---

## Phase 4 — Core Grievance Intake (Text)

### A. Objective
Implement the first end-to-end slice: a citizen can submit Hindi/English text through the UI, it is stored as a grievance row with a generated ticket ID, and it appears retrievable via API — without AI extraction yet (that is Phase 6) and without PII redaction yet (that is Phase 5, which must land before any external AI call is added in Phase 6).

### B. Prerequisites
Phase 2 (UI foundation) and Phase 3 (schema) both complete.

### C. Expected Outcome
A working intake form on `/intake` that accepts text, submits to a real backend endpoint, validates input, generates a ticket ID, stores the grievance with `status = pending`, and shows the citizen a confirmation screen with their ticket ID. The grievance is retrievable via `GET /grievances/{id}` and appears, unprocessed, as a row the database.

### D. Antigravity Master Prompt

```
Continuing SANKET (Phase 2 delivered the UI design system and component
library; Phase 3 delivered the grievances/departments/districts/audit_log
schema and seed data). This is PHASE 4 of 20 — CORE GRIEVANCE INTAKE (TEXT
ONLY). Do NOT call any external LLM/AI service in this phase — that is
explicitly out of scope until PII redaction (Phase 5) exists. Do NOT
implement department/urgency extraction yet. This phase only gets raw text
safely from the citizen into the database with a ticket ID.

YOUR TASK FOR PHASE 4 ONLY — CORE GRIEVANCE INTAKE (TEXT):
1. Inspect current /frontend (Phase 2 components) and /backend (Phase 3
   models) before changing anything. Reuse the existing component library
   (Button, LoadingSkeleton, ErrorBanner, EmptyState) rather than building
   new ad hoc UI primitives.
2. Backend: implement POST /grievances/text accepting { text: string,
   language: optional string }. Validate: text is non-empty, under a
   reasonable max length (e.g., 5000 characters), and if language is not
   provided, perform basic script detection (Devanagari vs Latin) to set a
   default. Generate a unique, human-readable ticket_id (e.g.,
   "SANKET-2026-000123" with a zero-padded sequential or random
   collision-resistant suffix — document which approach was used).
   Persist a new grievances row with input_mode="text", status="pending",
   raw_text_redacted = the raw text for now (Phase 5 will insert the
   actual redaction step before this field is ever sent externally — but
   even now, do not log the raw text to any external/third-party service).
   Write an audit_log row for the "created" action with actor="citizen".
   Return { ticket_id, grievance_id, status }.
3. Backend: implement GET /grievances/{id} returning the stored grievance
   fields (no AI-derived fields exist yet, they will be null/pending).
4. Frontend: on /intake, build a text submission form: a textarea, a
   language selector (Hindi/English/Auto-detect), a submit button using
   the Phase 2 Button component, inline validation errors using
   ErrorBanner, a loading state while submitting, and on success a
   confirmation screen showing the ticket ID and a "status: pending
   processing" message using the StatusChip component from Phase 2.
5. Handle failure cases explicitly in the UI: network failure, validation
   failure (e.g., empty text), and backend 5xx — each must show a distinct,
   honest message via ErrorBanner, never a silent failure or a fake success
   state.
6. Write backend tests: valid submission creates a grievance + audit log
   row and returns a ticket ID; empty text is rejected with a clear 422;
   over-length text is rejected; GET by id returns the correct stored
   grievance; GET by a non-existent id returns 404.
7. Manually verify end-to-end: submit a real Hindi sentence through the UI,
   confirm a row appears in the database with the correct ticket_id and
   status, confirm the audit_log has a matching "created" entry.
8. Do not yet implement voice or photo intake (Phases 12/13), PII
   redaction (Phase 5), or any department/urgency extraction (Phase 6/7).

Report the exact endpoint contracts implemented, the ticket ID generation
scheme chosen, test results, and the result of your own manual end-to-end
verification (what you typed, what ticket ID came back, what the DB row
looked like).
```

### E. Expected Files
- `/backend/app/api/intake.py` — `POST /grievances/text`.
- `/backend/app/api/grievances.py` — `GET /grievances/{id}`.
- `/backend/app/services/ticket_id.py`.
- `/frontend/app/intake/page.tsx` and supporting form components.
- `/backend/tests/test_intake_text.py`.

### F. Testing Checklist
- [ ] Submitting valid Hindi text via the UI creates a DB row and returns a ticket ID on screen.
- [ ] Submitting empty text is rejected client-side and server-side.
- [ ] Over-length text is rejected with a clear error.
- [ ] `GET /grievances/{id}` returns the stored row; unknown id returns 404.
- [ ] A matching `audit_log` "created" row exists for every successful submission.
- [ ] No external network call is made anywhere in this phase's code path.

### G. Acceptance Criteria
- Full text-intake round trip works end-to-end through the real UI, not just via API testing tools.
- Ticket IDs are unique and collision-resistant.
- No AI/external call exists yet in this phase's code.

### H. Common Failure Scenarios
- **Duplicate ticket IDs under concurrent submissions** → use a DB-level unique constraint plus a collision-safe generation strategy (UUID suffix or DB sequence), verified with a quick concurrent-submission test if time allows.
- **Antigravity jumps ahead and adds a stubbed AI call "for later"** → explicitly remove it; Phase 5/6 own that.

### I. Completion Report Format
Antigravity must report: endpoints implemented with request/response shapes; ticket ID scheme; test results; manual verification transcript (input text → ticket ID → DB state); explicit confirmation no external API call exists in this phase's code; readiness for Phase 5.

---

## Phase 5 — PII Redaction

### A. Objective
Implement the PII redactor as a standalone, independently testable service and wire it into the text-intake path so that every grievance's text is redacted of Aadhaar numbers, phone numbers, and personal names before it is ever eligible to be sent to an external AI service — this is a hard prerequisite for Phase 6 and is treated as non-negotiable.

### B. Prerequisites
Phase 4 complete (text intake storing raw text).

### C. Expected Outcome
A `pii_redactor` service that takes raw text and returns redacted text plus a list of what was redacted (type + position, not the original value) for audit purposes. The intake path (Phase 4's endpoint) is updated so `raw_text_redacted` genuinely stores redacted text, and a parallel `raw_text_original` field (access-restricted, never sent externally, documented as a sensitive column) retains the original only if the team decides it's needed for officer review — if not needed, it is not stored at all. Redaction is proven to run before Phase 6 can ever be wired to an external call.

### D. Antigravity Master Prompt

```
Continuing SANKET (Phase 4 delivered text intake storing raw grievance
text). This is PHASE 5 of 20 — PII REDACTION. This is a hard safety
requirement: no text may reach any external LLM/vision/ASR API unredacted,
in this phase or any phase after it. Treat this constraint as
non-negotiable even under time pressure.

YOUR TASK FOR PHASE 5 ONLY — PII REDACTION:
1. Inspect the current /backend intake path (Phase 4) before changing
   anything.
2. Implement /backend/app/services/pii_redactor.py with a single function,
   e.g. redact(text: str) -> RedactionResult, where RedactionResult
   contains redacted_text and a list of detected_entities (type: aadhaar |
   phone | name, span start/end, NOT the original value) for audit
   purposes.
3. Aadhaar detection: a 12-digit pattern (commonly formatted as 4-4-4
   digits, with or without spaces), with a basic plausibility check (reject
   all-same-digit sequences as likely false positives, but err on the side
   of over-redacting rather than under-redacting since this is a safety
   feature).
4. Phone number detection: Indian mobile number patterns (10 digits,
   optionally prefixed with +91 or 0, starting with 6-9), with and without
   separators.
5. Name/entity redaction: use either a lightweight NER model or an
   LLM-assisted entity-tagging pass that ONLY extracts entity spans and
   does not forward the actual grievance content anywhere it couldn't
   already go — if an LLM call is used for name detection, document
   explicitly that this is a narrow, redaction-only call on text that may
   still contain PII, and justify why this specific call is acceptable
   (e.g., a self-hosted/open-weight NER model is strongly preferred over an
   external LLM call for this exact reason — prefer NOT using an external
   LLM for the redaction step itself if any local NER option is available
   in this environment; if none is available, flag this clearly as a
   tension with the "PII never crosses the external boundary" principle
   and propose the safest available option).
6. Replace each detected entity with a clear placeholder token in the
   output text (e.g., "[AADHAAR_REDACTED]", "[PHONE_REDACTED]",
   "[NAME_REDACTED]") rather than deleting it silently, so the
   canonicaliser in Phase 6 still sees grammatically sensible text.
7. Update the Phase 4 intake endpoint so that redaction runs synchronously
   on submission, before the row is committed: `raw_text_redacted` stores
   the redacted text. Decide and document whether raw original text is
   retained at all; if retained, it must be in a clearly named, separately
   access-controlled field/column, never the field any downstream AI
   service reads from.
8. Record the redaction event itself in the audit_log (action="pii_redacted",
   with a count of entities redacted by type — never the original values).
9. Write a focused test suite covering: Aadhaar numbers with/without
   spacing are redacted; Indian phone numbers in common formats are
   redacted; common Hindi and English names in sample sentences are
   redacted; a sentence with no PII passes through unchanged (no
   false-positive placeholder insertion); redaction happens before storage
   (verify by inspecting the stored row directly, not just the API
   response).
10. Explicitly verify: grep the Phase 6 integration point (even though
    Phase 6 isn't built yet) to confirm there is no code path anywhere that
    could call an external AI service using unredacted text. Document this
    verification in your report.

This redaction service, once built, must never be bypassed by any later
phase. Flag this explicitly in your completion report as a standing
constraint for all future phases.
```

### E. Expected Files
- `/backend/app/services/pii_redactor.py`.
- Updated `/backend/app/api/intake.py` to call redaction before persisting.
- `/backend/tests/test_pii_redactor.py`.

### F. Testing Checklist
- [ ] Aadhaar numbers (various formats) are redacted.
- [ ] Indian phone numbers (various formats) are redacted.
- [ ] Common names in sample Hindi/English sentences are redacted.
- [ ] Clean text with no PII is unchanged.
- [ ] The stored `raw_text_redacted` database value is genuinely redacted (checked directly, not just via API response).
- [ ] An `audit_log` entry records each redaction event with entity-type counts only.

### G. Acceptance Criteria
- Redaction runs before storage on every text submission, with no bypass path.
- No original Aadhaar/phone/name values are stored outside of a clearly flagged, access-controlled field (if retained at all).
- Test suite passes for both true positives and true negatives (no over-redaction of ordinary text).

### H. Common Failure Scenarios
- **No local NER model available in the environment** → fall back to the narrowest possible LLM call for name detection only, clearly documented as a flagged exception, or to a curated name-list + heuristic approach for the demo dataset's known entities if time is short.
- **Over-aggressive redaction mangles ordinary complaint text** (e.g., redacting a pincode as a phone number) → tune patterns and cover with regression tests using real-looking sample grievances.

### I. Completion Report Format
Antigravity must report: redaction logic implemented; what approach was used for name detection and why; test results (true positive/negative cases); confirmation that redaction is enforced before storage with no bypass; explicit confirmation that no code path currently sends unredacted text externally; readiness for Phase 6.


---

## Phase 6 — AI Canonicalisation & Extraction

### A. Objective
Implement the LLM-based canonicaliser that turns redacted grievance text into a validated, structured `GrievanceObject` (department, category, subcategory, district/block, per-field confidence), with strict schema validation, retry-on-malformed-output, and an honest fallback rather than ever fabricating a plausible-looking but ungrounded result.

### B. Prerequisites
Phase 5 complete and verified (redaction runs before any external call). Phase 3's department/district/block seed data available for the LLM prompt's taxonomy grounding.

### C. Expected Outcome
Submitting a redacted grievance text triggers exactly one (or, on retry, two) LLM calls that return a `GrievanceObject` matching a strict Pydantic schema, including a confidence value per extracted field. The grievance row is updated with the extracted department/category/subcategory/district/block and the `grievance_field_confidence` rows are populated. Malformed LLM output is caught and retried once; if it still fails, the grievance is marked for human review with an honest reason, never silently defaulted to guessed values.

### D. Antigravity Master Prompt

```
Continuing SANKET (Phase 5 verified that all text is redacted before any
external call; Phase 3 provided department/district/block reference data).
This is PHASE 6 of 20 — AI CANONICALISATION & EXTRACTION. This phase makes
the FIRST external LLM call in the whole system — treat the redaction
guarantee from Phase 5 as a hard precondition you must re-verify, not
assume.

YOUR TASK FOR PHASE 6 ONLY — AI CANONICALISATION & EXTRACTION:
1. Inspect current /backend intake + redaction code (Phases 4–5) before
   changing anything. Confirm for yourself that the text this phase will
   send to the LLM is the redacted text, not the raw text — if you find any
   path where raw text could reach this new code, stop and fix that first.
2. Define the GrievanceObject Pydantic schema in
   /backend/app/models/grievance_object.py, at minimum:
   - department: str (must match one of the active domain's department
     codes from the departments table)
   - category: str
   - subcategory: Optional[str]
   - district: Optional[str] (must match a seeded district name/LGD code)
   - block: Optional[str]
   - summary: str (a short neutral restatement of the complaint, max ~200
     chars, generated by the model, never containing any entity that
     redaction should have removed)
   - field_confidence: Dict[str, float] with a 0.0–1.0 confidence per
     populated field (department, category, district, block at minimum)
   Use strict validation (reject unknown department/district values rather
   than accepting free text that doesn't match seeded taxonomy — this
   keeps routing in Phase 7 deterministic).
3. Implement /backend/app/services/canonicaliser.py: given redacted text +
   the active domain's taxonomy (department list, category list) loaded
   from the departments table, construct a prompt instructing the LLM to
   return ONLY JSON matching the schema above, with the taxonomy provided
   as the allowed value set (not left to the model's general knowledge).
4. Parse the LLM response as JSON and validate against the Pydantic schema.
   If parsing or validation fails, retry once with an explicit
   "your last output was invalid JSON / did not match the schema, here is
   the error, try again" follow-up message. If the second attempt also
   fails, do NOT fabricate a best-guess result — mark the grievance
   status as "abstained", write an audit_log entry
   (action="canonicalisation_failed", reason=<validation error summary>),
   and surface this honestly to the officer dashboard (built in Phase 8)
   as "needs manual classification," not as a disguised success.
5. On successful extraction, update the grievance row (department_id,
   category, subcategory, district_id, block_id) by resolving the
   returned department/district/block strings against the seeded
   reference tables, and insert rows into grievance_field_confidence for
   each field the model returned a confidence for.
6. Write an audit_log entry (action="ai_canonicalised", actor="ai",
   model_version=<the specific model identifier/version string used>,
   confidence_at_action=<overall or lowest-field confidence, document
   which>, reason=<short machine-generated summary, e.g. "classified as
   Water Supply / handpump repair, district matched directly">).
7. Trigger canonicalisation automatically right after successful text
   intake (Phase 4's endpoint), as an async step (use the Redis queue set
   up in Phase 1, or a simple background task if the queue isn't wired for
   this yet — document which). Do not block the citizen's submission
   response waiting on the LLM call; the citizen should get their ticket ID
   immediately (as in Phase 4) and the extraction happens shortly after.
8. Update GET /grievances/{id} to include the extracted fields and their
   confidences once available, and an honest "processing" status if
   canonicalisation hasn't completed yet.
9. Write tests: a well-formed sample grievance text produces a valid
   GrievanceObject with department/category correctly resolved against
   seed data; a deliberately ambiguous/garbled input either still produces
   a low-confidence valid result or correctly triggers the
   abstain-on-malformed-output path (do not mock away the retry logic —
   test it against an actual malformed-JSON scenario, e.g., by temporarily
   forcing a bad response in a test double).
10. Confirm no raw (unredacted) text or real PII is logged anywhere in
    this phase's LLM call logging/tracing (full Langfuse tracing comes in
    Phase 16, but any basic logging added now must not leak redacted-out
    entities — it shouldn't be possible to since they're redacted, but
    verify the logged text is in fact the post-redaction text).

Report the exact schema implemented, the prompt structure used (taxonomy
grounding approach), retry/fallback behaviour verified against a forced
failure case, and confirm end-to-end that a real submitted grievance gets
correctly classified fields within a reasonable time.
```

### E. Expected Files
- `/backend/app/models/grievance_object.py`.
- `/backend/app/services/canonicaliser.py`.
- `/backend/app/services/llm_client.py` (thin provider-abstraction wrapper per A6).
- Updated `/backend/app/api/grievances.py` (GET reflects extracted fields/status).
- `/backend/tests/test_canonicaliser.py`.

### F. Testing Checklist
- [ ] A realistic Hindi grievance about a specific, well-known category (e.g., a broken handpump) is correctly classified by department and category.
- [ ] Department/district/block values are always resolved against seed data, never free text.
- [ ] A forced malformed-JSON response triggers exactly one retry, then abstention — verified by test, not assumption.
- [ ] `grievance_field_confidence` rows are populated with plausible 0–1 values.
- [ ] `audit_log` has an `ai_canonicalised` (or `canonicalisation_failed`) entry with model version and reason.
- [ ] Citizen-facing submission response time is unaffected by LLM latency (async processing confirmed).

### G. Acceptance Criteria
- Extraction is schema-validated, not free-text.
- Failure path abstains honestly rather than guessing.
- Model version and confidence are genuinely captured per decision, not placeholder values.

### H. Common Failure Scenarios
- **LLM returns valid JSON but an invented department name not in seed data** → treat as a validation failure, trigger retry/abstention path rather than silently creating a new, unseeded department.
- **LLM API rate-limited or down during testing** → implement and test the abstention fallback path specifically for "API call itself failed" (not just malformed output), with a distinct audit reason.

### I. Completion Report Format
Antigravity must report: schema fields; prompt/taxonomy-grounding approach; model version string used; retry/abstention behaviour confirmed via test; sample classification result transcript; confirmation no unredacted text was sent; readiness for Phase 7.

---

## Phase 7 — Urgency, SLA & Routing Engine

### A. Objective
Add urgency scoring, SLA estimation, deterministic jurisdiction routing, and the confidence-gated abstention mechanism — the core "triage" half of SANKET's name — so every canonicalised grievance ends with either a routed, explained decision or an honest abstention to the human queue.

### B. Prerequisites
Phase 6 complete: grievances arrive with department/category/district/block and field confidences.

### C. Expected Outcome
Every successfully canonicalised grievance receives an urgency score (1–5), an SLA estimate in days, a routing decision (`auto_routed` or `abstained`) based on comparing confidence against a configurable threshold, and a written, human-readable reason for whichever decision was made. The threshold and jurisdiction rules are read from configuration, not hardcoded, in preparation for the domain adapter in Phase 14.

### D. Antigravity Master Prompt

```
Continuing SANKET (Phase 6 delivered canonicalised GrievanceObjects with
per-field confidence). This is PHASE 7 of 20 — URGENCY, SLA & ROUTING
ENGINE. This phase is where SANKET's core safety property lives: never
silently route a low-confidence case. Build the abstention gate as a real,
testable decision point, not a cosmetic label.

YOUR TASK FOR PHASE 7 ONLY — URGENCY, SLA & ROUTING ENGINE:
1. Inspect Phase 6's canonicaliser output and confidence storage before
   changing anything.
2. Implement /backend/app/services/urgency_model.py. Build the rule-based
   fallback FIRST (a documented table mapping category/keyword signals to
   an urgency 1–5 and an SLA-day estimate, e.g., issues involving safety or
   complete service outage score higher than cosmetic/administrative
   issues) — this must work standalone with no training data. If time
   allows, add a LightGBM-based scorer trained on whatever labelled/
   synthetic data is available, and have the service choose the trained
   model when it's available/validated, falling back to the rule-based
   version otherwise. Log which path (rule-based vs trained model) produced
   each score, for later evaluation in Phase 15.
3. Implement /backend/app/services/router.py:
   a. Jurisdiction mapping: given department + district (+ block), resolve
      the responsible desk/unit using the seeded reference data (for MVP,
      this can simply confirm the department/district combination is valid
      and known; full desk-level routing can be a documented simplification
      for the 24h MVP).
   b. Compute an overall routing confidence from the per-field confidences
      from Phase 6 (document the aggregation method chosen, e.g., minimum
      across department/district/category confidence, or a weighted
      average — justify the choice).
   c. Compare against a confidence threshold loaded from configuration
      (not hardcoded as a literal in the routing function — store it in a
      config file or the domain_configs table placeholder structure that
      Phase 14 will fully own; for now a simple config value is enough,
      just don't inline a magic number directly in the routing logic).
   d. If confidence >= threshold: set status="auto_routed", generate a
      written reason (e.g., "Routed to Water Supply, Lucknow district —
      category and location both matched with high confidence (0.91)").
   e. If confidence < threshold: set status="abstained", generate a
      written reason explaining WHY (e.g., "Abstained — district could not
      be confidently determined (confidence 0.42); routed to human review
      queue"). This must never be skipped or soft-defaulted to
      auto-routing "just to show a result."
4. Write every routing/abstention decision to audit_log (action=
   "routed" or "abstained", actor="ai", model_version, confidence_at_action,
   reason) in the same transaction as the grievance status update.
5. Update GET /grievances/{id} to return urgency_score, sla_days, status,
   and the written reason.
6. Write tests: a high-confidence, clearly-categorised grievance is
   auto-routed with a sensible urgency/SLA and a coherent reason; a
   deliberately low-confidence case (mock the Phase 6 output to simulate
   this) is correctly abstained with a reason referencing the actual
   low-confidence field; the threshold value is read from config, verified
   by changing it in a test and observing the routing decision flip
   accordingly.
7. Do NOT build the officer dashboard UI yet (Phase 8) — this phase is
   backend logic and API fields only, verifiable via API responses and
   direct DB inspection.

Report the aggregation method chosen for overall confidence, the threshold
value used and where it is configured, urgency/SLA logic (rule-based vs
trained), and test results proving the abstention gate actually triggers
under low confidence rather than always auto-routing.
```

### E. Expected Files
- `/backend/app/services/urgency_model.py`.
- `/backend/app/services/router.py`.
- `/backend/config/routing_config.yaml` (or equivalent) holding the confidence threshold and jurisdiction notes — precursor to Phase 14's full domain config.
- `/backend/tests/test_router.py`, `/backend/tests/test_urgency_model.py`.

### F. Testing Checklist
- [ ] High-confidence case auto-routes with a coherent written reason.
- [ ] Low-confidence case (simulated) abstains with a reason naming the actual weak field.
- [ ] Changing the confidence threshold in config measurably changes routing outcomes in a test.
- [ ] Every routing/abstention decision has a matching `audit_log` row with model version and confidence.
- [ ] Urgency and SLA values are populated and fall within the documented 1–5 / day ranges.

### G. Acceptance Criteria
- Abstention is a real, triggerable code path, proven by test with an actual low-confidence input, not just present in theory.
- Threshold is configuration-driven, not a hardcoded literal.
- Every decision has a human-readable, specific (not generic) reason string.

### H. Common Failure Scenarios
- **Threshold set so low that nothing ever abstains, or so high that nothing ever auto-routes** → validate against the gold-set-informed target in A6/NFR3 (aim toward ~55–65% coverage at ≥95% precision once Phase 15's evaluation harness exists; for this phase, just confirm both code paths are reachable).
- **Reason strings are generic/templated to the point of being uninformative** ("Routed successfully") → require the reason generator to reference the actual field and confidence value involved.

### I. Completion Report Format
Antigravity must report: confidence aggregation method; threshold value and config location; urgency/SLA approach (rule-based/trained, with rationale); test results for both routing and abstention paths including the exact reason strings produced; readiness for Phase 8.

---

## Phase 8 — Officer Dashboard

### A. Objective
Build the real officer-facing dashboard: a filterable grievance queue, a detail view showing routing reasons and confidence, a human override control with mandatory reason capture, and a visible audit history per grievance — turning the backend decisions from Phases 6–7 into something an officer can actually act on.

### B. Prerequisites
Phase 2 (component library), Phase 7 (routing/urgency/abstention data available via API).

### C. Expected Outcome
`/dashboard` shows a real, live queue of grievances from the database with urgency badges, confidence bars, and status chips (all reused from Phase 2), filterable by department/district/urgency/date. Clicking a grievance shows its full detail including the written routing reason and its audit history. An officer can override the department/category, is required to select or enter a reason, and the override is persisted with a new audit_log entry — it does not silently overwrite history.

### D. Antigravity Master Prompt

```
Continuing SANKET (Phase 2 gave the design system/components; Phase 7 gave
routed/abstained grievances with urgency, confidence, and written reasons
in the database, accessible via GET /grievances/{id}). This is PHASE 8 of
20 — OFFICER DASHBOARD. This is the first screen where real backend data
replaces placeholders from Phase 2.

YOUR TASK FOR PHASE 8 ONLY — OFFICER DASHBOARD:
1. Inspect current /frontend (Phase 2 shell/components) and /backend
   (Phase 7 grievance/routing data) before changing anything.
2. Backend: implement GET /grievances with query params for department_id,
   district_id, min_urgency, max_urgency, status, date_from, date_to, and
   pagination (limit/offset or cursor — document which). Return enough
   fields per row for a queue view: ticket_id, snippet of
   raw_text_redacted, input_mode, department name, district name, urgency,
   confidence (overall), status, created_at.
3. Backend: implement PATCH /grievances/{id}/override accepting
   { new_department_id, reason } (reason required, non-empty, minimum
   length enforced). On success: update the grievance's department_id and
   status="overridden", insert an audit_log row (action="overridden",
   actor=<officer identifier — for MVP, a simple officer name/id field is
   acceptable, full auth is out of scope per A3>, reason=<the provided
   reason>, confidence_at_action=null since this is a human decision not
   an AI confidence). Do NOT delete or modify the prior AI routing's
   audit_log entry — the override is an additional row, preserving full
   history.
4. Backend: implement GET /grievances/{id}/audit returning the full
   ordered audit_log history for that grievance (created → canonicalised
   → routed/abstained → any overrides), each with actor, action, reason,
   confidence_at_action, and timestamp.
5. Frontend: build the queue view at /dashboard using the Phase 2
   DataTable/StatusChip/UrgencyBadge/ConfidenceBar components: a left-hand
   filter panel (department, district, urgency range, status, date range)
   and a main list of grievances, each row showing ticket_id, a short
   snippet, input-mode icon, department, district, urgency badge,
   confidence bar, and status chip. Handle loading, error, and empty
   states explicitly using the Phase 2 components (e.g., "No grievances
   match these filters" rather than a blank screen).
6. Frontend: build a detail panel/page showing the full grievance,
   the AI's written routing/abstention reason prominently, the per-field
   confidences, and the full audit history as a timeline.
7. Frontend: build the override control: a dropdown of departments (from
   the active domain's taxonomy), a required reason field (dropdown of
   common reasons PLUS a free-text option — do not make reason optional or
   pre-filled with a generic default), and a confirm action that calls the
   PATCH endpoint and refreshes the detail view to show the new status and
   updated audit history.
8. Write backend tests: filtering by each parameter returns correctly
   scoped results; override without a reason is rejected with a clear
   error; a successful override produces both an updated grievance row and
   a new audit_log row, while the original AI routing's audit_log row is
   still present and unmodified.
9. Manually verify end-to-end: load the dashboard, filter to a specific
   department, open a grievance, override it with a reason, confirm the
   UI reflects the new status immediately and the audit history shows both
   the original AI decision and the override.

Report the exact API contracts, the officer-identity approach used for
MVP (and that it is explicitly not full auth), and the manual verification
transcript (filter used → grievance opened → override applied → audit
history observed).
```

### E. Expected Files
- `/backend/app/api/grievances.py` — extended with list/filter, override, audit-history endpoints.
- `/frontend/app/dashboard/page.tsx`, `/frontend/app/dashboard/[id]/page.tsx`.
- `/frontend/components/GrievanceQueueRow.tsx`, `/frontend/components/OverrideModal.tsx`, `/frontend/components/AuditTimeline.tsx`.
- `/backend/tests/test_grievance_list.py`, `/backend/tests/test_override.py`.

### F. Testing Checklist
- [ ] Each filter (department, district, urgency range, status, date range) correctly scopes results, individually and combined.
- [ ] Override without a reason is rejected both client-side and server-side.
- [ ] A successful override updates status/department and adds a new audit entry without erasing prior history.
- [ ] Dashboard loading/error/empty states render correctly (test by filtering to a combination with zero matches).
- [ ] Audit timeline shows events in correct chronological order with correct actor/reason per event.

### G. Acceptance Criteria
- Dashboard shows real, live data — no mock/placeholder content remains.
- Override flow is fully functional end-to-end and cannot bypass the mandatory-reason requirement.
- Audit history is complete and immutable (prior entries never change when a new one is added).

### H. Common Failure Scenarios
- **Override reason field accepts whitespace-only input** → enforce a real non-empty/min-length check server-side, not just client-side.
- **Filter combinations produce an N+1 query / slow list endpoint** → verify with the seeded demo volume; add indexes on department_id/district_id/status/created_at if needed.

### I. Completion Report Format
Antigravity must report: endpoint contracts; officer-identity approach and its MVP limitation; test results; manual end-to-end verification transcript; confirmation that audit history is append-only through this new override path; readiness for Phase 9/10/11 (which can proceed in any order from here).

---

## Phase 9 — Duplicate Detection

### A. Objective
Implement multilingual embedding generation, similarity search, and geo-temporal clustering so that many citizens reporting the same underlying issue (e.g., one broken handpump) are surfaced as one master ticket with a duplicate count, rather than as N independent, equally-weighted queue items.

### B. Prerequisites
Phase 8 complete (dashboard exists to eventually display cluster indicators); Phase 3's `grievances` table populated via Phases 4–7.

### C. Expected Outcome
Every canonicalised grievance gets a BGE-M3 embedding stored (via pgvector, or the approved fallback vector store from Phase 0). A clustering job groups near-duplicate grievances within the same district/category and a rolling time window using HDBSCAN, creating/updating `duplicate_clusters` with a master grievance and a member count, exposed via API for the dashboard to show a "N similar complaints merged" badge.

### D. Antigravity Master Prompt

```
Continuing SANKET (Phase 8 delivered the officer dashboard; the grievances
table is being populated with canonicalised, routed complaints). This is
PHASE 9 of 20 — DUPLICATE DETECTION. This is one of SANKET's differentiator
features (the brief's "200 complaints about one handpump become 1 master
ticket" example) — implement it for real, not as a cosmetic badge with
fake numbers.

YOUR TASK FOR PHASE 9 ONLY — DUPLICATE DETECTION:
1. Inspect the current grievances schema and canonicalisation pipeline
   (Phases 3, 6) before changing anything.
2. If using PostgreSQL, enable/confirm the pgvector extension and add a
   grievance_embeddings table (grievance_id FK, embedding vector(1024),
   created_at) as planned in A9. If Phase 0 approved a fallback (e.g., no
   pgvector available), implement the equivalent using FAISS or a
   documented numpy cosine-similarity approach, clearly noting the
   fallback's scalability limits in your report.
3. Implement /backend/app/services/embedder.py calling BGE-M3 (self-hosted
   if feasible in this environment, else a hosted inference endpoint) to
   produce an embedding for each canonicalised grievance's summary text
   (from the GrievanceObject built in Phase 6, not the raw redacted text,
   so the embedding reflects the canonical complaint rather than
   phrasing noise). Trigger this as part of the same async pipeline step
   that runs canonicalisation (Phase 6), or immediately after it completes.
4. Implement /backend/app/services/deduplicator.py:
   a. For a new grievance, restrict candidate matches to the same
      department + district (+ category if available) and a configurable
      rolling time window (e.g., last 30 days) — this bounds the
      similarity search and avoids nonsensical cross-district "duplicates."
   b. Run a similarity search (cosine similarity via pgvector or the
      fallback) against candidates in that scope.
   c. Apply HDBSCAN over the resulting candidate set's embeddings (plus
      geo signal if block-level location is available) to form or update
      clusters — do not simply threshold on pairwise similarity alone;
      genuinely cluster, since the requirement explicitly calls for
      HDBSCAN "where practical." If HDBSCAN cannot run practically on a
      small per-request candidate set, document the practical approach
      actually used (e.g., incremental cluster assignment against existing
      cluster centroids, with a periodic batch HDBSCAN re-clustering job)
      and justify it — do not silently relabel this as "HDBSCAN" if it
      isn't.
   d. On forming/joining a cluster, update duplicate_clusters (master
      grievance = earliest member, or the one with highest confidence —
      document the choice, member_count, cluster_quality_score = e.g.
      average intra-cluster similarity) and duplicate_cluster_members
      (grievance_id, similarity_score).
5. Implement GET /clusters and GET /clusters/{id} returning cluster
   details including all member ticket IDs and their individual similarity
   scores, for the dashboard to eventually display (full dashboard
   integration of the badge can be a small addition to Phase 8's
   components now, or deferred — if deferred, say so explicitly and note
   it as a small follow-up, not a new phase).
6. Write tests: near-identical complaint texts about the same issue in the
   same district cluster together; dissimilar complaints in the same
   district do NOT cluster; complaints in different districts never
   cluster even if textually similar; cluster_quality_score is computed,
   not hardcoded.
7. Create or extend the demo seed data with a deliberate duplicate
   scenario (e.g., ~15–20 synthetic variants of "handpump broken in [same
   ward]" phrased differently, including some in Awadhi-influenced Hindi)
   so the clustering feature is demonstrable, and verify it actually
   clusters into one master ticket with the expected count.

Report the embedding/clustering approach actually implemented (including
any practical deviation from pure per-request HDBSCAN, honestly labelled),
the demo duplicate scenario created, and the observed cluster result
(member count, quality score) from your own test run.
```

### E. Expected Files
- `/backend/app/models/grievance_embedding.py`, `/backend/app/models/duplicate_cluster.py`.
- `/backend/app/services/embedder.py`, `/backend/app/services/deduplicator.py`.
- `/backend/app/api/dedup.py` — `GET /clusters`, `GET /clusters/{id}`.
- `/backend/scripts/seed_duplicate_demo.py` (or extension of the main seed script).
- `/backend/tests/test_deduplicator.py`.

### F. Testing Checklist
- [ ] Near-duplicate same-district complaints cluster together.
- [ ] Dissimilar same-district complaints do not falsely cluster.
- [ ] Cross-district complaints never cluster regardless of text similarity.
- [ ] `cluster_quality_score` is a real computed value, verified against manual expectation on the seeded duplicate scenario.
- [ ] The seeded "broken handpump" demo scenario produces one master ticket with the expected member count.

### G. Acceptance Criteria
- Clustering is genuinely similarity/geo/time-bounded, not a trivial exact-text-match hack.
- The demo duplicate scenario is reproducible and verified end-to-end.
- Any deviation from literal per-request HDBSCAN is clearly documented, not misrepresented.

### H. Common Failure Scenarios
- **HDBSCAN requires a minimum cluster size/sample count to behave sensibly on very small candidate sets** → document the chosen min_cluster_size and handle the "too few candidates to cluster" case explicitly rather than erroring.
- **Self-hosted BGE-M3 inference is too slow/unavailable in this environment** → fall back to a hosted embedding endpoint and note the cost/latency implication for Phase 16.

### I. Completion Report Format
Antigravity must report: vector storage approach (pgvector or fallback); clustering approach actually implemented vs the ideal; demo duplicate scenario and its observed clustering result; test results; readiness for Phase 10/11.


---

## Phase 10 — District Analytics & Heatmap

### A. Objective
Build the district-level analytics view: a UP district map coloured by complaint density, category trend and backlog visualisations, and rule-based spike detection — giving officers and department heads a systemic view the per-grievance dashboard (Phase 8) does not provide.

### B. Prerequisites
Phase 8 (dashboard shell/components), Phase 7 (grievances carry department/district/urgency/status data).

### C. Expected Outcome
`/heatmap` renders a Leaflet map of the demo districts shaded by complaint density, a weekly top-5-category panel, a department backlog bar chart, and a spike alert banner when a configurable per-district/category/time-window complaint count threshold is exceeded, all backed by real aggregation queries against the grievances table.

### D. Antigravity Master Prompt

```
Continuing SANKET (Phase 7 provides routed grievances with department,
district, urgency, status; Phase 8 provides the dashboard shell and
component library). This is PHASE 10 of 20 — DISTRICT ANALYTICS & HEATMAP.

YOUR TASK FOR PHASE 10 ONLY — DISTRICT ANALYTICS & HEATMAP:
1. Inspect current grievance data and the Phase 2 component library before
   changing anything.
2. Backend: implement GET /districts/heatmap returning, per seeded demo
   district, the complaint count (optionally broken down by status/urgency)
   and geographic centroid/boundary reference needed for map shading. Use
   a static UP district GeoJSON (sourced once, offline, during this phase —
   do not attempt to fetch it live during the demo) scoped at minimum to
   the 5 demo districts, with the rest of UP's districts present but
   greyed out/zero-valued if the full GeoJSON is used.
3. Backend: implement GET /analytics/trends returning the top 5 complaint
   categories over a configurable trailing window (default: 7 days) with
   counts, and GET /analytics/backlog returning per-department open
   (non-closed) grievance counts for a backlog bar chart.
4. Backend: implement spike detection as a real, computed check: define a
   threshold (e.g., "more than N complaints in the same district+category
   within M hours" — values configurable, not hardcoded inline) and expose
   GET /analytics/spikes returning any district/category combinations
   currently exceeding it, with the actual count and window, e.g.
   "Ward 12 waterlogging: 34 complaints in 48 hours." Do not hand-write
   this alert as static demo text — compute it from real seeded data so it
   responds correctly if the underlying data changes.
5. Frontend: build /heatmap using react-leaflet (or an equivalent
   lightweight offline-capable map library) with district polygons/markers
   shaded by complaint density using the Phase 2 design tokens' colour
   scale, a right-hand panel showing the top-5 category list (from
   /analytics/trends), a department backlog bar chart (Recharts) from
   /analytics/backlog, and a visible spike-alert banner when
   /analytics/spikes returns any active spikes. Handle empty/loading/error
   states with Phase 2 components.
6. Ensure the map and charts update from real API data, not static mock
   JSON left over from a design pass — if any placeholder data exists from
   earlier UI work, replace it now.
7. Write tests: heatmap endpoint returns correct per-district counts for a
   known seeded dataset; trends endpoint correctly ranks categories by
   count within the window; spike detection correctly fires when seeded
   data exceeds the threshold and correctly does NOT fire when it's below
   threshold (test both directions).
8. Seed or extend demo data so at least one real spike condition is
   demonstrable (reuse or extend the Phase 9 duplicate-cluster demo
   scenario if it naturally creates a spike, since many duplicate
   complaints about the same issue in the same window is itself a spike
   pattern) and verify it triggers the alert.

Report the GeoJSON source used, the exact spike-detection thresholds and
where they're configured, test results for both the "fires" and
"does not fire" cases, and confirmation the demo spike scenario triggers
correctly end-to-end.
```

### E. Expected Files
- `/backend/app/api/analytics.py` — heatmap, trends, backlog, spikes endpoints.
- `/backend/app/services/spike_detector.py`.
- `/frontend/app/heatmap/page.tsx`, `/frontend/components/DistrictMap.tsx`, `/frontend/components/BacklogChart.tsx`, `/frontend/components/SpikeAlert.tsx`.
- `/backend/assets/up_districts.geojson` (or equivalent, trimmed to demo scope).
- `/backend/tests/test_analytics.py`.

### F. Testing Checklist
- [ ] Heatmap counts match a manually verified known seeded dataset.
- [ ] Top-5 categories are correctly ranked for the configured trailing window.
- [ ] Backlog chart reflects only non-closed grievances per department.
- [ ] Spike detection fires on data that exceeds threshold and does not fire on data that doesn't, both verified by test.
- [ ] Map and charts render from live API calls, with no leftover static/mock data.

### G. Acceptance Criteria
- All visualisations are backed by real aggregation queries against actual grievance data.
- Spike detection is a genuine computed condition, demonstrated against real seeded data.
- Map works fully offline (no live external map tile/API dependency that could fail during the demo, or a clearly tested fallback if one is used).

### H. Common Failure Scenarios
- **Full UP GeoJSON is large/slow to load** → trim to demo districts plus simplified outlines for the rest, or lazy-load.
- **Spike threshold never fires with current seed volume** → adjust seed data size or threshold together, and document the chosen demo-realistic values.

### I. Completion Report Format
Antigravity must report: endpoints implemented; GeoJSON source/scope; spike thresholds and configuration location; test results (both directions); confirmation the demo spike scenario is reproducible; readiness for Phase 11.

---

## Phase 11 — Hindi Daily Briefing

### A. Objective
Generate an automatic Hindi-language daily briefing summarising department-wise grievance load, top categories, emerging issues, and backlog — giving a department head a readable one-screen summary instead of raw queue data.

### B. Prerequisites
Phase 10 (analytics aggregation endpoints exist and are correct) — the briefing is a narrative layer over the same data, not a new data source.

### C. Expected Outcome
A `GET /analytics/briefing` endpoint returns a concise, well-formed Hindi-language summary (5 or so lines) generated from the real aggregated data computed in Phase 10, displayed in a dedicated panel on `/heatmap` (or its own `/briefing` route, per the Phase 2 nav structure), refreshable on demand.

### D. Antigravity Master Prompt

```
Continuing SANKET (Phase 10 delivered working analytics endpoints: heatmap
counts, top categories, backlog, spikes). This is PHASE 11 of 20 — HINDI
DAILY BRIEFING. This phase turns existing real aggregated numbers into a
short natural-language Hindi summary — it must not introduce any new,
separately-sourced "facts" the underlying data doesn't support.

YOUR TASK FOR PHASE 11 ONLY — HINDI DAILY BRIEFING:
1. Inspect the Phase 10 analytics endpoints and their actual response data
   before changing anything.
2. Implement /backend/app/services/briefing_generator.py: pull the current
   day's (or a configurable window's) aggregated department load, top
   categories, backlog, and any active spikes directly from the Phase 10
   services/endpoints (call the underlying service functions directly
   rather than re-implementing the aggregation logic a second time), and
   construct a prompt instructing an LLM to produce a concise ~5-line
   Hindi-language briefing strictly from the provided numbers — explicitly
   instruct the model not to invent any figure, department name, or
   district not present in the input data, and to write in plain,
   administrative Hindi suitable for a department head.
3. Validate the LLM's output lightly (e.g., confirm it doesn't exceed a
   reasonable length, and spot-check that department names mentioned
   exist in the input data — if the model hallucinates a department/number
   not in the source data, treat this as a generation failure and either
   retry once with a corrective instruction or fall back to a
   template-based Hindi summary built directly from the numbers without
   an LLM, so the feature is never left broken for the demo).
4. Implement GET /analytics/briefing returning the generated Hindi text
   plus the underlying numeric facts it was built from (for transparency
   and for officers who want to verify it against the source data).
5. Frontend: add a Hindi Daily Briefing panel (on /heatmap per the Phase 2
   nav, or its own page if cleaner) displaying the briefing text with
   correct Devanagari rendering, a "generated at" timestamp, and a refresh
   control that re-calls the endpoint.
6. Write tests: given a known aggregated dataset, the generated briefing
   (or its template fallback) correctly reflects the top category and any
   active spike from that dataset (can check for presence of the correct
   category/department name and count in the output text); a briefing
   generation failure correctly falls back to the template version rather
   than showing an error or stale content.
7. Verify Hindi text renders correctly in the browser (correct font/
   encoding, no mojibake) as part of your manual check.

Report the exact data flow from Phase 10 endpoints into the briefing
prompt, the fallback behaviour if LLM generation fails or hallucinates,
and a sample generated briefing from your own test run with the
underlying numbers it was based on shown side by side.
```

### E. Expected Files
- `/backend/app/services/briefing_generator.py`.
- `/backend/app/api/analytics.py` — extended with `GET /analytics/briefing`.
- `/frontend/components/HindiBriefingPanel.tsx`.
- `/backend/tests/test_briefing_generator.py`.

### F. Testing Checklist
- [ ] Generated briefing text references only departments/categories/numbers present in the underlying aggregated data.
- [ ] A simulated hallucination (wrong department/number) is caught and triggers retry or template fallback, verified by test.
- [ ] Briefing endpoint and underlying facts are both returned together for transparency.
- [ ] Hindi text renders correctly in the browser (manually verified, no encoding issues).

### G. Acceptance Criteria
- Briefing content is always traceable back to real aggregated numbers.
- A working Hindi summary is always produced, even if the LLM path fails (via template fallback).

### H. Common Failure Scenarios
- **LLM invents a plausible-sounding but incorrect district/number** → caught by the validation step in 3 above; falls back to template.
- **Hindi text displays incorrectly due to missing font/encoding setup** → ensure UTF-8 end-to-end and a Devanagari-capable web font is loaded.

### I. Completion Report Format
Antigravity must report: data flow from Phase 10 into the briefing; fallback behaviour and when it was observed to trigger (if at all) during testing; a sample generated briefing with its source numbers; readiness for Phase 12/13.

---

## Phase 12 — Voice Intake

### A. Objective
Extend intake to accept recorded or uploaded Awadhi/Bhojpuri/Hindi voice notes, transcribe them with a visible confidence score, and feed the transcript into the existing text pipeline (Phases 4–7) rather than building a parallel pipeline.

### B. Prerequisites
Phases 4–7 (text pipeline) fully working, since voice intake reuses it after transcription. Phase 5's redaction must apply to the transcript exactly as it does to typed text.

### C. Expected Outcome
A citizen can record or upload audio on `/intake`, see a live "Transcribing → Redacting → Extracting → Routing" status sequence, and get the same ticket-ID/result-card outcome as text intake, with the ASR transcript and its confidence stored and visible to officers. Low-confidence transcriptions correctly degrade to human review via the existing abstention path rather than being forced through at full confidence.

### D. Antigravity Master Prompt

```
Continuing SANKET (Phases 4-7 deliver a complete, working text-based
intake-to-routing pipeline with PII redaction as a hard gate before any
external call). This is PHASE 12 of 20 — VOICE INTAKE. Voice intake must
become a new front door into the EXISTING pipeline, not a separate,
duplicated pipeline — reuse the Phase 4 ticket-creation logic, Phase 5
redaction, Phase 6 canonicalisation, and Phase 7 routing/abstention exactly
as they are.

YOUR TASK FOR PHASE 12 ONLY — VOICE INTAKE:
1. Inspect the current text intake pipeline (Phases 4-7) end to end before
   changing anything, to understand exactly where to plug in a transcript
   as if it were submitted text.
2. Backend: implement POST /grievances/voice accepting an audio file
   (reasonable size/duration limits documented, e.g., max 2 minutes/10MB
   for the hackathon demo) and an optional declared language/dialect hint
   (Hindi/Awadhi/Bhojpuri/Auto).
3. Implement /backend/app/services/asr.py: call Whisper large-v3 as the
   default transcription path; if a dialect hint of Awadhi/Bhojpuri is
   given (or auto-detection suggests strong dialect markers), also try the
   AI4Bharat IndicConformer path if available in this environment, and
   choose the higher-confidence result; apply the post-ASR dialect
   normaliser (light rule-based vocabulary mapping toward standard Hindi
   terms) before handing off. Always carry forward a transcription
   confidence score.
4. Create a grievance record exactly as Phase 4 does, but with
   input_mode="voice", storing BOTH the transcript (which then goes through
   Phase 5's redaction exactly like typed text — do not special-case or
   skip redaction for voice) and the transcription_confidence as a new
   field (add via migration if not already present from Phase 3 — if
   schema change is needed, make it a clean additive migration, not a
   destructive one).
5. Feed the redacted transcript into Phase 6's canonicaliser exactly as
   typed text is. The overall routing confidence calculation from Phase 7
   should incorporate the transcription confidence as an additional signal
   (e.g., multiply into or otherwise factor into the overall confidence
   used for the abstention gate) — document exactly how, and verify with a
   test that a low transcription confidence correctly pushes a case toward
   abstention even if canonicalisation itself was confident, since a
   garbled transcript shouldn't be auto-routed just because the LLM
   produced a plausible-looking structured guess from bad input.
6. Frontend: add voice recording (browser mic capture) and file-upload
   options to /intake, a live status sequence (Recording/Uploaded →
   Transcribing → Redacting → Extracting → Routing → Result), and display
   the transcript (post-redaction) and its confidence to the citizen as
   part of the result card so they can see what the system understood.
7. Implement an explicit failure/fallback path: if ASR fails entirely
   (API error, unintelligible audio), do not crash the submission — store
   the grievance with status="abstained", reason="transcription failed,"
   and let the citizen know their submission was received but needs human
   review, with a ticket ID still issued.
8. Write tests: a sample audio clip with known expected transcript content
   produces a transcript containing the expected key terms; a very
   low-confidence/garbled result correctly lowers overall routing
   confidence enough to trigger abstention (can be tested by forcing a low
   mock confidence value through the pipeline); ASR failure is handled
   gracefully with a ticket still issued.
9. Use the 10-15 self-recorded Awadhi/Bhojpuri clips mentioned in the
   project brief as real test fixtures, if available in this environment;
   if not available here, clearly flag that voice intake has only been
   tested with synthetic/placeholder audio and real dialect clips must be
   tested by the human before the demo.

Report the ASR provider(s) actually used, the dialect-normalisation
approach, how transcription confidence factors into the overall routing
confidence (with a test demonstrating the effect), and the outcome of
testing against real or placeholder Awadhi/Bhojpuri audio.
```

### E. Expected Files
- `/backend/app/api/intake.py` — extended with `POST /grievances/voice`.
- `/backend/app/services/asr.py`, `/backend/app/services/dialect_normaliser.py`.
- Migration adding `transcription_confidence` to `grievances` (if not already present).
- `/frontend/components/VoiceRecorder.tsx`, updated `/frontend/app/intake/page.tsx`.
- `/backend/tests/test_voice_intake.py`.

### F. Testing Checklist
- [ ] A known-content audio clip transcribes to text containing the expected key terms.
- [ ] Transcript goes through the exact same redaction step as typed text (verified by inspecting the stored redacted field).
- [ ] Low transcription confidence measurably lowers overall routing confidence and can trigger abstention (tested).
- [ ] ASR failure issues a ticket and abstains gracefully rather than crashing or silently dropping the submission.
- [ ] Citizen sees their (redacted) transcript and its confidence in the result card.

### G. Acceptance Criteria
- Voice intake reuses the existing text pipeline rather than duplicating logic.
- Low-quality transcription correctly degrades toward human review, demonstrated by test.
- Graceful failure path confirmed under a forced ASR error.

### H. Common Failure Scenarios
- **Browser mic permissions blocked or unsupported** → provide file-upload as an always-available fallback path, not only live recording.
- **Dialect normaliser over-corrects and changes complaint meaning** → keep normalisation conservative (vocabulary mapping only, no paraphrasing) and cover with regression tests on sample dialect phrases.

### I. Completion Report Format
Antigravity must report: ASR approach and providers used; dialect handling; confidence-propagation mechanism and its test result; failure-path test result; status of real-vs-placeholder dialect audio testing; readiness for Phase 13 (can run in parallel conceptually, sequenced here for build order).

---

## Phase 13 — Image Intake

### A. Objective
Extend intake to accept a photo of a civic issue, tag it with evidence labels via a vision LLM, and feed those tags into the existing grievance pipeline, with uncertain tags correctly routed to human review rather than guessed through.

### B. Prerequisites
Phases 4–7 (text pipeline) and Phase 5 (redaction principle — though images carry different risk, the same "don't trust low-confidence AI output enough to auto-route" principle applies).

### C. Expected Outcome
A citizen can upload a civic-issue photo on `/intake`, see it tagged with evidence labels (e.g., `["unfinished_construction", "no_roof", "ward_12"]`) and a confidence per tag set, and have those tags canonicalised into a `GrievanceObject` via the same Phase 6 pipeline (adapted to accept image-tag input alongside or instead of free text). Low-confidence or ambiguous images correctly abstain to human review.

### D. Antigravity Master Prompt

```
Continuing SANKET (Phases 4-7 deliver the working text pipeline; Phase 12
added voice as a second front door into the same pipeline). This is PHASE
13 of 20 — IMAGE INTAKE, the third front door. As with voice, do not
duplicate the canonicalisation/routing/abstention logic — adapt Phase 6's
canonicaliser to accept structured image tags as (additional) input rather
than building a separate image-specific routing path.

YOUR TASK FOR PHASE 13 ONLY — IMAGE INTAKE:
1. Inspect the current intake and canonicalisation pipeline (Phases 4, 6,
   12) before changing anything.
2. Backend: implement POST /grievances/photo accepting an image file
   (reasonable size/type limits documented) and an optional short text
   caption field (citizens often want to add one line of context).
3. Implement /backend/app/services/vision_tagger.py calling Qwen2.5-VL (or
   an equivalent available vision-language model in this environment) to
   produce: a structured list of evidence tags (issue type, notable
   visual details, any visible location signage/context), and a confidence
   score for the tag set as a whole (and per-tag if the model supports it).
   Explicitly instruct the model to only tag what is visually evident and
   not to guess at department/urgency directly from the image — that
   inference stays in Phase 6's canonicaliser, which reasons over the tags
   plus any caption text, keeping one consistent decision-making path
   across all three input modes.
4. Treat the image upload the same way raw text is treated for the PII
   principle: if the photo could contain incidental identifying content
   (faces, visible ID documents, license plates), flag this as a known
   risk in your report even if full image-PII redaction is out of scope
   for the 24h MVP, and ensure at minimum that the vision tagging prompt
   does not ask the model to describe or extract identifying features of
   any person visible in the photo — only civic-issue-relevant tags.
5. Create a grievance record as Phase 4/12 do, with input_mode="photo",
   storing the tags, tag confidence, and the optional caption (caption text
   still goes through Phase 5's redaction if non-empty). Feed the tags
   (+caption) into Phase 6's canonicaliser — this likely means extending
   the canonicaliser's input contract to accept either raw text or a
   structured tag list (or both), not building a second canonicaliser.
6. The overall routing confidence (Phase 7) must incorporate image-tag
   confidence the same way Phase 12 incorporated transcription confidence:
   low-confidence/ambiguous tags should measurably reduce overall
   confidence and can trigger abstention. Verify this with a test using a
   forced low-confidence tag result.
7. Frontend: add photo upload (and optional caption) to /intake, with a
   live status sequence (Uploaded → Tagging → Extracting → Routing →
   Result), and show the citizen the detected evidence tags and confidence
   as part of the result card.
8. Implement explicit failure handling: vision API failure or an image the
   model cannot confidently tag at all should abstain gracefully with a
   ticket still issued, exactly as Phase 12 does for ASR failure.
9. Write tests: a sample photo (from the self-captured demo photos in the
   project brief, if available in this environment; otherwise a
   placeholder/synthetic test image) produces plausible evidence tags; a
   forced low-confidence tag result correctly reduces overall routing
   confidence enough to trigger abstention; vision API failure is handled
   gracefully with a ticket still issued.

Report the vision model/provider used, the exact prompt constraints used
to keep the model civic-issue-focused and away from person-identifying
description, how tag confidence factors into overall routing confidence
(with test evidence), and the outcome of testing against real or
placeholder demo photos.
```

### E. Expected Files
- `/backend/app/api/intake.py` — extended with `POST /grievances/photo`.
- `/backend/app/services/vision_tagger.py`.
- Updated `/backend/app/services/canonicaliser.py` (Phase 6) to accept tag-list input.
- `/frontend/components/PhotoUpload.tsx`, updated `/frontend/app/intake/page.tsx`.
- `/backend/tests/test_image_intake.py`.

### F. Testing Checklist
- [ ] A sample civic-issue photo produces plausible, civic-relevant evidence tags (not person-identifying descriptions).
- [ ] Low tag confidence measurably lowers overall routing confidence and can trigger abstention (tested).
- [ ] Vision API failure issues a ticket and abstains gracefully.
- [ ] Caption text, if provided, passes through Phase 5 redaction like any other text.
- [ ] Canonicaliser correctly reasons over tags (+ caption) using the same decision logic as text/voice, not a separate path.

### G. Acceptance Criteria
- Image intake feeds the same canonicalisation/routing/abstention pipeline as text and voice, with one consistent decision path.
- Person-identifying description is explicitly excluded from the vision prompt's output, verified by inspection of the prompt and sample outputs.
- Graceful failure path confirmed.

### H. Common Failure Scenarios
- **Vision model tags are too generic to support department classification** (e.g., just "road" with no further detail) → tune the prompt for more specific, department-relevant evidence categories aligned to the seeded taxonomy.
- **Ambiguous photos (not clearly a civic issue) get over-confident tags** → calibrate the confidence floor and test explicitly against at least one ambiguous sample image.

### I. Completion Report Format
Antigravity must report: vision provider/model and prompt constraints used; canonicaliser extension approach; confidence-propagation test result; failure-path test result; status of real-vs-placeholder photo testing; readiness for Phase 14.


---

## Phase 14 — Zero-Code Domain Adapter

### A. Objective
Implement the YAML-driven domain adapter that lets SANKET's entire department taxonomy, category labels, and routing thresholds switch from CM Helpline 1076 grievances to UP Tourism complaints with no code deployment — this is one of the project's two headline differentiators and must be demonstrably live, not a slide.

### B. Prerequisites
Phases 6–7 (canonicaliser and router already read taxonomy/threshold values rather than hardcoding them — if any hardcoded taxonomy reference slipped into earlier phases, this phase must find and fix it).

### C. Expected Outcome
A `domain_configs` table holds one or more validated YAML configurations (at minimum `jansunwai_1076` and `up_tourism`), an admin screen lets an operator preview and activate a different domain, and upon activation — with no code change or redeploy — new submissions are canonicalised and routed against the newly active taxonomy while prior grievances retain their original domain's labels (no retroactive relabeling).

### D. Antigravity Master Prompt

```
Continuing SANKET (Phases 4-13 deliver a complete multimodal intake,
canonicalisation, routing, dedup, analytics, and briefing pipeline for the
"jansunwai_1076" domain). This is PHASE 14 of 20 — ZERO-CODE DOMAIN
ADAPTER. This is one of SANKET's two core differentiators (the other being
confidence-gated abstention from Phase 7) — the switch must genuinely work
at runtime with no code deployment, and must be demoed live, so build it to
actually be demoed, not merely to exist.

YOUR TASK FOR PHASE 14 ONLY — ZERO-CODE DOMAIN ADAPTER:
1. Inspect Phases 6 and 7's canonicaliser and router code specifically for
   any place where department names, category lists, or thresholds are
   hardcoded as literals rather than read from the departments table or
   the routing config introduced in Phase 7. Fix any such hardcoding now —
   this phase cannot work correctly if it does.
2. Define a YAML schema for a domain configuration, covering at minimum:
   domain_name, departments (list of {code, name, categories: [...],
   subcategories per category if applicable}), confidence_threshold,
   urgency_rules (category → baseline urgency/SLA mapping), and any
   jurisdiction notes. Validate this schema strictly (e.g., with a
   Pydantic model or a JSON-schema validator) before ever accepting a
   config as active — invalid YAML must be rejected with a clear error,
   never partially applied.
3. Write two real example YAML configs: one for "jansunwai_1076" (using
   the 6 departments/categories already seeded in Phase 3) and one for
   "up_tourism" with a genuinely different, plausible taxonomy (e.g.,
   departments/categories such as Tourist Facilities, Heritage Site
   Maintenance, Guide/Tour Operator Complaints, Safety & Security,
   Hospitality Standards, Transport & Accessibility — adjust based on
   whatever UP Tourism reference material the team has gathered per A13).
4. Implement a domain_configs table (domain_name, yaml_content, is_active,
   activated_at) and backend endpoints: GET /admin/domain-configs (list
   all, show which is active), POST /admin/domain-configs (upload/validate
   a new YAML, store inactive), POST /admin/domain-configs/{id}/activate
   (validate again, then atomically mark this one active and all others
   inactive — document the exact atomicity approach, e.g., a single
   transaction).
5. Update the canonicaliser (Phase 6) and router (Phase 7) to load the
   currently active domain's departments/categories/threshold at the start
   of each processing run (not cached indefinitely in a way that would
   require a restart to pick up a switch) rather than referencing a single
   global taxonomy. Confirm existing grievances already stored under the
   previous domain are NOT retroactively relabeled when the domain
   switches — they retain their original department/category values and
   the domain they were created under.
6. Frontend: build /admin/domain showing the current active domain, a list
   of available configs with a preview of their taxonomy, and an
   "Activate" action with a confirmation step (since this changes live
   routing behaviour) — this is an internal/admin screen, full auth is out
   of scope per A3, but it should not be trivially reachable from the
   citizen-facing intake flow (keep it under a clearly separate route/nav
   section).
7. Write tests: an invalid YAML config is rejected without becoming active;
   activating a new domain correctly deactivates the previous one
   atomically; a grievance submitted AFTER switching to up_tourism is
   canonicalised/routed against the up_tourism taxonomy, not the old one;
   a grievance created BEFORE the switch retains its original jansunwai_
   1076 labels unchanged after the switch.
8. Manually verify the full live-switch scenario end to end: submit a
   1076-style grievance, confirm it routes against Jansunwai taxonomy;
   activate up_tourism via the admin screen; submit a tourism-style
   complaint; confirm it routes against the Tourism taxonomy with no code
   change or restart involved (note explicitly if a restart WAS required
   due to environment limitations, and treat that as a gap to resolve
   before Phase 18's demo rehearsal).

Report the YAML schema, both example configs created, the atomicity
approach for activation, test results for both the rejection and live-
switch scenarios, and your own manual verification transcript of the full
1076 → UP Tourism switch.
```

### E. Expected Files
- `/config/domains/jansunwai_1076.yaml`, `/config/domains/up_tourism.yaml`.
- `/backend/app/models/domain_config.py`.
- `/backend/app/api/admin.py` — list/upload/activate endpoints.
- `/backend/app/services/domain_loader.py`.
- `/frontend/app/admin/domain/page.tsx`.
- `/backend/tests/test_domain_adapter.py`.

### F. Testing Checklist
- [ ] Invalid YAML is rejected and never becomes active.
- [ ] Activating a domain atomically deactivates the previous one.
- [ ] A new submission after switching is processed against the newly active taxonomy.
- [ ] A pre-switch grievance's labels are unchanged after the switch.
- [ ] No hardcoded taxonomy literal remains anywhere in the canonicaliser or router.
- [ ] The live switch works with no code deployment or restart (or the need for one is explicitly flagged as a gap).

### G. Acceptance Criteria
- The 1076 ↔ UP Tourism switch is demonstrably live, verified by the manual end-to-end transcript.
- Historical data integrity is preserved across a domain switch.
- Config validation genuinely rejects malformed input rather than accepting it with silent defaults.

### H. Common Failure Scenarios
- **A code restart is required to pick up the new domain** → identify the caching/loading point causing this and fix it to load per-request or on an explicit cache-invalidation signal triggered by the activate endpoint; if truly unfixable in the time available, document it honestly as a known limitation for Phase 18/19.
- **Hardcoded taxonomy strings surface late**, breaking the switch for one department but not others → audit systematically (grep for department name literals) rather than fixing only what the first test case reveals.

### I. Completion Report Format
Antigravity must report: YAML schema and both example configs; atomicity mechanism for activation; audit results for hardcoded taxonomy removal; test results; the full manual switch-demo transcript; whether a restart was needed (and if so, flagged honestly); readiness for Phase 15.

---

## Phase 15 — Evaluation Harness

### A. Objective
Build the 150-case gold evaluation set infrastructure, the keyword-router baseline, and the pytest-based harness that computes top-1/top-3 accuracy, coverage-at-precision, urgency MAE, cluster purity, p95 latency, and cost-per-1000, broken down by language and district — this is SANKET's second core differentiator (the project "measures itself") and must produce real numbers from the real pipeline, not illustrative placeholders.

### B. Prerequisites
Phases 6, 7, and 9 complete (canonicalisation, routing/abstention, and deduplication all produce real, measurable outputs to evaluate against).

### C. Expected Outcome
A `GET /eval/scorecard` endpoint (and a `/eval` dashboard page) shows live-computed metrics against the 150-case gold set and the keyword baseline, re-runnable on demand, with results broken down by language and by district, and stored historically in `eval_runs` for trend comparison.

### D. Antigravity Master Prompt

```
Continuing SANKET (Phases 4-14 deliver a complete, working multimodal
pipeline with text/voice/photo intake, redaction, canonicalisation,
routing/abstention, dedup, analytics, briefing, and the domain adapter).
This is PHASE 15 of 20 — EVALUATION HARNESS. This phase proves the system's
claimed accuracy with real, re-runnable measurements — it must not report
numbers that were not actually computed by running the real pipeline
against the real gold set.

YOUR TASK FOR PHASE 15 ONLY — EVALUATION HARNESS:
1. Inspect the current pipeline (Phases 6, 7, 9) and confirm each stage
   exposes what's needed to evaluate it: canonicalisation output
   (department/category/district + confidence), routing decision
   (auto_routed/abstained), urgency score, and cluster assignment.
2. Implement eval_gold_cases table and a loader for a gold-set JSONL file
   (/eval/gold_set.jsonl) with fields: id, raw_input, input_mode (text
   only for MVP unless voice/photo gold cases are also prepared),
   expected_department, expected_urgency (1-5), expected_district,
   is_duplicate (bool, paired with a duplicate_of id where true),
   is_edge_case (bool), edge_case_type (optional: dialect_extreme,
   multi_department, ambiguous_urgency, photo_only, etc.), language
   (hindi/awadhi/bhojpuri/english). If the actual 150 hand-labelled cases
   referenced in the project brief exist as a file somewhere in this
   environment, load and use them; if they do not exist here, generate a
   clearly-labelled placeholder gold set of a smaller size (e.g., 30-50
   cases) covering the same distribution shape (6 departments x 5
   districts, with edge cases included), and flag loudly in your report
   that the full 150-case hand-labelled set from the team's prior research
   must be substituted in before the real demo — do not claim to have
   evaluated against 150 real cases if you have not.
3. Implement /backend/app/services/baseline_router.py: a genuinely simple
   keyword-matching router (e.g., a department -> keyword list mapping,
   first/best keyword match wins, no AI call) with NO abstention (always
   produces a guess) — this is the comparison point the brief specifies at
   ~40-45% accuracy; do not artificially weaken or strengthen it to hit
   that number, let it be what it actually is when run against the gold
   set and report the real result even if it differs from the brief's
   estimate.
4. Implement /backend/app/services/eval_harness.py computing, for a given
   run against the gold set, run through the REAL SANKET pipeline
   (canonicaliser + router, not a shortcut):
   - top-1 accuracy: fraction where predicted department == expected
     department
   - top-3 accuracy: if the canonicaliser/router can produce a ranked
     top-3 (if not already supported, extend it minimally to expose the
     top-3 candidate departments by confidence, without changing the
     actual auto-route decision logic from Phase 7) fraction where
     expected department is within the top 3
   - coverage @ precision: for a range of confidence thresholds, compute
     the fraction of cases auto-routed (coverage) and the accuracy among
     only those auto-routed cases (precision); report the coverage value
     at the threshold where precision is >= 95% (and separately at the
     system's currently configured threshold from Phase 7)
   - urgency MAE: mean absolute error between predicted and expected
     urgency scores
   - cluster purity: for gold cases marked is_duplicate, the fraction
     correctly clustered with their true duplicate pair/group by the
     Phase 9 deduplicator
   - p95 latency: measured wall-clock time from submission to routing
     decision across the gold-set run (real measurement, not estimated)
   - cost per 1000: measured token usage x actual provider pricing across
     the gold-set run, extrapolated to a 1000-complaint basis (real
     measurement; full cost tracing infrastructure arrives in Phase 16,
     but this phase needs at least a basic token-count x price-per-token
     calculation to produce a real number now)
   Also compute every metric broken down by language and by district, not
   only in aggregate.
5. Implement GET /eval/scorecard (returns the latest eval_runs row) and
   POST /eval/run (re-runs the full gold set through the real pipeline and
   the baseline, stores a new eval_runs row, returns it).
6. Set up pytest integration: a test that runs the harness against the
   gold set and asserts on structural correctness (the harness runs
   without error and returns well-formed metrics) rather than asserting on
   exact accuracy numbers (which will vary by environment/data) — flag any
   metric result that falls dramatically short of the brief's targets
   (e.g., accuracy under 50%) as a finding to report honestly, not to hide
   or silently exclude from the scorecard.
7. Frontend: build /eval showing SANKET's metrics next to the baseline's,
   per-metric and broken down by language/district, with a "Re-run
   evaluation" button calling POST /eval/run and showing a loading state
   while it runs.
8. Write the eval set JSONL loader test, the baseline router test (against
   a few known keyword cases), and the end-to-end harness test (runs
   against the current gold set file present in this environment and
   returns all required metrics).

Report: the actual size and source of the gold set used (150 real
hand-labelled cases, or a flagged smaller placeholder set and why);
the ACTUAL computed metric values from running the real pipeline and real
baseline against that gold set (do not estimate or assume the brief's
target numbers — report what you genuinely measured); and an honest
comparison against the brief's targets, flagging any significant gap.
```

### E. Expected Files
- `/eval/gold_set.jsonl`.
- `/backend/app/models/eval_gold_case.py`, `/backend/app/models/eval_run.py`.
- `/backend/app/services/baseline_router.py`, `/backend/app/services/eval_harness.py`.
- `/backend/app/api/eval.py`.
- `/frontend/app/eval/page.tsx`.
- `/backend/tests/test_eval_harness.py`, `/backend/tests/test_baseline_router.py`.

### F. Testing Checklist
- [ ] Gold set loader correctly parses all required fields from the JSONL file.
- [ ] Baseline router produces a department guess for every case with no abstention.
- [ ] Harness computes all seven required metrics (top-1, top-3, coverage@precision, urgency MAE, cluster purity, p95 latency, cost/1000) from a real pipeline run, not hardcoded values.
- [ ] Metrics are broken down by language and by district, not only aggregate.
- [ ] `POST /eval/run` produces a fresh, re-computed `eval_runs` row each time it's called.

### G. Acceptance Criteria
- All reported metrics are genuinely computed from a real run against the actual gold set present in this environment, with gold-set provenance (real 150 vs flagged placeholder) stated honestly.
- The comparison against the brief's target numbers is reported truthfully, including any shortfall.

### H. Common Failure Scenarios
- **Real 150-case hand-labelled gold set not present in this environment** → use and clearly flag a smaller placeholder set; this must be resolved by the human before judging, not silently left as-is.
- **Measured accuracy is well below the brief's 85%/95% targets** → report it honestly as a finding; do not adjust the harness to produce a more flattering number. Use this as a signal to revisit prompt design in Phase 6 if time allows, which is a legitimate and expected outcome of having a real evaluation harness.

### I. Completion Report Format
Antigravity must report: gold-set size/provenance (real vs placeholder, explicitly flagged); actual measured values for all seven metrics, in aggregate and by language/district; comparison against brief targets with honest gap reporting; test results; readiness for Phase 16.

---

## Phase 16 — Observability & Cost Monitoring

### A. Objective
Wire Langfuse tracing into every LLM/ASR/vision call, capture token usage and cost per call, and expose a real, continuously-updated cost meter and latency monitoring — replacing Phase 15's one-off cost/latency calculation with always-on observability.

### B. Prerequisites
Phases 6, 11, 12, 13 (every external AI call point already exists and needs to be instrumented).

### C. Expected Outcome
Every LLM, ASR, and vision call across canonicalisation, briefing generation, voice transcription, and image tagging is traced in Langfuse with model, tokens, latency, and cost. A running cost-per-1000-complaints meter and error-rate/latency dashboard are available via API and surfaced on the heatmap/analytics view (the "₹X spent today, Y complaints processed, Z auto-routed" cost meter from the brief's mockup spec).

### D. Antigravity Master Prompt

```
Continuing SANKET (Phases 6, 11, 12, 13 each make real external AI calls:
canonicalisation, Hindi briefing generation, voice ASR, image vision
tagging). This is PHASE 16 of 20 — OBSERVABILITY & COST MONITORING. Every
external call made anywhere in the system from this phase forward must be
traced; do not leave any call point uninstrumented.

YOUR TASK FOR PHASE 16 ONLY — OBSERVABILITY & COST MONITORING:
1. Inspect every external API call site across the codebase: the LLM
   client used by the canonicaliser (Phase 6) and briefing generator
   (Phase 11), the ASR service (Phase 12), and the vision tagger (Phase
   13). List every call site explicitly before instrumenting it, so none
   are missed.
2. Integrate the Langfuse SDK into /backend/app/core (a shared tracing
   client), and wrap each call site above with a trace capturing: model
   name/version, input token count, output token count, latency (ms),
   computed cost (based on known provider pricing per token/call), success/
   failure, and a reference to the grievance_id the call was for (never the
   raw unredacted content, and never any value that reduces the PII
   protections established in Phase 5).
3. Implement a /backend/app/services/cost_meter.py that aggregates traced
   cost and complaint-processed counts over a rolling window (e.g., today,
   last 24h) and computes a live cost-per-1000-complaints figure from real
   traced spend, not the one-off Phase 15 estimate (Phase 15's number was
   a point-in-time gold-set measurement; this phase's number is a live,
   continuously updating operational figure — both should now agree in
   methodology, i.e., real tokens x real pricing, but Phase 16's is
   always-current).
4. Implement GET /analytics/cost-meter returning: total spend in the
   window, complaints processed, complaints auto-routed vs abstained,
   and cost-per-1000 — exactly matching the brief's dashboard mockup
   spec ("₹X spent today, Y complaints processed, Z auto-routed").
5. Implement GET /analytics/system-health (or extend the existing /health
   from Phase 1) to report: p95/p99 latency per call type (canonicalise/
   ASR/vision/briefing) over a rolling window, and error rate per call
   type — computed from real traced calls, not estimated.
6. Frontend: add a compact cost-meter widget to /heatmap (per the brief's
   mockup) showing the live figures from step 4, and ensure the existing
   /eval scorecard page can optionally pull from this live data as a
   cross-check against its own point-in-time measurement.
7. Ensure tracing failures (e.g., Langfuse temporarily unreachable) never
   block or fail the actual grievance pipeline — tracing must be
   best-effort/fire-and-forget with respect to the critical path, verified
   by a test that simulates a tracing-backend failure and confirms the
   grievance is still processed successfully.
8. Write tests: a successful LLM call produces a corresponding trace with
   correct token/cost/latency fields; a simulated tracing-backend outage
   does not prevent the underlying grievance from being processed; the
   cost-meter aggregation correctly sums multiple traced calls into the
   expected total.

Report every call site instrumented (confirm none were missed), the actual
provider pricing assumptions used for cost calculation, a sample live
cost-meter reading from your own test run, and the result of the
tracing-failure resilience test.
```

### E. Expected Files
- `/backend/app/core/tracing.py`.
- `/backend/app/services/cost_meter.py`.
- Updated `/backend/app/api/analytics.py` — cost-meter, system-health endpoints.
- `/frontend/components/CostMeterWidget.tsx`.
- `/backend/tests/test_tracing.py`, `/backend/tests/test_cost_meter.py`.

### F. Testing Checklist
- [ ] Every external call site (canonicaliser, briefing, ASR, vision) is confirmed traced — checked against the explicit list from inspection.
- [ ] Trace records include model, tokens, latency, cost, success/failure, and grievance_id reference only (no raw content).
- [ ] Cost-meter aggregation produces correct totals from a known set of traced calls.
- [ ] A simulated Langfuse outage does not block grievance processing (tested).
- [ ] System-health endpoint reports real, non-hardcoded latency/error figures.

### G. Acceptance Criteria
- 100% of external AI call sites are instrumented, verified against an explicit inventory.
- Tracing is fail-safe with respect to the core pipeline.
- Cost-meter figures are real, traced measurements matching the dashboard mockup's intent.

### H. Common Failure Scenarios
- **A call site is missed** (e.g., a retry path in Phase 6's canonicaliser isn't wrapped) → the explicit inventory step in item 1 exists specifically to catch this; re-check after instrumenting.
- **Langfuse account/keys not available in this environment** → implement a local-file trace fallback so cost/latency data is still captured for Phase 15/18, and flag the cloud integration as pending real credentials.

### I. Completion Report Format
Antigravity must report: full call-site inventory and instrumentation confirmation; pricing assumptions; sample cost-meter/system-health readings; tracing-resilience test result; readiness for Phase 17.


---

## Phase 17 — Responsible AI & Security Validation

### A. Objective
Audit the entire system built so far against every Responsible AI commitment in the brief (PII protection, confidence transparency, abstention, immutable audit trail, human override, no auto-closure, data access safeguards, language/district equity) and every basic security practice, fixing gaps found rather than only documenting them.

### B. Prerequisites
Phases 1–16 complete — this phase validates the whole system, it does not add new user-facing features.

### C. Expected Outcome
A written validation report confirming (with evidence, not assertion) that every Responsible AI safeguard actually works as designed, a basic security pass (no leaked secrets, no obvious injection/auth gaps) is complete, and language-wise/district-wise accuracy figures are visible from the Phase 15 harness. Any gap found is either fixed in this phase or explicitly logged as a known limitation for Part D.

### D. Antigravity Master Prompt

```
Continuing SANKET (Phases 1-16 deliver the complete functional pipeline,
dashboard, analytics, domain adapter, evaluation harness, and
observability). This is PHASE 17 of 20 — RESPONSIBLE AI & SECURITY
VALIDATION. This phase does not add features; it verifies, with evidence,
that the safeguards claimed throughout this build actually hold, and fixes
anything that doesn't.

YOUR TASK FOR PHASE 17 ONLY — RESPONSIBLE AI & SECURITY VALIDATION:
1. PII protection: re-verify (do not just re-read Phase 5's report, run a
   fresh check) that no raw PII can reach any external API call site
   identified in Phase 16's inventory. Trace one real submission containing
   a synthetic Aadhaar number and phone number end to end and confirm by
   inspecting actual logs/traces/DB rows that the value never appears
   unredacted outside the initial intake request handling.
2. Confidence transparency: confirm every place confidence is computed
   (Phase 6/7/12/13) is actually surfaced to officers in the dashboard
   (Phase 8), not computed and then hidden. If any confidence value is
   computed but never shown anywhere in the UI, fix the dashboard to show
   it.
3. Abstention: re-run (or write if missing) a test that forces a
   low-confidence case through the full pipeline and confirms it lands in
   the officer review queue with status="abstained" and a specific reason,
   never auto-routed.
4. Immutable audit trail: attempt to update or delete an existing
   audit_log row directly (via the application's data access layer, not
   raw DB admin access) and confirm it is rejected. Confirm every
   state-changing action across the whole system (create, canonicalise,
   route/abstain, override) has produced a corresponding audit_log entry
   by spot-checking a grievance that has been through several of these
   states.
5. Human override: confirm again that override requires a non-empty reason
   and that overriding never deletes the prior AI decision's audit history
   (re-run Phase 8's test plus a fresh manual check).
6. No auto-closure: grep/search the entire codebase for any code path that
   sets a grievance's status to "closed" automatically (without an explicit
   human action) and confirm none exists. If a "closed" status/transition
   exists at all in the schema, confirm the only way to reach it is through
   a human-initiated action (even if the UI for a dedicated "close" button
   wasn't explicitly requested elsewhere in this plan, verify no automatic
   path reaches it).
7. Data access safeguards: confirm, per NFR5/NFR6, that no API key appears
   in any frontend-reachable code or network payload (re-run the Phase 1
   check across the now-much-larger frontend codebase), and that demo/seed
   data contains no real citizen PII anywhere (audit the seed scripts from
   Phase 3 and any dedup demo data from Phase 9).
8. Language and district equity: using Phase 15's evaluation harness
   output broken down by language and district, check whether any
   language or district shows a meaningfully worse accuracy/coverage than
   others. Document the actual gap found (do not assume equity; report
   the real numbers). This phase does not need to close an equity gap if
   one exists (that may require more training/eval data than is available
   in 24 hours), but it must be reported honestly, not hidden.
9. Basic security pass: confirm .env files are git-ignored across both
   frontend and backend; confirm there is no SQL built via raw string
   concatenation with user input (ORM parameterised queries only); confirm
   file upload endpoints (voice, photo) validate file type/size and do not
   allow arbitrary file execution; confirm CORS is scoped, not wildcard, on
   anything beyond local development convenience.
10. Compile all findings into a single
    /docs/RESPONSIBLE_AI_SECURITY_VALIDATION.md report: for each item
    above, state what was checked, what evidence was gathered, and
    PASS/FAIL/GAP-LOGGED with a one-line description of any gap and
    whether it was fixed in this phase or deferred (and why).

Do not mark anything PASS without the evidence described above actually
having been gathered in this phase. A gap found and fixed is good news to
report; a gap found and only described is also acceptable, but must be
labelled as such, never silently passed over.
```

### E. Expected Files
- `/docs/RESPONSIBLE_AI_SECURITY_VALIDATION.md`.
- Any targeted fixes to files from earlier phases where a gap was found (e.g., a missing confidence display, a missed call-site redaction check).
- `/backend/tests/test_responsible_ai_validation.py` (automatable checks from the list above, where feasible as tests).

### F. Testing Checklist
- [ ] A synthetic-PII test submission is traced end to end with no unredacted leakage observed.
- [ ] Every computed confidence value has a corresponding UI surface point.
- [ ] Forced low-confidence abstention test passes.
- [ ] Direct audit_log update/delete attempt is rejected.
- [ ] No automatic path to `status="closed"` exists anywhere in the codebase.
- [ ] No API key found in frontend code (fresh grep across the full, current frontend).
- [ ] Seed/demo data audited and confirmed free of real PII.
- [ ] Language/district equity figures pulled from Phase 15 and reported honestly.

### G. Acceptance Criteria
- Every Responsible AI claim made in Part A/A2 is backed by fresh evidence gathered in this phase, not assumption.
- Every item is explicitly PASS, FAIL (and fixed), or GAP-LOGGED (and deferred with reason) — nothing is left unverified.

### H. Common Failure Scenarios
- **A confidence value is computed in Phase 6/7 but never wired into the Phase 8 UI** → fix the dashboard binding now; this is exactly the kind of gap this phase exists to catch.
- **An equity gap is found between Hindi and Awadhi/Bhojpuri accuracy** → report it honestly in Part D's Responsible AI checklist and known limitations; this is expected and should not be hidden or papered over.

### I. Completion Report Format
Antigravity must report: the full validation report content (or its file path); PASS/FAIL/GAP-LOGGED status per item with evidence summary; any fixes made during this phase; readiness for Phase 18.

---

## Phase 18 — Integration Testing & Demo Preparation

### A. Objective
Run complete end-to-end tests across every feature, build the full demo dataset (the ~1,500 complaints and the gold set), create the one-command demo seed script, and produce a judge-ready, rehearsed run-of-show so the live demonstration (Part C) goes smoothly.

### B. Prerequisites
Phases 1–17 complete — this phase integrates and rehearses everything already built; it should surface very few, if any, new bugs if earlier phases' acceptance criteria were genuinely met.

### C. Expected Outcome
A single command resets the database and seeds it with the full demo dataset (~1,500 complaints across text/voice/photo, the duplicate cluster scenario, the spike scenario, the gold eval set) in a known-good state. Every feature from Phase 4 through Phase 16 has been exercised end to end at least once in an integration run, failure scenarios have been tested deliberately (not just happy paths), and a step-by-step judge demo script exists matching Part C of this document.

### D. Antigravity Master Prompt

```
Continuing SANKET (Phases 1-17 deliver the complete, validated system).
This is PHASE 18 of 20 — INTEGRATION TESTING & DEMO PREPARATION. This
phase does not add new features. It proves the whole system works together
under realistic conditions and prepares the exact sequence that will be
shown to judges.

YOUR TASK FOR PHASE 18 ONLY — INTEGRATION TESTING & DEMO PREPARATION:
1. Build /backend/scripts/seed_demo.py as the single, idempotent,
   one-command entry point that: resets the database to a clean state
   (dropping and re-applying migrations, or truncating application tables
   — document which), seeds departments/districts/blocks (Phase 3),
   loads/generates the ~1,500 demo complaints across the IN-SCOPE
   dimensions (6 departments x 5 districts, mixed text/voice/photo input
   modes, drawn from the public + synthetic sources described in the
   brief), seeds the deliberate duplicate-cluster scenario (Phase 9) and
   the spike scenario (Phase 10), loads the gold evaluation set (Phase
   15), and activates the "jansunwai_1076" domain as the starting state
   (per Phase 14) ready for a live switch demo. Running this script twice
   in a row must produce the same clean state both times, not duplicate
   or corrupt data.
2. Write and run a full end-to-end integration test suite exercising, in
   one continuous run against the seeded demo data: text intake → PII
   redaction → canonicalisation → routing/abstention → dashboard query →
   human override → dedup cluster retrieval → heatmap/trends/spike query →
   Hindi briefing generation → voice intake → image intake → domain
   config listing and a live switch → eval scorecard computation → cost
   meter reading. Confirm each step's actual output (not just a 200
   status code) matches what that phase's original acceptance criteria
   required.
3. Deliberately test failure scenarios end to end, not just unit-level:
   submit with the LLM API key temporarily misconfigured/unreachable (does
   the system abstain gracefully across the whole stack, including the
   frontend showing an honest state, not a frozen spinner or a crash?);
   submit a very short/ambiguous text (does it correctly abstain rather
   than guess?); submit an audio file that fails to transcribe; submit an
   unsupported image file type; attempt an override with an empty reason
   from the actual UI, not just the API. Record pass/fail for each with
   what was actually observed.
4. Run a performance check against the seeded ~1,500-complaint volume:
   confirm dashboard list/filter queries, heatmap aggregation, and the
   eval harness run all complete in reasonable time (tie this back to
   NFR1's p95 latency target for the text-intake-to-routing path
   specifically, and report actual observed dashboard/heatmap response
   times even though they weren't given a formal NFR, so the team knows if
   anything needs optimisation before judging).
5. Walk through the exact Part C demo sequence of this playbook step by
   step against the seeded data, in order, and confirm every expected
   visible output actually appears as described. Note any step where the
   seeded data doesn't produce a compelling/visible result (e.g., the
   spike alert doesn't fire with current seed volumes, or the duplicate
   cluster count looks too small to be impressive) and adjust the seed
   data generation to fix it — the demo must not depend on getting lucky
   with random synthetic data.
6. Produce /docs/DEMO_RUN_SHEET.md: the exact click-by-click/say-this
   sequence for the live demo, cross-referenced to Part C, including
   exact sample inputs to use (the specific Hindi text, the specific
   audio file name, the specific photo file name) so the demo is
   rehearsable and repeatable, not improvised live.
7. Confirm one-command recovery: if something breaks mid-rehearsal, running
   seed_demo.py again should return the system to the exact known-good
   starting state within a reasonable time (document how long it takes).

Report: the exact seed_demo.py behaviour and timing; full integration test
results (pass/fail per step listed in item 2); failure-scenario test
results (item 3); performance numbers observed (item 4); any seed-data
adjustments made to ensure the demo is reliably compelling (item 5); and
confirm /docs/DEMO_RUN_SHEET.md is complete and matches Part C.
```

### E. Expected Files
- `/backend/scripts/seed_demo.py`.
- `/backend/tests/test_integration_e2e.py`.
- `/docs/DEMO_RUN_SHEET.md`.
- Any seed-data adjustments needed to make the demo reliably compelling (e.g., tuned duplicate-cluster size, spike volume).

### F. Testing Checklist
- [ ] `seed_demo.py` run twice in a row produces an identical, clean known-good state both times.
- [ ] Every pipeline stage listed in item 2 is exercised in one continuous run with output verified against original phase acceptance criteria.
- [ ] Each deliberate failure scenario (LLM outage, ASR failure, bad image, empty override reason) is confirmed to fail gracefully, not crash or hang.
- [ ] Dashboard/heatmap/eval response times at full demo data volume are recorded and reasonable.
- [ ] The full Part C demo sequence has been rehearsed once against seeded data with every expected output confirmed visible.

### G. Acceptance Criteria
- A single command reliably produces a demo-ready system state.
- All failure scenarios degrade gracefully, confirmed by direct observation, not assumption.
- The demo run sheet is complete, specific, and has been proven to work by an actual rehearsal.

### H. Common Failure Scenarios
- **Seed script is not idempotent and demo data grows/corrupts on re-run** → fix before trusting it on demo day; this is exactly why item 7's recovery check exists.
- **A feature that passed its own phase's tests fails when run against full demo volume or in sequence with other features** (e.g., a race condition between async canonicalisation and an immediate dashboard query) → this is the most important class of bug this phase exists to catch; do not treat such findings as "someone else's phase's bug," fix them here.

### I. Completion Report Format
Antigravity must report: seed script behaviour/timing; full integration and failure-scenario test results; performance numbers; seed-data tuning changes made; confirmation the demo run sheet matches a successfully rehearsed run; explicit go/no-go recommendation for Phase 19.

---

## Phase 19 — Deployment & Production Readiness

### A. Objective
Deploy the fully integrated, tested SANKET MVP to an environment judges can access (or confirm a reliable local-demo fallback), document environment variables, CORS, logging, health checks, and backup strategy, and produce an honest production-limitations document distinguishing "deploy-ready" from "needs department partnership to go further."

### B. Prerequisites
Phase 18 complete — the system is integration-tested and demo-rehearsed before being deployed anywhere judges might touch it independently.

### C. Expected Outcome
The frontend and backend are deployed (or a documented, tested local-run fallback exists if live deployment isn't feasible/necessary for this hackathon's judging format), with environment variables, CORS, and health checks confirmed working in the deployed environment exactly as they did locally, a backup/restore approach documented for the database, and a clear, honest `/docs/PRODUCTION_READINESS.md` distinguishing what's genuinely deploy-ready from what explicitly requires government department partnership (API write-back access, telephony integration, 75-district data) before it could go further.

### D. Antigravity Master Prompt

```
Continuing SANKET (Phase 18 delivered a fully integration-tested,
demo-rehearsed system with a one-command demo seed). This is PHASE 19 of
20 — DEPLOYMENT & PRODUCTION READINESS, the final build phase before demo
preparation closes.

YOUR TASK FOR PHASE 19 ONLY — DEPLOYMENT & PRODUCTION READINESS:
1. Confirm with the team (or infer from the hackathon's stated judging
   format, if known) whether judges will access SANKET via a deployed URL
   or via a local demo on the team's own machine. Do not assume live
   deployment is required if local demo is the actual format — deploying
   unnecessarily under time pressure is itself a risk. If deployment IS
   needed, proceed with steps 2-6; if not, proceed directly to step 7's
   documentation with "local demo" as the confirmed approach, and still
   complete steps 8-9.
2. If deploying: choose and document the actual target (e.g., frontend to
   Vercel or a container host, backend to Railway/Render/a Docker Compose
   host, database to a managed Postgres instance with pgvector support
   confirmed available on that provider). Do not pick a deployment target
   that silently breaks the pgvector/fallback decision made in Phase 0 —
   verify explicitly.
3. Set environment variables in the deployment target matching
   .env.example from Phase 1 (real values, provisioned by the human
   outside of this automated process — do not generate or guess real
   secret values).
4. Configure CORS for the deployed frontend origin specifically (no
   wildcard), confirm the deployed frontend can reach the deployed
   backend, and confirm /health (Phase 1) reports all components healthy
   in the deployed environment, not just locally.
5. Confirm logs are accessible (via the hosting provider's log viewer or
   an equivalent) for post-demo debugging if something goes wrong during
   judging.
6. Document a backup/restore approach for the database appropriate to the
   24-hour-hackathon context: at minimum, a documented command to export
   the current demo-seeded database state to a file and restore from it,
   so a mid-demo data corruption can be recovered from quickly without
   re-running the full seed script if time is tight.
7. Write /docs/PRODUCTION_READINESS.md covering explicitly: what is
   genuinely deploy-ready today (list each MVP feature from A3 and mark
   it), what needs department partnership before it could go beyond demo
   scope (real 1076/Jansunwai write-back API access, live telephony,
   75-district rollout requiring full LGD data and taxonomy per the OUT
   OF SCOPE list in the brief, multi-tenant auth), and what the team
   explicitly chose not to build and why (fine-tuned custom models, mobile
   app) — be honest about every gap, this document is read by evaluators
   who will judge feasibility understanding, not just the demo itself.
8. Produce a final /docs/KNOWN_LIMITATIONS.md distinct from the production
   readiness doc: technical debt incurred under the 24-hour constraint
   (e.g., any fallback adopted in Phase 0, any gap logged in Phase 17,
   any equity gap found in Phase 17, the gold-set size actually used in
   Phase 15 if it was a placeholder rather than the full 150 cases, any
   phase 18 performance finding that wasn't fully resolved).
9. Run one final full health check across the actual judging-day
   configuration (deployed or local, per step 1's decision) and record the
   result as the last entry in this phase's completion report.

Report: the judging-format decision made and why; if deployed, the exact
deployment targets and a confirmed-working deployed /health result; backup/
restore commands documented; the full content (or file paths) of
PRODUCTION_READINESS.md and KNOWN_LIMITATIONS.md; and the final health
check result as of completing this phase.
```

### E. Expected Files
- Deployment configuration (e.g., `vercel.json`, `Dockerfile`(s), `docker-compose.yml`) — only if live deployment is the confirmed path.
- `/docs/PRODUCTION_READINESS.md`.
- `/docs/KNOWN_LIMITATIONS.md`.
- `/docs/BACKUP_RESTORE.md`.

### F. Testing Checklist
- [ ] `/health` reports all components healthy in the final judging-day configuration (deployed or local).
- [ ] No secret values are present in any deployment configuration file committed to the repo.
- [ ] CORS is correctly scoped to the actual frontend origin being used on judging day.
- [ ] Backup/restore commands have been tested at least once (export, then successfully restore from the export).
- [ ] `PRODUCTION_READINESS.md` and `KNOWN_LIMITATIONS.md` both exist and are specific, not generic boilerplate.

### G. Acceptance Criteria
- The judging-day access method is deliberately chosen and confirmed working, not assumed.
- Production-readiness and limitations documentation is honest and specific enough to answer a judge's feasibility question directly.
- A tested recovery path exists for the demo-day database.

### H. Common Failure Scenarios
- **Live deployment introduces new environment differences** (e.g., a managed Postgres provider without pgvector support) that break something that worked locally → verify this explicitly in step 2 before committing to a provider, not after deploying.
- **Deployment eats remaining hackathon time better spent on Phase 18 rehearsal** → re-confirm step 1's judging-format decision early; if local demo is sufficient and acceptable, do not deploy just because deployment was listed as a phase.

### I. Completion Report Format
Antigravity must report: judging-format decision and rationale; deployment details and confirmed deployed health check (if applicable); backup/restore test result; confirmation both documentation files are complete and specific; final end-of-build health check result; explicit statement that the MVP build (Phases 0-19) is complete and ready for Part D's final validation.


---

# PART C — LIVE DEMONSTRATION PLAN

This is the judge-facing run of show. It assumes Phase 18's demo seed has been run and Phase 19's final health check has passed. Each step names the exact feature it demonstrates, whether it runs against **LIVE** external AI calls or **PRE-SEEDED** data, and the visible output judges should see.

| # | Step | Feature Demonstrated | Live / Pre-seeded | Expected Visible Output |
|---|---|---|---|---|
| 1 | Submit a prepared Hindi complaint ("CM sahib, ward 12 ka handpump 3 mahine se kharab hai") via the Intake screen | Hindi complaint submission (Phase 4) | LIVE | Ticket ID issued instantly; status moves pending → processing |
| 2 | Point out (on a secondary screen or via the API/log view, briefly) that the stored text shows redaction placeholders if PII was present in the sample | PII redaction (Phase 5) | LIVE (redaction runs on every submission; use a sample containing a synthetic Aadhaar/phone to make this visible) | Redacted text shown in place of raw Aadhaar/phone/name |
| 3 | Show the result card populate with department, category, district, confidence | AI extraction into GrievanceObject (Phase 6) | LIVE | Department = e.g. "Water Supply," category = "Handpump Repair," confidence displayed |
| 4 | Point to the routing reason and SLA/urgency shown | Department routing + urgency/SLA (Phase 7) | LIVE | Written reason, urgency badge, SLA days |
| 5 | Submit a second, deliberately vague/ambiguous prepared input | Confidence-based abstention | LIVE | Status = "Abstained," reason naming the specific weak field, case appears in human review queue, not silently routed |
| 6 | Switch to the Officer Dashboard, show the queue with both tickets | Officer dashboard (Phase 8) | PRE-SEEDED (full queue) + LIVE (the two new tickets just created) | Filterable queue, confidence bars, urgency badges, status chips |
| 7 | Open the abstained ticket, override it with a reason | Human override (Phase 8) | LIVE | Status updates to "Overridden," audit history shows both the AI decision and the override |
| 8 | Open a pre-seeded ticket that is part of the duplicate scenario | Duplicate complaint detection (Phase 9) | PRE-SEEDED | "47 similar complaints merged" badge, master ticket view listing members |
| 9 | Switch to District Heatmap | District heatmap (Phase 10) | PRE-SEEDED | Map shaded by density, top-5 categories panel, backlog chart |
| 10 | Point to the spike alert banner | Spike detection (Phase 10) | PRE-SEEDED | "Ward 12 waterlogging: 34 complaints in 48 hours — escalate?" style alert |
| 11 | Show the Hindi daily briefing panel | Hindi daily briefing (Phase 11) | PRE-SEEDED (generated at seed time) or LIVE refresh on click | 5-line Hindi summary matching the visible aggregate numbers |
| 12 | Record or upload a prepared Awadhi/Bhojpuri voice clip on Intake | Voice intake (Phase 12) | LIVE | Transcription → redaction → extraction → routing sequence visibly progresses; transcript + confidence shown |
| 13 | Upload a prepared civic-issue photo on Intake | Image intake (Phase 13) | LIVE | Evidence tags shown with confidence; routed or abstained based on tag confidence |
| 14 | Go to Domain Adapter admin screen, show active domain = "jansunwai_1076," activate "up_tourism" | Zero-code domain adapter (Phase 14) | LIVE | Confirmation step, then active domain switches with no redeploy |
| 15 | Submit a prepared UP-Tourism-style complaint immediately after the switch | Domain adapter proof point | LIVE | Routed against Tourism taxonomy (e.g., department = "Tourist Facilities"), proving the switch took effect instantly |
| 16 | Open the Evaluation Scorecard | Live evaluation scorecard (Phase 15) | PRE-SEEDED gold-set run, optionally re-run LIVE via the "Re-run evaluation" button | Top-1/top-3 accuracy, coverage@precision, urgency MAE, cluster purity, p95 latency, cost/1000, SANKET vs. keyword baseline, broken down by language/district |
| 17 | Point to the cost meter widget | Cost monitoring (Phase 16) | LIVE (reflects the session's actual calls) | "₹X spent today, Y complaints processed, Z auto-routed" |

**Closing note for judges:** explicitly state which features were shown against the live model calls just made in front of them (steps 1, 3, 4, 5, 7, 12, 13, 14, 15, 17, and the optional live re-run in 16) versus which used pre-seeded demo data representing the ~1,500-complaint dataset and 150-case gold set that could not be narrated complaint-by-complaint in a short demo slot (steps 6's full queue, 8, 9, 10, 11's initial generation, 16's baseline numbers) — this transparency is itself consistent with SANKET's Responsible AI posture of never overstating what's shown.

---

# PART D — FINAL VALIDATION

## D1. Project-Wide Acceptance Checklist

- [ ] All 20 phases (0–19) have been executed in Antigravity and their individual Acceptance Criteria met.
- [ ] Every feature in A3 marked "MVP" is demonstrable per Part C.
- [ ] No feature marked "Future" has been silently promised as working.
- [ ] `seed_demo.py` runs cleanly and idempotently as of the final build state.
- [ ] `/docs/RESPONSIBLE_AI_SECURITY_VALIDATION.md`, `/docs/PRODUCTION_READINESS.md`, `/docs/KNOWN_LIMITATIONS.md`, and `/docs/DEMO_RUN_SHEET.md` all exist and are current.
- [ ] Final `/health` check (Phase 19) passes in the actual judging-day configuration.

## D2. Feature-to-Phase Traceability Matrix

| Feature (from A3) | Owning Phase(s) |
|---|---|
| Hindi/English/Urdu text intake | 4 |
| PII redaction | 5 |
| LLM canonicalisation → GrievanceObject | 6 |
| Department/category/subcategory classification | 6 |
| District/block mapping (UP LGD) | 3, 6 |
| Per-field confidence scoring | 6 |
| Urgency scoring + SLA estimate | 7 |
| Confidence-gated abstention | 7 |
| Written routing reasons | 7 |
| Officer dashboard (queue/filters/detail) | 8 |
| Human override + reason capture | 8 |
| Immutable audit log | 3, 8, 17 |
| Duplicate detection (BGE-M3 + HDBSCAN) | 9 |
| Master ticket / duplicate count | 9 |
| District heatmap | 10 |
| Category trends / backlog | 10 |
| Spike detection | 10 |
| Hindi daily briefing | 11 |
| Voice intake (ASR) | 12 |
| Image intake (vision tagging) | 13 |
| Zero-code domain adapter | 14 |
| Evaluation harness (150 gold cases) | 15 |
| Keyword-router baseline | 15 |
| Live evaluation scorecard | 15 |
| Langfuse tracing | 16 |
| Cost-per-1000 meter | 16 |
| Language-/district-wise equity reporting | 15, 17 |
| One-command demo seed | 18 |
| Deployment / local-demo readiness | 19 |

## D3. API Testing Checklist

- [ ] `GET /health` — all components report correctly in the final environment.
- [ ] `POST /grievances/text`, `/voice`, `/photo` — each validates input, issues a ticket ID, returns promptly without waiting on AI processing.
- [ ] `GET /grievances`, `GET /grievances/{id}` — filtering and retrieval correct against seeded data.
- [ ] `PATCH /grievances/{id}/override` — rejects empty reason; succeeds and updates audit history otherwise.
- [ ] `GET /grievances/{id}/audit` — full, correctly ordered history.
- [ ] `GET /clusters`, `GET /clusters/{id}` — correct membership and quality scores.
- [ ] `GET /districts/heatmap`, `/analytics/trends`, `/analytics/backlog`, `/analytics/spikes`, `/analytics/briefing`, `/analytics/cost-meter` — all return real, current aggregated data.
- [ ] `GET/POST /admin/domain-configs`, `POST /admin/domain-configs/{id}/activate` — validation and atomic switch confirmed.
- [ ] `GET /eval/scorecard`, `POST /eval/run` — real, re-runnable metrics.
- [ ] Every endpoint rejects malformed input with a clear 4xx, not a 500 or silent failure.

## D4. Security Checklist

- [ ] No API key or secret present anywhere in frontend code, build output, or committed files.
- [ ] `.env` excluded from version control on both frontend and backend; `.env.example` contains placeholders only.
- [ ] All database queries are parameterised (no raw string-concatenated SQL with user input).
- [ ] File upload endpoints (voice, photo) validate type and size; no arbitrary file execution path exists.
- [ ] CORS scoped to the actual frontend origin(s), not wildcarded, in the judging-day configuration.
- [ ] `audit_log` table cannot be updated or deleted through the application layer (verified by test).
- [ ] Logs do not contain raw PII or unredacted grievance content.

## D5. Responsible AI Checklist

- [ ] PII redacted before every external AI call — verified end to end with a synthetic test case (Phase 17).
- [ ] Every computed confidence value is visible to officers, never hidden.
- [ ] Abstention is a real, tested code path triggered by genuinely low confidence, not cosmetic.
- [ ] Audit log is complete and immutable for every state-changing action.
- [ ] Human override is always available, always requires a reason, never silently overwrites prior history.
- [ ] No code path sets a grievance to "closed" without an explicit human action.
- [ ] Language-wise and district-wise accuracy/coverage figures are available and have been reported honestly, including any equity gap found.
- [ ] Demo and seed data contain no real citizen PII.

## D6. Performance Checklist

- [ ] p95 latency for text intake → routing decision meets or is honestly reported against the <2.5s target (NFR1).
- [ ] Dashboard/heatmap/eval endpoints respond in reasonable time at full (~1,500-complaint) demo volume (Phase 18).
- [ ] Cost-per-1000-complaints is a real, measured figure (Phase 15/16), not an assumption.
- [ ] Deduplication clustering completes in reasonable time against the seeded candidate pool size.

## D7. Deployment Checklist

- [ ] Judging-day access method (deployed URL or local demo) is deliberately decided and documented (Phase 19).
- [ ] If deployed: `/health` passes in the deployed environment; environment variables, CORS, and logs all confirmed working there.
- [ ] Backup/restore for the demo database has been tested at least once.
- [ ] `PRODUCTION_READINESS.md` accurately distinguishes deploy-ready features from those needing department partnership.

## D8. Hackathon Demonstration Checklist

- [ ] `seed_demo.py` has been run fresh and confirmed in a known-good state before judging.
- [ ] The full Part C sequence has been rehearsed at least once start to finish without improvisation.
- [ ] Exact demo input files/text (per `/docs/DEMO_RUN_SHEET.md`) are ready and accessible.
- [ ] Live vs. pre-seeded distinctions are clear in the presenter's own narration, matching Part C's closing note.
- [ ] A recovery plan exists if something fails live (re-run seed script; know the expected recovery time from Phase 18).

## D9. Known Limitations & Production-Readiness Gaps

This section is populated from Phase 17's and Phase 19's actual findings, not written in advance. At minimum, confirm the final build documents honestly:
- [ ] The actual gold-evaluation-set size and provenance used (full 150 hand-labelled cases, or a flagged smaller placeholder).
- [ ] Any technology fallback adopted in Phase 0 (e.g., SQLite/FAISS instead of PostgreSQL/pgvector) and its scalability implication.
- [ ] Any equity gap found between languages or districts in Phase 15/17.
- [ ] Whether the domain-adapter switch required a restart (Phase 14) or was genuinely zero-downtime.
- [ ] Which features depend on real department API access that was explicitly out of scope (A3/A11).
- [ ] Any performance finding from Phase 18 not fully resolved before judging.

## D10. Final GO / NO-GO Checklist

Answer each with evidence from the phases above, not assumption. SANKET is **GO** for judging only if every item below is true:

- [ ] GO/NO-GO — All MVP features in A3 are demonstrable per Part C, using the actual build (not a mockup).
- [ ] GO/NO-GO — PII redaction is verified working end to end (D5, Phase 17).
- [ ] GO/NO-GO — Abstention gate is verified working end to end, not just present in code (D5, Phase 7/17).
- [ ] GO/NO-GO — Audit log is complete and immutable, verified (D4/D5, Phase 17).
- [ ] GO/NO-GO — The zero-code domain adapter switch has been successfully rehearsed live at least once (Phase 18).
- [ ] GO/NO-GO — The evaluation scorecard produces real, re-runnable numbers against an actual gold set, honestly labelled as to its size/provenance (Phase 15).
- [ ] GO/NO-GO — `seed_demo.py` reliably produces a known-good demo state, confirmed by at least one fresh re-run immediately before judging (Phase 18).
- [ ] GO/NO-GO — The full Part C demo sequence has been rehearsed start to finish without a blocking failure (Phase 18).
- [ ] GO/NO-GO — `PRODUCTION_READINESS.md` and `KNOWN_LIMITATIONS.md` are complete, specific, and honest (Phase 19).
- [ ] GO/NO-GO — The judging-day access method (deployed or local) is confirmed working in its actual final configuration (Phase 19).

**If any item above is NO-GO:** do not attempt to fix it live during judging. Fall back to the most recent fully-rehearsed state (re-run `seed_demo.py`, skip the specific failing demo step in Part C, and narrate the gap honestly as a known limitation per D9 — this is consistent with, not contrary to, SANKET's Responsible AI posture of never overstating what works.)

---

*End of SANKET_MASTER_IMPLEMENTATION_PLAYBOOK.md*
