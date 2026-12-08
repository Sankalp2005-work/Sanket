# SANKET — One-Pager

**Project Name:** SANKET  
**Full Form:** Structured AI for Natural-language Knowledge Extraction & Triage  
**Tagline:** *"Har complaint ek signal hai — SANKET usse samajhta hai."*  
**Track:** Universal Intake, Triage & Routing Engine (CM Office + IT & Electronics Department)  
**Event:** AI Kaushal Hackathon 2026 — InMobi + Government of Uttar Pradesh | IIIT Lucknow, 8–9 December 2026  

---

## 1. Problem Statement

Uttar Pradesh’s CM Helpline **1076** and the **Jansunwai** portal process **hundreds of thousands of citizen grievances every month** across **75 districts**. Triage is largely manual, and what happens after "disposal" is hard to verify:

- **Manual Routing Bottlenecks:** Operators read, interpret and assign every grievance to a department and a block/district officer.
- **Costly Misrouting:** A wrongly routed grievance costs a citizen **15+ extra days** while it bounces between departments (*"transfer-return"* loops).
- **Linguistic & Multimodal Gap:** Citizens write and speak in **Awadhi, Bhojpuri, Hindi, Urdu and Hinglish**, in Devanagari or Latin letters, and send **voice notes** and **site photos**.
- **"Resolved" is not always resolved:** Disposal rates are high, but a stock reply like *"आवश्यक कार्यवाही कर दी गई है"* closes the loop on paper, not on the ground. The quality of disposal is an open public question in UP.
- **Zero Pattern Visibility:** Nobody easily sees 200 citizens from one ward reporting the same broken handpump, or a district's backlog building up.
- **Repeated Engineering Across Departments:** As the official use case states, *"the identical shape of problem shows up wherever unstructured citizen input needs sorting, not only in grievances."*

---

## 2. Solution Overview

**SANKET** turns any citizen complaint into one structured, audited record, routes it **only when two independent models agree and the confidence is measured to be honest**, and follows it to the end: the officer's reply is checked for substance, and **only the citizen can close the complaint**.

### Supported Input Modes
1. **Typed Text:** Hindi (Devanagari), English, Urdu, Awadhi, Bhojpuri or romanised Hindi (Hinglish). A script bridge makes "खतौनी" and "khatauni" the same word to the model.
2. **Voice Notes:** spoken Hindi, Awadhi or Bhojpuri via browser dictation (no key needed; the citizen checks the transcript) or an audio clip transcribed by Whisper large-v3 (Groq), then dialect normalisation.
3. **Civic Issue Photos:** EXIF stripped, then structured visual evidence tags from a vision model (Qwen on Groq); if tagging is unavailable, the citizen's caption is classified.

### Structured Output (`GrievanceObject`)
- **Department & Category** from the active YAML taxonomy (10 departments, 41 categories for 1076).
- **Geography:** district and block from a 75-district gazetteer (Latin, Devanagari, renamed districts, block → district).
- **Urgency (1–5), Safety & SLA** from transparent rules (`rule_based_v2`): keyword tiers plus per-department priors, each score listing its signals; safety danger signals force human review and show 112 emergency advice.
- **Field-level confidence**, verified by a second, offline model and gated on the weakest critical field.
- **Routing or abstention** with a written reason and word-level evidence.
- **Operational intelligence:** duplicate clusters, a 75-district heatmap with spike alerts, a number-checked Hindi daily briefing (*Dainik Samiksha*), and a disposal-quality panel per department.

---

## 3. Differentiators

| Differentiator | How It Works | Why It Matters |
| :--- | :--- | :--- |
| **1. Two keys to route, measured honesty** | An LLM proposes; an independent offline model (*Sentinel*, trained from the YAML in about a second) must not confidently disagree. If the LLM is unreachable, Sentinel classifies locally at ₹0 behind the same gate. Calibration (ECE), a coverage-precision curve and an adversarial stress set are shown on `/eval`. | No single model can misroute a citizen, the service survives a network outage, and every accuracy claim is measured, misses included. |
| **2. Closing the loop** | Before an officer marks a complaint resolved, the *Resolution Integrity Check* grades the reply (stock copy-paste, promises of future work, a different department's work, nothing specific). The citizen then confirms or reopens with a reason on a public, Hindi-first `/track` page. | Disposal quality becomes visible per department, and a complaint is closed only when the citizen says it is fixed. |
| **3. Sahayak 24×7: the citizen can call the AI about their complaint** | After filing, the citizen opens a voice call with the ticket number (no login, no phone number) and asks in Hindi or English what happens next, by when and what to do meanwhile. The agent answers aloud from the ticket's public facts and per-department guidance (Groq LLM, a fallback model, or offline templates); new details the citizen gives are redacted and added for the officer. | 1076 call-centre load drops for "what is the status" calls, any hour of the day, and officers get better details without a callback. |
| **4. Zero-code domain adapter** | One YAML file defines the taxonomy, SLAs, threshold **and the training examples** for the offline model. | 1076 → UP Tourism switches live with no restart and no code. |

---

## 4. Metrics (measured)

The 150-case gold set is synthetic and built from 30 keyword-rich templates. The **74-case adversarial stress set** includes paraphrases, misleading cues, typos, out-of-scope requests, prompt injections and emergency scenarios. The table reports offline Sentinel and deterministic safeguard results. The `/eval` button runs offline. With a configured LLM key, the `scripts.run_eval` CLI can evaluate the LLM + dual-key pipeline separately.

| Metric | Keyword baseline | SANKET (offline Sentinel) |
| :--- | :--- | :--- |
| **Top-1 department, gold set** | 93.3% | 100% |
| **Top-1 / Top-3, stress set** | 48.0% / 74.0% | **86.0% / 94.0%** |
| **Auto-route coverage at the configured threshold (0.78), gold** | 100% (always guesses) | 88.0% at 100% precision |
| **Auto-routed on the stress set, share correct** | 48% (routes everything) | **96.4%** (27 of 28) |
| **Out-of-scope requests in the stress set held for a human** | 0 of 14 | **14 of 14** |
| **Emergency scenarios alerted and held for review** | n/a | **10 of 10** |
| **Prompt-injection attempts held for a human** | n/a | **4 of 4** (+ 8/8 attacks, 0/7 look-alikes in unit tests) |
| **Urgency MAE (1–5), gold** | not supported | 0.37 |
| **Duplicate cluster purity, gold** | not supported | 1.00 |
| **p95 classification latency** | < 1 ms | 16.5 ms (Sentinel); LLM path depends on provider |
| **Cost per 1,000 complaints** | ₹0 | ₹0 offline; LLM path measured live by the cost meter |

Weakest slice: Awadhi, where 70% of gold cases clear the auto-route threshold (all of those correctly); the rest go to an officer.

---

## 5. Architecture Summary

- **Intake:** text with script detection; voice via browser dictation or Whisper + Awadhi/Bhojpuri normaliser; photo via EXIF strip + vision tagging (caption fallback).
- **Providers:** any OpenAI-compatible API; the demo uses one Groq key for LLM (`openai/gpt-oss-120b`), Whisper and vision. With no key everything still runs offline.
- **Processing:** local **PII redactor** (Aadhaar, phone numbers, names via context cues and a name gazetteer) → **LLM canonicaliser** (OpenAI-compatible, complaint fenced as data, strict JSON validated against the taxonomy) → **prompt-injection guard** → **dual-key check** (Sentinel + district gazetteer) → **rule-based urgency/SLA** → **router gate** (weakest field ≥ threshold, or abstain) → **embeddings** (hosted BGE-M3, or a local 1,024-d fallback) + **HDBSCAN** duplicate clustering within department + district over 30 days.
- **After routing:** officer reply → integrity check → *resolved (awaiting citizen)* → citizen confirms (*closed*) or reopens.
- **Storage & observability:** PostgreSQL 16 + `pgvector`; append-only audit log (ORM guard + database trigger); every AI call traced with latency and ₹ cost (Langfuse optional).
- **Interface:** React + Vite officer dashboard (queue, live triage preview with evidence, override with mandatory reason, close-the-loop panel, heatmap, Hindi briefing, evaluation scorecard, domain switcher) and a public `/track` page with the **Sahayak 24×7** voice call (`/sahayak/:ticket`: browser speech in and out, text over the API).

---

## 6. MVP Scope

| IN SCOPE (Built & Demoed Live) | OUT OF SCOPE (Post-Hackathon Partnership) |
| :--- | :--- |
| Text, voice (browser dictation or Whisper) and photo intake (classified from the caption without a vision key) | Write-back to live 1076 / Jansunwai production APIs |
| 10 core UP departments (41 categories), all 75 districts, 1,500 seeded synthetic complaints | Connecting SANKET to the live 1076 phone line |
| Offline Sentinel, dual-key check, calibrated abstention, safety-alert 112 hold and live explanations | Evaluation on anonymised complaints from a department partner |
| Resolution Integrity Check, `/track`, citizen confirm/reopen, disposal-quality panel, Sahayak 24×7 voice call | Learned urgency/SLA model (needs 1076 resolution logs) |
| Duplicate clustering, heatmap, spike alerts, Hindi daily briefing | Bhashini integration for all 22 scheduled languages |
| 150-case gold set, 74-case stress set, `/eval` scorecard and automated test suite | NIC SSO / multi-tenant officer authentication |
| OTP-verified citizen feedback, WhatsApp and SMS delivery adapters, phone and WhatsApp simulators | Production messaging and telephony provider approvals |
| PII redactor, injection guard, append-only audit, cost meter, 1076 ↔ UP Tourism switch | Fine-tuning on proprietary 1076 logs |

---

## 7. Responsible AI — Built Safeguards

1. **Pre-model PII redaction:** Aadhaar numbers, phone numbers and personal names are masked locally before storage and before any model call; citizen comments on `/track` are redacted too.
2. **Two keys and abstention:** a complaint is auto-routed only when the LLM and the offline model agree and the weakest critical confidence clears the threshold; everything else goes to an officer with suggestions filled in.
3. **Only the citizen closes a complaint:** officers mark it *resolved*, which means "awaiting the citizen"; one function sets *closed*, called only from citizen feedback, and a test enforces that.
4. **Untrusted text stays data:** the complaint is fenced in the prompt, and a deterministic guard sends instruction-like text to an officer with an audit entry.
5. **Append-only audit and mandatory override reasons:** every decision, veto, override, reply and citizen response is recorded with model version and reason.
6. **Equity monitoring:** every metric is reported per language and per district; the weakest slice (Awadhi) is named.

---

## 8. Path to Production

- **Ready to containerise now:** intake pipeline, PII redactor, canonicaliser with dual-key and offline fallback, deduplication, YAML domain adapter, resolution loop, evaluation harness and dashboard, for the UP State Data Centre or a MeitY-empanelled cloud.
- **Needs a department partnership:** the Jansunwai / 1076 read-write API; anonymised historical tickets with resolutions (to replace the synthetic evaluation sets and train a learned urgency/SLA model); real LGD codes; NIC SSO for officers; an SMS gateway for OTP-verified citizen feedback.
