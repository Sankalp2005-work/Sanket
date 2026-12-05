# SANKET — One-Pager

**Project Name:** SANKET  
**Full Form:** Structured AI for Natural-language Knowledge Extraction & Triage  
**Tagline:** *"Har complaint ek signal hai — SANKET usse samajhta hai."*  
**Track:** Universal Intake, Triage & Routing Engine (CM Office + IT & Electronics Department)  
**Event:** AI Kaushal Hackathon 2026 — InMobi + Government of Uttar Pradesh | IIIT Lucknow, 8–9 December 2026  

---

## 1. Problem Statement

Uttar Pradesh’s CM Helpline **1076** and the **Jansunwai** portal process **hundreds of thousands of citizen grievances every month** across **75 districts**. Despite high intake volume, triage remains largely manual and fragmented:

- **Manual Routing Bottlenecks:** Call-center and portal operators manually read, interpret, and assign grievances to departments and block/district officers.
- **Costly Misrouting:** A single wrongly routed grievance costs a citizen **15+ extra days** of waiting while tickets bounce between departments (*"transfer-return"* loops).
- **Linguistic & Multimodal Gap:** Citizens submit complaints in **Awadhi, Bhojpuri, Hindi, Urdu, and Hinglish**, as well as **voice notes** and **site photos**—yet existing intake systems lack unified multimodal understanding.
- **Zero Pattern Visibility:** Operators cannot easily see when 200 citizens from the same ward report the same broken handpump, nor can department heads spot chronic backlogs or seasonal spikes early.
- **Repeated Engineering Across Departments:** As the official use case states, *"the identical shape of problem shows up wherever unstructured citizen input needs sorting, not only in grievances."* Tourism, Health, and Municipal portals each rebuild custom sorting workflows instead of sharing one reusable pipeline.

---

## 2. Solution Overview

**SANKET** is a universal multimodal intake, triage, and routing engine designed to turn unstructured citizen inputs into verified, audit-ready administrative actions.

### Supported Input Modes
1. **Voice Notes:** Awadhi, Bhojpuri, and Hindi audio transcribed via ASR with dialect normalization.
2. **Typed Text:** Hindi (Devanagari), English, Urdu, or Romanized Hindi (Hinglish) with automatic script detection.
3. **Civic Issue Photos:** Site photographs (e.g., broken roads, unfinished buildings, waterlogging) tagged with structured visual evidence via a Vision LLM.

### Structured Output (`GrievanceObject`)
For every incoming complaint, SANKET produces a strongly typed `GrievanceObject` containing:
- **Department & Sub-category:** Mapped to the official **Jansunwai** taxonomy.
- **Geography:** District + Block mapped to official **UP LGD (Local Government Directory)** codes.
- **Urgency & SLA:** Urgency score (`1–5`) and estimated SLA window.
- **Field-level Confidence Scores:** Calibrated probability per extracted field.
- **Routing Decision or Abstention:** Auto-routed to the Nodal Officer with a written reason, **or** abstained to a human review queue if confidence falls below threshold.
- **Operational Intelligence:** Geo-temporal duplicate clustering (turning 200 handpump complaints into 1 master ticket with a heat score), an officer **District Heatmap**, and an auto-generated **Hindi Daily Briefing** (*Dainik Samiksha*) for department heads.

---

## 3. Two Key Differentiators

| Differentiator | How It Works | Why It Matters |
| :--- | :--- | :--- |
| **1. Evidence-Grounded Multimodal Triage with Calibrated Abstention** | Every field in `GrievanceObject` carries a calibrated confidence score. If department or LGD confidence falls below threshold, SANKET **abstains** and routes to a human reviewer with highlighted uncertainty instead of guessing. | Eliminates silent misrouting. Measured live on a 150-case gold evaluation set, targeting **62% auto-route coverage at 96% precision**. |
| **2. Zero-Code Domain Adapter** | A single **YAML configuration file** swaps the department taxonomy, LGD/jurisdiction rules, SLA priors, and prompt schema. | One pipeline serves CM Helpline 1076, UP Tourism, Health, or Municipal feedback without code changes—demonstrated live by switching 1076 → UP Tourism in real time. |

---

## 4. Metrics: Baseline vs. SANKET Targets

| Metric | Baseline (Keyword Router) | SANKET Target (24h MVP) |
| :--- | :--- | :--- |
| **Department Top-1 Accuracy** | ~40–45% | **85%+** |
| **Department Top-3 Accuracy** | ~60% (no ranking) | **95%+** |
| **Auto-Route Coverage @ ≥95% Precision** | 0% (100% routed at ~42% precision) | **55–65%** (target 62% @ 96% precision) |
| **Urgency Estimation MAE (1–5 scale)** | Not supported | **< 0.6** |
| **Deduplication Cluster Purity** | Not supported | **> 0.90** |
| **p95 Latency (Text Intake → Routed)** | < 0.2s (rule lookup) | **< 2.5 seconds** |
| **Cost per 1,000 Complaints** | ~₹0 compute (high human rework) | **< ₹50** (measured live via Langfuse) |

---

## 5. Architecture Summary

SANKET follows a four-layer, audit-first pipeline:
- **Intake Layer:** Whisper `large-v3` / AI4Bharat `IndicConformer` ASR + Awadhi/Bhojpuri dialect normalizer for voice; script-aware text handler; `Qwen2.5-VL` Vision LLM for photo evidence tagging (e.g., `["unfinished_construction", "no_roof", "ward_12"]`).
- **Processing Layer:** Regex + NER **PII Redactor** (strips Aadhaar, phone numbers, and names *before* any LLM call) → **LLM Canonicaliser** (outputs Pydantic `GrievanceObject` mapped to Jansunwai & UP LGD) → **Deduplicator** (`BGE-M3` embeddings + `HDBSCAN` geo-temporal clustering) → **Urgency + SLA Predictor** (`LightGBM`) → **Router & Abstention Gate**.
- **Storage & Observability Layer:** **PostgreSQL + `pgvector`** for relational tickets, embeddings, and an **immutable audit log**; **Redis** for async intake queuing; **Langfuse** for trace-level latency and ₹ cost metering; `pytest` evaluation harness against 150 gold-labelled cases.
- **Output Layer:** **Next.js Officer Dashboard** (queue view, written routing reasons, one-click human override with reason capture, Leaflet district heatmap, Hindi daily briefing) + live **Eval Scorecard** + **YAML Domain Adapter Switcher**.

---

## 6. 24-Hour MVP Scope

| IN SCOPE (Built & Demoed Live) | OUT OF SCOPE (Post-Hackathon Partnership) |
| :--- | :--- |
| 3 input modes: Hindi text, Awadhi voice note, 1 civic photo category | Direct write-back to live 1076 / Jansunwai production APIs |
| 6 core UP departments × 5 districts (~1,500 public + synthetic records) | Full 75-district production rollout |
| 150 hand-labelled gold evaluation cases with live `pytest` scorecard | Live IVRS / telephony call-center integration |
| Geo-temporal deduplication (`BGE-M3` + `HDBSCAN`) & Urgency/SLA (`LightGBM`) | Dedicated mobile citizen app |
| Confidence-gated routing with written reasons + human abstention queue | Multi-tenant SSO / government NIC directory auth |
| Officer Queue, Override capture, District Heatmap, Hindi Daily Brief | Fine-tuned custom weights on proprietary 1076 logs |
| PII Redactor, Immutable Audit Log, ₹/1,000 Cost Meter, 1076 → UP Tourism YAML switch | Automated citizen SMS/WhatsApp reply dispatch |

---

## 7. Responsible AI — Built Safeguards

1. **Pre-LLM PII Redaction:** Aadhaar numbers, 10-digit phone numbers, and personal names are masked deterministically before any external or local LLM sees the payload.
2. **Calibrated Abstention & No Auto-Closure:** SANKET *never* closes a grievance and *never* guesses below confidence thresholds—ambiguous cases go straight to human officers.
3. **Immutable Audit Log & Mandatory Human Override Capture:** Every routing decision records model version, timestamp, confidence, and written reason; officer overrides require a reason code for continuous learning.
4. **Language & District Equity Monitoring:** Evaluation reports accuracy separately across Hindi, Awadhi, and Bhojpuri, and tracks performance across aspirational/backward districts.

---

## 8. Path to Production

- **Deploy-Ready Today:** The multimodal intake pipeline, Pydantic canonicalization schema, PII redactor, `BGE-M3` + `HDBSCAN` deduplication engine, YAML domain adapter, `pytest` evaluation harness, and Next.js officer dashboard can be containerized and deployed on **UP State Data Centre (UPSDC) / MeitY-empaneled cloud** immediately.
- **Requires Department Partnership:** Read/write integration with the **Jansunwai / CM Helpline 1076 API**, access to anonymized historical ticket-resolution logs to calibrate `LightGBM` SLA predictions across all 75 districts, and NIC SSO integration for Block/District Nodal Officers.
