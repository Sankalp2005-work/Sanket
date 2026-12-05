# SANKET — Team Profile & Execution Plan

**Team Name:** SANKET Team  
**Event:** AI Kaushal Hackathon 2026 (InMobi + UP Government) | IIIT Lucknow, 8–9 December 2026  

---

## 1. Team Members

### Adarsh — Team Lead & Principal Builder
- **Academic Standing:** 4th-Year Computer Science & Engineering (B.Tech) student  
- **Location & Eligibility:** Based in Uttar Pradesh (fully eligible under UP resident/student criteria)  
- **Core Roles:**
  - **System Architecture & AI Integration:** Designing the `GrievanceObject` Pydantic pipeline, PII redactor, `BGE-M3` + `HDBSCAN` deduplicator, `LightGBM` urgency scorer, and Langfuse observability.
  - **Full-Stack & Demo Engineering:** Building the FastAPI + PostgreSQL/`pgvector` backend, Next.js Officer Dashboard, Leaflet district heatmap, and the one-command demo seed script.
- **Relevant Experience:**
  - Built and shipped multiple end-to-end **full-stack web applications** and **AI/automation platforms** combining LLM structured extraction, vector search, and real-time dashboards.
  - **Previous Hackathon Wins:** Proven track record of taking complex, multi-component AI prototypes from zero to a working, judge-verifiable live demo within 24–36 hour sprints.
- **Why This Problem:**
  - Growing up in Uttar Pradesh, seeing how a misrouted 1076 or Jansunwai complaint leaves families waiting weeks for basic water, road, or power fixes makes this problem deeply personal. SANKET is built with the conviction that reliable, transparent AI—grounded in UP’s actual LGD and Jansunwai structure—can directly give citizens back their time and trust.

### Sankalp Tewari — ML, ASR & Multimodal Pipeline Lead
- **Academic Standing:** 4th-Year Computer Science & Engineering (B.Tech) student  
- **Location & Eligibility:** Based in Uttar Pradesh (fully eligible under UP resident/student criteria)  
- **Core Roles:**
  - **Speech & Multimodal AI Pipeline:** Owning the `Whisper large-v3` / `IndicConformer` ASR integration, Awadhi/Bhojpuri dialect normalization, and `Qwen2.5-VL` civic-issue visual evidence tagging pipeline.
  - **ML Modeling & Evaluation Harness:** Training and calibrating the `LightGBM` urgency/SLA predictor, tuning `BGE-M3` + `HDBSCAN` geo-temporal clustering, and running the 150-case `pytest` evaluation harness (including per-language equity benchmarks).
- **Relevant Experience:**
  - Experienced in building **scalable AI/ML and full-stack applications**, spanning end-to-end data pipelines, speech/NLP inference services, vector retrieval, and production-ready web APIs.
  - Hands-on background in taking machine learning models from experimentation to low-latency, observable deployments with strict evaluation and cost tracking.
- **Why This Problem:**
  - Millions of citizens across rural and semi-urban UP express their problems best in their native tongue—Awadhi, Bhojpuri, or spoken Hindi—yet digital portals often fail to understand them. Building an ASR and ML triage pipeline that treats every voice note and photo as a first-class signal ensures that language or literacy never becomes a barrier to getting heard by the administration.

---

## 2. Why We Will Ship in 24 Hours

Shipping a multimodal AI system in 24 hours requires ruthless scope discipline and pre-hackathon preparation:

### Technical Preparation Done in Advance (Research & Design, Not Pre-Built Solution)
- **Public Reference Data Curated:** Official UP LGD codes for the 5 MVP districts (~55 blocks) and Jansunwai 6-department taxonomy are already structured in clean JSON/YAML.
- **150-Case Gold Eval Set Designed:** The stratified 6-department × 5-district evaluation grid and 30 edge cases are defined and ready for day-one `pytest` benchmarking.
- **Boilerplate Familiarity:** Proven stack (`FastAPI` + `Pydantic` + `PostgreSQL/pgvector` + `Next.js` + `Leaflet` + `Langfuse`) with zero unfamiliar frameworks.

### 24-Hour Build Strategy
1. **Horizontal Slice First (Hours 0–8):** Stand up the end-to-end skeleton early—text input → PII redactor → `GrievanceObject` → PostgreSQL → basic Officer Queue—so a working pipeline exists by Hour 8.
2. **Depth & Multimodal Layers (Hours 8–16):** Plug in `Whisper`/`IndicConformer` ASR, `Qwen2.5-VL` image tagging, `BGE-M3` + `HDBSCAN` deduplication, `LightGBM` urgency model, and the `up_1076.yaml` ↔ `up_tourism.yaml` switcher.
3. **Eval, Polish & One-Command Demo Seed (Hours 16–24):** Run the 150-case `pytest` eval harness, lock the **One-Command Demo Seed** (`make seed` / `python seed_demo.py`) so judges can reset and replay all 1,500 complaints + 3 live multimodal demos deterministically.

### Risk Mitigation & Explicit Fallbacks

| Risky Component | Primary Plan | 24-Hour Fallback (If Blocked) |
| :--- | :--- | :--- |
| **Awadhi/Bhojpuri ASR Latency or GPU Quota** | `Whisper large-v3` / `IndicConformer` live inference | Pre-cached ASR transcripts for the 10–15 team audio clips + live Whisper `medium` CPU/API fallback |
| **Vision LLM (`Qwen2.5-VL`) Rate Limits** | Live `Qwen2.5-VL` API/local inference | Deterministic `Qwen2.5-VL` cached tag extraction for demo photos + secondary multimodal vision API |
| **`HDBSCAN` Tuning on Small Batches** | Dynamic `pgvector` cosine (`>=0.82`) + `HDBSCAN` (`min_cluster_size=3`) | Thresholded `pgvector` single-linkage clustering within 14-day + same-LGD-block window |
| **Live Cost / Internet Instability at Venue** | Cloud LLM + Langfuse live tracing | Local quantized fallback + offline Langfuse/JSON cost logger |

---

## 3. Our Unfair Advantages

1. **Deep Familiarity with UP Administrative Structure:** Rather than treating UP governance as a generic chatbot prompt, SANKET is built natively around **UP LGD district/block codes**, **Jansunwai department taxonomies**, and real **1076 operator transfer-return bottlenecks**.
2. **Eval-First Mindset:** Most hackathon teams build a demo first and guess their accuracy. We start with a **150-case gold evaluation set**, a **keyword-router baseline**, and a live **`pytest` + Langfuse scorecard**—proving 85%+ accuracy and 62% coverage @ 96% precision empirically.
3. **Battle-Tested Under 24-Hour Pressure:** Previous hackathon wins mean we know how to cut scope cleanly, avoid over-engineering, and deliver a polished, live-demoable product on stage.
