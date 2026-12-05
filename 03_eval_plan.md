# SANKET — Evaluation Plan & Harness Specification

**Project:** SANKET (Structured AI for Natural-language Knowledge Extraction & Triage)  
**Evaluation Philosophy:** Measure precision at calibrated coverage, operational latency, ₹ cost, and demographic equity—never accuracy in isolation.

---

## 1. Why We Evaluate This Way

In a citizen grievance system like CM Helpline 1076, **top-1 routing accuracy alone is a misleading metric**:
- A model with 85% accuracy that auto-routes 100% of complaints still **misroutes 15,000 grievances per lakh**, costing each of those citizens **15+ extra days** of waiting.
- **Coverage vs. Precision Tradeoff:** By introducing a calibrated **abstention gate**, SANKET only auto-routes when confidence is high (targeting **62% coverage at 96% precision**) and sends the remaining uncertain cases to human operators.
- **Beyond Routing:** A triage engine must also estimate urgency accurately (so a live wire hazard isn't queued behind a streetlight request), merge duplicate complaints cleanly (cluster purity), respond fast enough for live portal intake (`p95 < 2.5s`), stay affordable (`< ₹50` per 1,000 complaints), and perform equitably across **Hindi, Awadhi, and Bhojpuri** as well as backward districts.

---

## 2. Gold Evaluation Set Design

### Dataset Composition (150 Hand-Labelled Cases)
- **Stratified Grid:** **6 departments × 5 districts × 5 cases each = 150 cases**.
  - **6 Departments:** Jal Nigam (Water), PWD (Roads), UPPCL (Power), WCD (Anganwadi/ICDS), Health (CMO), Nagar Nigam (Sanitation/Urban).
  - **5 Districts:** Lucknow, Varanasi, Sultanpur, Gorakhpur, Chitrakoot (chosen to represent urban, eastern Bhojpuri, central Awadhi, and Bundelkhand/aspirational districts).
- **Schema per Gold Record (`gold_eval_150.jsonl`):**
  - `case_id`: Unique identifier (`EVAL-001` to `EVAL-150`)
  - `raw_input_text`: Original citizen text or ASR transcript
  - `input_mode`: `text | voice | image`
  - `language`: `hi | awadhi | bhojpuri | en | ur`
  - `expected_department`: Official Jansunwai department code
  - `expected_urgency`: Integer `1` (low) to `5` (critical)
  - `expected_district`: Official UP LGD district code
  - `is_duplicate`: Boolean (`true` if part of a seeded duplicate cluster)
  - `cluster_id`: Ground-truth cluster ID for dedup evaluation
  - `is_edge_case`: Boolean (`true` for stress-test cases)

### Edge Cases Included (30 of 150 Cases)
1. **Dialect Extremes (8 cases):** Heavy Awadhi/Bhojpuri rural phrasing with non-standard transliteration.
2. **Multi-Department Complaints (7 cases):** e.g., *"Road dug up by Jal Nigam causing power pole tilt"* (tests top-3 ranking and abstention).
3. **Photo-Only / Sparse-Caption Inputs (5 cases):** Image + `< 5` words where district or department must be inferred or abstained.
4. **Ambiguous Urgency (5 cases):** Polite language masking an urgent health/safety issue vs. angry tone for a routine request.
5. **Duplicate Cluster Stress (5 cases):** Same broken handpump in Ward 12 phrased in Hindi, Awadhi, and Hinglish.

### Label Quality & Inter-Annotator Agreement
- All 150 cases are **human-labelled** using official Jansunwai department definitions and a shared 1–5 urgency rubric.
- A 30-case subset is double-annotated to measure **Cohen’s Kappa ($\kappa$)** on department and urgency labels (target $\kappa \ge 0.85$ before locking the gold set).

---

## 3. Metric Definitions & Formulas

Let $N = 150$ be the total number of evaluation cases, $y_i$ the ground-truth department, $\hat{y}_i$ the top-1 predicted department, and $\hat{Y}_i^{(3)}$ the top-3 predicted departments.

1. **Top-1 Routing Accuracy:**
   $$\text{Acc}@1 = \frac{1}{N} \sum_{i=1}^{N} \mathbb{I}(\hat{y}_i = y_i)$$

2. **Top-3 Routing Accuracy:**
   $$\text{Acc}@3 = \frac{1}{N} \sum_{i=1}^{N} \mathbb{I}(y_i \in \hat{Y}_i^{(3)})$$

3. **Coverage @ Precision Threshold ($\tau$):**  
   Let $A(\tau) = \{ i \mid c_i \ge \tau \}$ be the set of auto-routed cases at confidence threshold $\tau$.
   $$\text{Coverage}(\tau) = \frac{|A(\tau)|}{N}, \qquad \text{Precision}(\tau) = \frac{1}{|A(\tau)|} \sum_{i \in A(\tau)} \mathbb{I}(\hat{y}_i = y_i)$$
   We report $\text{Coverage}(\tau^*)$ where $\tau^*$ is the lowest threshold achieving $\text{Precision}(\tau^*) \ge 0.95$.

4. **Urgency Mean Absolute Error (MAE):**
   $$\text{MAE}_{\text{urgency}} = \frac{1}{N} \sum_{i=1}^{N} |u_i - \hat{u}_i|$$
   where $u_i, \hat{u}_i \in \{1, 2, 3, 4, 5\}$.

5. **HDBSCAN Cluster Purity:**  
   For discovered clusters $C_1, \dots, C_K$ and ground-truth clusters $G_1, \dots, G_M$ across $N_{\text{dup}}$ clustered items:
   $$\text{Purity} = \frac{1}{N_{\text{dup}}} \sum_{k=1}^{K} \max_{m} |C_k \cap G_m|$$

6. **p95 Latency (Text Intake → Routed):**
   $$\text{Latency}_{p95} = \text{Percentile}_{95}\left(\{t_{\text{routed}, i} - t_{\text{intake}, i}\}_{i=1}^{N_{\text{text}}}\right)$$

7. **Cost per 1,000 Complaints (₹):**
   $$\text{Cost}_{1000} = \frac{1000}{N} \sum_{i=1}^{N} \left(\text{LLM\_Cost}_i + \text{ASR\_Cost}_i + \text{Vision\_Cost}_i\right) \times \text{FX}_{\text{INR}}$$

---

## 4. Baseline Definition (Keyword Router)

To prove AI is central—not decorative—we benchmark against a deterministic **Keyword Router Baseline**:
- **How It Works:** Lowercases input text, matches against a curated dictionary of 120 Hindi/English keywords per department (e.g., `["paani", "handpump", "nal"]` → `JAL_NIGAM`), and assigns the department with the highest keyword hit count (defaulting to `NAGAR_NIGAM` on ties).
- **Known Failure Modes:**
  1. **Dialect & Transliteration Blindness:** Misses Awadhi/Bhojpuri variants (*"nal bigad ba"*, *"batti gul"*) unless exhaustively hard-coded.
  2. **Context Confusion:** *"Bijli ke taar se paani ki tanki mein current aa raha hai"* triggers `paani` → `JAL_NIGAM` instead of `UPPCL_POWER`.
  3. **Zero Abstention / Zero Multimodal:** Routes 100% of inputs blindly (~40–45% precision) and cannot process voice or civic photos.

---

## 5. Eval Harness Design (`pytest` + Langfuse)

```text
tests/eval/
├── gold_eval_150.jsonl          # Locked 150-case evaluation dataset
├── test_routing_accuracy.py     # Top-1, Top-3, Coverage@Precision, Language/District slices
├── test_dedup_clustering.py     # BGE-M3 + HDBSCAN purity on seeded clusters
├── test_urgency_sla.py          # LightGBM MAE & latency assertions
└── generate_scorecard.py        # Outputs eval_scorecard.json for Next.js dashboard
```

- **Execution:** Running `pytest tests/eval/ --scorecard` executes the live pipeline on `gold_eval_150.jsonl`.
- **Langfuse Integration:** Each eval run tags every LLM/Vision/ASR span with `run_id` and `case_id`. Langfuse aggregates exact token counts, ₹ cost per 1,000 complaints, and `p50/p95` latencies.
- **Dashboard Scorecard:** `generate_scorecard.py` writes `eval_scorecard.json`, which the Next.js **Eval Scorecard** tab renders live—showing Baseline vs. SANKET side-by-side plus per-language and per-district breakdowns.

---

## 6. Projected Results & Stated Assumptions

| Metric | Baseline (Keyword) | SANKET Target | Key Assumption |
| :--- | :--- | :--- | :--- |
| **Top-1 Accuracy** | ~42% | **85%+** | Assumes grievance text is **≥ 15 words** (or accompanied by a clear civic photo). For ultra-short inputs (`< 8 words`), accuracy drops to ~65–70%—explicitly captured in our 30-case edge set. |
| **Top-3 Accuracy** | ~60% | **95%+** | Assumes complaint belongs to one of the 6 configured YAML departments. |
| **Coverage @ ≥95% Precision** | 0% | **55–65%** (target 62% @ 96%) | Assumes confidence scores are calibrated on a 50-case validation split before locking $\tau = 0.78$. |
| **Urgency MAE (1–5)** | N/A | **< 0.6** | Assumes `LightGBM` is trained on consistent 1–5 rubric labels; ambiguous tone cases contribute most residual error. |
| **Cluster Purity** | N/A | **> 0.90** | Assumes `pgvector` pre-filter uses exact `district_lgd_code` and a 14-day window. |
| **p95 Latency (Text)** | < 0.2s | **< 2.5s** | Assumes warm `BGE-M3` embedding service and structured-output LLM latency `< 1.8s`. |
| **Cost / 1,000 Complaints** | ~₹0 | **< ₹50** | Assumes compact JSON-schema prompts (~870 total tokens/ticket) and 70% text / 20% voice / 10% image mix. |
