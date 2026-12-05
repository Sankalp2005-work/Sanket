# SANKET — Responsible AI Implementation & Safeguards

**Core Commitment:** In public governance, an uncalibrated AI that silently misroutes a citizen’s complaint is worse than no AI at all. Every safeguard below is **implemented in code and verifiable in the live demo**, not just a slide-deck promise.

---

## 1. Risk Inventory & Built Mitigations

| Risk | Likelihood | Impact | Built Mitigation |
| :--- | :--- | :--- | :--- |
| **Silent Misrouting** (wrong department/district adds 15+ days delay) | High (without gate) | High (citizen harm, officer distrust) | **Calibrated Abstention Gate:** Tickets below confidence threshold (`0.78` overall / `0.80` dept) are never auto-routed; they go to human review with top-3 candidates. |
| **Citizen PII Leakage** (Aadhaar/phone sent to external LLM APIs) | Medium | Critical (privacy & DPDP Act violation) | **Pre-LLM Deterministic PII Redactor:** Strips Aadhaar, phone numbers, emails, and names locally in `<15ms` *before* any LLM call. |
| **Automation Bias** (officers blindly rubber-stamp AI suggestions) | Medium | High (errors go uncorrected) | **Confidence & Evidence Display + Mandatory Override Reason:** Officers see exact confidence `%`, written reasoning, and low-confidence warnings; overrides capture structured reason codes. |
| **Language Inequity** (Awadhi/Bhojpuri speakers get lower accuracy than Hindi/English) | High | High (rural/marginalized exclusion) | **Dialect Normalizer + Per-Language Eval Slice:** Eval harness reports Top-1 accuracy separately for Hindi, Awadhi, and Bhojpuri to surface gaps. |
| **District Inequity** (aspirational/backward districts underperform urban hubs) | Medium | Medium-High | **District Equity Tracking:** Accuracy and abstention rates are tracked per district (e.g., Chitrakoot vs. Lucknow) in the Eval Scorecard. |
| **Premature Ticket Closure** (AI closes valid citizen complaints) | Low (if blocked) | Critical (denial of public service) | **Hard No Auto-Closure Policy:** SANKET’s output enum has *no* `CLOSED` state; AI can only route, merge, or abstain. |

---

## 2. Built Safeguards (Technical Implementation & Demo Verification)

### 2.1 Pre-LLM PII Redactor
- **What it is:** A deterministic local sanitization stage executed at the very start of the processing layer.
- **How it works technically:** Uses regex + Indian entity patterns (12-digit Verhoeff-checked Aadhaar numbers, `+91`/10-digit mobile numbers, emails, and Honorific+Name patterns) to replace sensitive tokens with `[AADHAAR_REDACTED]`, `[PHONE_REDACTED]`, and `[PERSON_REDACTED]`. Image EXIF metadata (GPS/camera ID) is stripped via `Pillow` before Vision LLM inference.
- **What it prevents:** Prevents citizen PII from ever entering LLM prompts, Langfuse trace logs, or `pgvector` embeddings.
- **How to verify in the demo:** Submit a complaint containing a dummy phone number (`9876543210`) and Aadhaar (`1234 5678 9012`). The Intake Stepper displays a green **PII Shield** badge showing `2 entities masked`, and the Langfuse trace payload confirms only `[PHONE_REDACTED]` and `[AADHAAR_REDACTED]` reached the LLM.

### 2.2 Calibrated Abstention Gate
- **What it is:** A confidence-based circuit breaker between the LLM Canonicaliser and the Department Router.
- **How it works technically:** Checks `overall_confidence >= 0.78` and `confidence.department >= 0.80` (configurable per YAML adapter). If either fails, `routing_decision` is forced to `ABSTAINED_HUMAN_REVIEW` with an explicit `abstention_reason`.
- **What it prevents:** Prevents low-confidence guesses from entering the wrong department’s backlog.
- **How to verify in the demo:** Upload Example C (photo of an unfinished Anganwadi building without a district name). The UI routes it to the **Human Review Queue** (`ABSTAINED`) while pre-populating `WCD_ANGANWADI (91%)` so the operator only fills in the missing district.

### 2.3 Immutable Audit Log
- **What it is:** An append-only PostgreSQL ledger recording every state transition for every ticket.
- **How it works technically:** The `audit_logs` table has `UPDATE` and `DELETE` permissions revoked at the database role level. Every row logs `ticket_id`, `event_type`, `actor` (`system` or `officer_id`), `model_version`, `confidence_snapshot`, `reason_text`, and `created_at`.
- **What it prevents:** Prevents silent tampering or unaccountable "black-box" routing decisions.
- **How to verify in the demo:** Click any ticket in the Officer Queue and open the **Audit Trail** drawer to inspect the timestamped JSON history of AI routing and human overrides.

### 2.4 Human Override with Mandatory Reason Capture
- **What it is:** A one-click correction workflow in the Officer Dashboard.
- **How it works technically:** Officers can change the AI-suggested department or district, but the **`Save Override`** button remains disabled until a structured reason (`Wrong Department`, `Multi-Department Split`, `Wrong District/Block`, `Insufficient Info`, `Other`) is selected. Overrides append a `HUMAN_OVERRIDE` event to `audit_logs`.
- **What it prevents:** Captures ground-truth feedback for future model calibration and prevents unlogged manual reassignments.
- **How to verify in the demo:** Select a ticket in the Queue View, change `UP Jal Nigam` → `Nagar Nigam`, select reason `Drainage vs Water Supply Overlap`, and observe the new `HUMAN_OVERRIDE` entry in the audit log.

### 2.5 No Auto-Closure Policy
- **What it is:** A hard architectural boundary restricting SANKET to triage and routing only.
- **How it works technically:** `RoutingDecision` enum permits only `AUTO_ROUTED`, `ABSTAINED_HUMAN_REVIEW`, and `MERGED_DUPLICATE`. No API endpoint or UI button exists for AI-initiated ticket closure.
- **What it prevents:** Eliminates the risk of AI falsely marking a citizen’s unresolved grievance as "resolved."
- **How to verify in the demo:** Inspect the Officer Dashboard and `GrievanceObject` schema—only human officers can close a grievance in downstream department workflows.

### 2.6 Transparent Confidence Display
- **What it is:** Per-field confidence bars (`Department`, `Category`, `District`, `Block`, `Urgency`) visible on every ticket card.
- **How it works technically:** Rendered directly from `FieldConfidence` in `GrievanceObject` alongside the written `routing_reason`.
- **What it prevents:** Mitigates automation bias by making AI uncertainty immediately visible to the reviewing officer.
- **How to verify in the demo:** Every card in the Officer Queue displays a color-coded confidence bar (`>=80%` green, `<80%` amber).

---

## 3. Equity Monitoring

### Language Equity
- **Measurement:** The `pytest` eval harness slices Top-1 routing accuracy and abstention rate across **Hindi**, **Awadhi**, and **Bhojpuri**.
- **Acceptable Gap Policy:** Accuracy on Awadhi and Bhojpuri must remain within **≤ 8 percentage points** of standard Hindi. If the gap exceeds 8%, the dialect normalizer dictionary and few-shot examples are expanded before deployment.

### District Equity
- **Measurement:** The Eval Scorecard tracks routing accuracy and abstention rates separately for urban hubs (`Lucknow`, `Varanasi`) versus rural/aspirational districts (`Chitrakoot`, `Sultanpur`).
- **Review Trigger:** If any district’s abstention rate exceeds **45%** or Top-1 accuracy drops **> 7 percentage points** below the state average, the system flags that district’s LGD/local-term mapping for human taxonomy review.

---

## 4. Decision Authority Matrix: AI vs. Human

| Decision Type | AI-Only | AI-Recommended, Human-Confirmed | Human-Only |
| :--- | :---: | :---: | :---: |
| PII Redaction & EXIF Stripping | ✅ | | |
| High-Confidence Routing (`>= 0.78`) | ✅ | | |
| Duplicate Cluster Linking (Master Ticket) | ✅ | | |
| Low-Confidence / Ambiguous Routing (`< 0.78`) | | ✅ | |
| Multi-Department Split / Escalation Alerts | | ✅ | |
| Department Override & Reason Logging | | | ✅ |
| Grievance Resolution & Final Closure | | | ✅ |
| Disciplinary / Field Inspection Action | | | ✅ |

---

## 5. What We Explicitly Do Not Do

1. **Never Auto-Close:** SANKET never closes or dismisses a citizen grievance.
2. **Never Contact Citizens Directly:** SANKET does not send automated AI replies, SMS, or calls to citizens without officer approval.
3. **Never Store Raw PII in AI Logs:** Raw Aadhaar, phone numbers, or personal names are stripped prior to LLM/embedding calls.
4. **Never Route Without a Written Reason:** Every routing decision must include a human-readable `routing_reason` grounded in input evidence.

---

## 6. Limitations & Honest Unknowns

- **Real Awadhi/Bhojpuri ASR Gap:** While `Whisper large-v3` and `IndicConformer` handle clean recordings well, heavy rural background noise, overlapping speakers, and code-switched regional idioms in live 1076 phone calls (8kHz telephony audio) will reduce ASR word accuracy compared to our 10–15 studio/team clips.
- **Synthetic Data Limitations:** Roughly 60% of our 1,500-record MVP corpus is synthetic-augmented. Real citizen complaints contain unpredictable abbreviations, emotional sarcasm, and multi-page scanned PDFs that will require calibration during a pilot with real anonymized 1076 data.
- **75-District Scale Unknowns:** We have architected `pgvector` partitioning and YAML LGD tables for all 75 districts and 826 blocks, but we have only stress-tested `HDBSCAN` clustering and `p95` latency at 5-district / 1,500-ticket scale—not at 100,000+ monthly live tickets.
