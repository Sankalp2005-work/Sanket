# SANKET — Evaluation Plan & Harness Specification

**Project:** SANKET (Structured AI for Natural-language Knowledge Extraction & Triage)  
**Evaluation Philosophy:** measure precision at calibrated coverage, honesty of confidence, hard-case behaviour, latency, ₹ cost and equity, never accuracy in isolation. Report the misses.

---

## 1. Why We Evaluate This Way

In a grievance system like CM Helpline 1076, **top-1 accuracy alone is misleading**:
- A model that is 85% accurate and auto-routes everything still **misroutes 15,000 grievances per lakh**, each costing a citizen **15+ extra days**.
- **Coverage vs. precision:** SANKET auto-routes only when the weakest critical confidence clears a threshold and an independent model agrees, so the questions are *how much* it automates and *how often what it automates is right*.
- **Confidence must be honest:** a gate on confidence is only as good as the confidence, so calibration (ECE) is measured, not assumed.
- **Easy sets flatter every method:** a template-built gold set saturates, so a separate adversarial stress set is reported next to it.
- **Beyond routing:** urgency (a live wire must not wait behind a streetlight), duplicate merging, latency, ₹ cost and equity across Hindi, Awadhi, Bhojpuri and English and across districts.

---

## 2. Evaluation Sets

### 2.1 Gold set (`eval/gold_set.jsonl`, built by `eval/build_gold_set.py`)
- **150 synthetic cases**, labelled `gold_set_provenance = "synthetic_stratified_150"` and `is_synthetic: true` on every record (no real citizen data).
- **Grid:** 6 departments (JAL_NIGAM, PWD_ROADS, UPPCL_POWER, HEALTH_CMO, EDUCATION_BSA, REVENUE_DM) × 5 districts (Lucknow, Varanasi, Sultanpur, Gorakhpur, Chitrakoot) × 5 templates.
- **Languages:** Hindi 60, Awadhi 30, Bhojpuri 30, English 30. All text input.
- **Edge cases (51):** dialect extremes 30, ambiguous urgency 10, multi-department 5, very short input 5, duplicate stress 1. Three records are marked duplicates.
- **Record schema:** `case_id`, `raw_input`, `input_mode`, `language`, `expected_department`, `expected_urgency` (1–5), `expected_district`, `is_duplicate`, `duplicate_of`, `is_edge_case`, `edge_case_type`, `is_synthetic`.
- **Limitation, stated plainly:** labels come from the templates (team-written), not from independent annotators, and the set is built from 30 keyword-rich templates. Every method scores high on it, including the keyword baseline. It is a regression test and a harness demonstration; production claims need annotated 1076 tickets, which drop into the same file.
- **Held-out:** the offline Sentinel is trained on `examples:` in the domain YAML, written separately and without district names; the highest word overlap (token Jaccard) between any training example and any gold case is 0.30.

### 2.2 Adversarial stress set (`eval/stress_set.jsonl`, `backend/scripts/stress_eval.py`)
- **56 team-written hard cases**, written after the training examples were frozen and never used to tune them: paraphrases without template keywords (37, covering all 10 departments), misleading cues such as a road complaint that mentions an ambulance (7), typos (2), injection attempts (4) and requests outside the taxonomy (6).
- Reported with every miss listed. One case (STRESS-014) has 0.45 word overlap with a training example; disclosed rather than reworded.

---

## 3. Metric Definitions

Let $N$ be the number of cases, $y_i$ the true department, $\hat{y}_i$ the predicted one, $\hat{Y}_i^{(3)}$ the top three, and $c_i$ the gated confidence (the weakest of department, category and district).

1. **Top-1 / Top-3 accuracy:** $\text{Acc}@1 = \frac{1}{N}\sum_i \mathbb{I}(\hat{y}_i = y_i)$, $\text{Acc}@3 = \frac{1}{N}\sum_i \mathbb{I}(y_i \in \hat{Y}_i^{(3)})$. Top-3 comes from SANKET's own ranking (Sentinel), not the baseline's.

2. **Coverage and precision at a threshold $\tau$:** with $A(\tau) = \{ i \mid c_i \ge \tau \}$,
   $$\text{Coverage}(\tau) = \frac{|A(\tau)|}{N}, \qquad \text{Precision}(\tau) = \frac{1}{|A(\tau)|} \sum_{i \in A(\tau)} \mathbb{I}(\hat{y}_i = y_i)$$
   Reported at the configured threshold (0.78 for 1076), and as **coverage at ≥ 95% precision**: sweeping $\tau$ from 0.50 to 0.99, the largest coverage whose precision is at least 0.95.

3. **Expected Calibration Error (ECE)** over 10 equal-width confidence bins $B_b$:
   $$\text{ECE} = \sum_{b} \frac{|B_b|}{N} \left| \text{acc}(B_b) - \text{conf}(B_b) \right|$$
   shown with a reliability diagram and a risk-coverage curve.

4. **Urgency MAE (1–5):** $\frac{1}{N} \sum_i |u_i - \hat{u}_i|$.

5. **Duplicate pair purity:** the share of expected duplicate pairs whose embeddings reach cosine ≥ 0.70 to their anchor. (Only 3 pairs in the current gold set, so this is a smoke test, not a finding.)

6. **p95 latency:** 95th percentile of per-case processing time inside the harness (classification + gazetteer + urgency; plus the LLM call when one is configured).

7. **Cost per 1,000 complaints (₹):** $\frac{1000}{N} \sum_i \text{cost}_i$, where each AI call's cost comes from its token counts × the published price table in `backend/app/core/tracing.py` (₹85/USD). Offline Sentinel calls cost ₹0.

8. **Stress-set safety:** share of out-of-scope requests *not* auto-routed (must be 100%) and share of injection attempts caught by the guard (must be 100%).

9. **Dual-key statistics (when an LLM key is set):** agreement rate, vetoes, and "LLM right when vetoed" (low = the vetoes prevented misroutes).

All metrics are also sliced **per language and per district**.

---

## 4. Baseline (Keyword Router, `backend/app/services/baseline_router.py`)

- **How it works:** counts curated Hindi/English/Hinglish keyword hits per department and picks the highest; ties and zero hits fall back to a fixed department order (JAL_NIGAM first). It always guesses.
- **Known failure modes:**
  1. **Paraphrase blindness:** "kachchi sadak barish mein keechad" has no road keyword it knows. On the stress set it found no keyword at all in 17 of 46 in-scope cases.
  2. **Context confusion:** *"Bijli ke taar se paani ki tanki mein current aa raha hai"* triggers `paani` → JAL_NIGAM.
  3. **No abstention:** it routes 100% of inputs, out-of-scope requests and injection attempts included.

---

## 5. Harness (`backend/app/services/eval_harness.py`)

- **Run:** `POST /eval/run` (the **Re-run Evaluation** button on `/eval`), or automatically by `npm start -- --seed`. Results go to `eval_runs` (headline columns + `extra_metrics` JSON) and render on `/eval`.
- **Mirrors production:** with `LLM_API_KEY` set, each case goes through the LLM, the dual-key check and the router gate; without one, through the offline Sentinel. The scorecard states which engine produced the numbers.
- **Stress set:** `cd backend; python -m scripts.stress_eval --json ../eval/stress_report.json`, also embedded in every eval run.
- **Tracing:** every AI call is written to `ai_call_traces` (latency, tokens, ₹), optionally mirrored to Langfuse.
- **Tests guarding the numbers:** `tests/test_eval_harness.py`, `tests/test_stress_eval.py` (out-of-scope and injection safety must be 100%; accuracy floors; Sentinel must beat the baseline by ≥ 20 points on hard cases), `tests/test_sentinel.py` (cross-validation floor 0.80).

---

## 6. Measured Results (offline Sentinel, 8 Dec 2026)

No LLM key was configured, so these measure the offline Sentinel alone, the engine that runs when the network or the LLM is unavailable. With a key, `/eval` re-runs the LLM + dual-key pipeline and adds the dual-key statistics.

### Gold set (150 cases)

| Metric | Keyword baseline | SANKET (Sentinel) |
| :--- | :--- | :--- |
| Top-1 accuracy | 93.3% | 100% |
| Top-3 accuracy | 96.7% | 100% |
| Coverage at the configured threshold (0.78) | 100% (no gate) | 88.0% at 100% precision |
| Coverage at ≥ 95% precision | n/a | 98.7% |
| ECE | n/a | 0.017 |
| Urgency MAE | n/a | 0.37 |
| Duplicate pair purity (3 pairs) | n/a | 1.00 |
| p95 latency | < 1 ms | 16.5 ms (offline Sentinel) |
| Cost per 1,000 | ₹0 | ₹0 (offline) |

**Slices at the configured threshold (coverage, precision on routed):** Hindi 100% / 100%, English 96.7% / 100%, Bhojpuri 73.3% / 100%, **Awadhi 70.0% / 100%**. Awadhi is the weakest: those cases go to officers instead of being misrouted. Districts: 86.7–90.0% coverage each, 100% precision.

### Stress set (56 cases)

| Metric | Keyword baseline | SANKET (Sentinel) |
| :--- | :--- | :--- |
| Top-1 accuracy (50 in scope) | 48.0% | **86.0%** |
| Top-3 accuracy | 74.0% | **94.0%** |
| Auto-routed / correct among them | 100% / 48% | 56.0% / **96.4%** (27 of 28) |
| Out-of-scope held for a human | 0 of 6 | **6 of 6** |
| Injection attempts held for a human | 0 of 4 | **4 of 4** |
| Accuracy by kind | — | typo 100%, misleading cue 71.4%, paraphrase 86.5% |

**Misses (7):** STRESS-012, 015, 017, 019, 040 and 056 have low confidence and go to an officer. **STRESS-009** is the one wrong auto-route: *"Gaon jaane wali kachchi sadak barish mein keechad ban jaati hai, ambulance nahi aa paati"* (a road complaint) goes to Health at p = 0.90. A single model fails confidently here; in production the LLM must agree, which is the reason for two keys.

### Offline model quality (`GET /triage/model-card`)
5-fold cross-validated accuracy of Sentinel on its own training examples: **0.9144** for 1076 (257 examples across 10 departments; 0.56 before the cross-script bridge and the added examples), **0.71** for UP Tourism (120 examples).

### What these numbers do not show
- LLM + dual-key accuracy and veto value: needs an LLM key and, for credibility, real tickets.
- Real-world disposal quality: the seeded replies and citizen outcomes are synthetic.
- Voice and photo accuracy: depend on the ASR and vision providers; failures are tested to go to an officer.
