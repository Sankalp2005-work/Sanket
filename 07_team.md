# SANKET — Team Profile & Execution Plan

**Team Name:** SANKET Team  
**Event:** AI Kaushal Hackathon 2026 (InMobi + UP Government) | IIIT Lucknow, 8–9 December 2026  

---

## 1. Team Members

### Adarsh — Team Lead & Principal Builder
- **Academic Standing:** 4th-Year Computer Science & Engineering (B.Tech) student  
- **Location & Eligibility:** Based in Uttar Pradesh (fully eligible under UP resident/student criteria)  
- **Core Roles:**
  - **System Architecture & AI Integration:** Designing the `GrievanceObject` Pydantic pipeline, PII redactor, prompt-injection guard, dual-key confidence gate, `BGE-M3` + `HDBSCAN` deduplicator, rule-based urgency scorer, Resolution Integrity Check, and Langfuse-compatible tracing with a ₹ cost meter.
  - **Full-Stack & Demo Engineering:** Building the FastAPI + PostgreSQL/`pgvector` backend, the React + Vite officer dashboard and citizen tracking page, the offline Leaflet district heatmap, and the one-command launcher and demo seed (`npm start -- --seed`).
- **Relevant Experience:**
  - Built and shipped multiple end-to-end **full-stack web applications** and **AI/automation platforms** combining LLM structured extraction, vector search, and real-time dashboards.
  - **Previous Hackathon Wins:** Proven track record of taking complex, multi-component AI prototypes from zero to a working, judge-verifiable live demo within 24–36 hour sprints.
- **Why This Problem:**
  - Growing up in Uttar Pradesh, seeing how a misrouted 1076 or Jansunwai complaint leaves families waiting weeks for basic water, road, or power fixes makes this problem deeply personal. SANKET is built with the conviction that reliable, transparent AI—grounded in UP’s actual LGD and Jansunwai structure—can directly give citizens back their time and trust.

### Sankalp Tewari — ML, ASR & Multimodal Pipeline Lead
- **Academic Standing:** 4th-Year Computer Science & Engineering (B.Tech) student  
- **Location & Eligibility:** Based in Uttar Pradesh (fully eligible under UP resident/student criteria)  
- **Core Roles:**
  - **Speech & Multimodal AI Pipeline:** Owning the `Whisper large-v3` / `IndicConformer` ASR integration, Awadhi/Bhojpuri dialect normalization, browser dictation path, and the vision-model civic evidence tagging pipeline (Qwen on Groq).
  - **ML Modeling & Evaluation Harness:** Building the offline Sentinel classifier (phonetic cross-script TF-IDF + logistic regression, temperature-calibrated), tuning `BGE-M3` + `HDBSCAN` duplicate clustering, and running the evaluation harness: 150-case gold set, 56-case adversarial stress set, calibration and per-language equity slices.
- **Relevant Experience:**
  - Experienced in building **scalable AI/ML and full-stack applications**, spanning end-to-end data pipelines, speech/NLP inference services, vector retrieval, and production-ready web APIs.
  - Hands-on background in taking machine learning models from experimentation to low-latency, observable deployments with strict evaluation and cost tracking.
- **Why This Problem:**
  - Millions of citizens across rural and semi-urban UP express their problems best in their native tongue—Awadhi, Bhojpuri, or spoken Hindi—yet digital portals often fail to understand them. Building an ASR and ML triage pipeline that treats every voice note and photo as a first-class signal ensures that language or literacy never becomes a barrier to getting heard by the administration.

---

## 2. Why We Will Ship in 24 Hours

Shipping a multimodal AI system in 24 hours requires ruthless scope discipline and pre-hackathon preparation:

### Technical Preparation Done in Advance (Research & Design, Not Pre-Built Solution)
- **Public Reference Data Curated:** a Jansunwai-style 10-department, 41-category taxonomy in YAML; a 75-district gazetteer (Latin and Devanagari, including renamed districts) and an offline boundary file. Block-level LGD codes are placeholders until verified against `lgdirectory.gov.in`.
- **Evaluation Sets Designed:** the stratified 150-case gold set (6 core departments × 5 districts, 51 edge cases) and a separate 56-case adversarial stress set (paraphrases across all 10 departments, misleading cues, injections, out-of-scope requests).
- **Boilerplate Familiarity:** Proven stack (`FastAPI` + `Pydantic` + `PostgreSQL/pgvector` + `React`/`Vite` + `Leaflet` + `Langfuse`) with zero unfamiliar frameworks.

### 24-Hour Build Strategy
1. **Horizontal Slice First (Hours 0–8):** Stand up the end-to-end skeleton early—text input → PII redactor → `GrievanceObject` → PostgreSQL → basic Officer Queue—so a working pipeline exists by Hour 8.
2. **Depth & Multimodal Layers (Hours 8–16):** Plug in `Whisper`/`IndicConformer` ASR, vision-model image tagging, `BGE-M3` + `HDBSCAN` deduplication, the rule-based urgency scorer, the offline Sentinel second key, and the `jansunwai_1076.yaml` ↔ `up_tourism.yaml` switcher.
3. **Eval, Polish & One-Command Demo Seed (Hours 16–24):** Run the eval harness (gold + stress sets), lock the **One-Command Demo Seed** (`npm start -- --seed`) so judges can reset and replay all 1,500 complaints deterministically, and rehearse the live text, voice and photo demos.

### Risk Mitigation & Explicit Fallbacks

| Risky Component | Primary Plan | 24-Hour Fallback (If Blocked) |
| :--- | :--- | :--- |
| **Awadhi/Bhojpuri ASR Latency or GPU Quota** | `Whisper large-v3` (Groq) / `IndicConformer` | Browser dictation needs no ASR key; low transcription confidence sends the ticket to an officer |
| **Vision model rate limits** | Live vision model via the provider API (Groq) | Photo still filed: its caption is classified; without a caption it goes to an officer |
| **`HDBSCAN` Tuning on Small Batches** | `HDBSCAN` on cosine distance (`min_cluster_size=2`, `min_samples=1`) within a 30-day, same-department, same-district window; members must reach cosine ≥ 0.78 | Local 1024-d embedding when the hosted `BGE-M3` endpoint is unreachable |
| **Live Cost / Internet Instability at Venue** | Cloud LLM + Langfuse live tracing | Offline Sentinel classifies behind the same confidence gate (₹0); traces and costs are written to PostgreSQL |

---

## 3. Our Unfair Advantages

1. **Deep Familiarity with UP Administrative Structure:** Rather than treating UP governance as a generic chatbot prompt, SANKET is built natively around **UP's 75 districts (including renamed ones) and their blocks**, **Jansunwai department taxonomies**, and real **1076 operator transfer-return bottlenecks**.
2. **Eval-First Mindset:** Most hackathon teams build a demo first and guess their accuracy. We start with a **150-case gold evaluation set**, a **keyword-router baseline**, and a separate **adversarial stress set**, and a live scorecard on `/eval`. Measured offline: 87% top-1 on the stress set against the keyword baseline's 50%, 96% correct among the cases it auto-routes, 6/6 out-of-scope and 4/4 injection attempts held for a human, gold-set ECE 0.018. The gold set is synthetic; we say so on the scorecard.
3. **Battle-Tested Under 24-Hour Pressure:** Previous hackathon wins mean we know how to cut scope cleanly, avoid over-engineering, and deliver a polished, live-demoable product on stage.
