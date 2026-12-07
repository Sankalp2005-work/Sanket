<div align="center">

# SANKET

### Structured AI for Natural-language Knowledge Extraction & Triage

**"Har complaint ek signal hai — SANKET usse samajhta hai."**

![Hackathon](https://img.shields.io/badge/AI%20Kaushal%20Hackathon-2026-1f6feb?style=for-the-badge)
![Track](https://img.shields.io/badge/Track-Intake%2C%20Triage%20%26%20Routing-8957e5?style=for-the-badge)

![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React%2019%20%2B%20Vite-20232A?logo=react&logoColor=61DAFB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL%2016-4169E1?logo=postgresql&logoColor=white)
![pgvector](https://img.shields.io/badge/pgvector-336791)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)
![Python](https://img.shields.io/badge/Python%203.11+-3776AB?logo=python&logoColor=white)

</div>

| | |
|---|---|
| **Hackathon** | AI Kaushal Hackathon 2026 — InMobi + Government of Uttar Pradesh |
| **Track** | Universal Intake, Triage & Routing Engine (CM Office + IT & Electronics Department) |
| **Venue / dates** | IIIT Lucknow · 8–9 December 2026 |
| **Team** | Adarsh & Sankalp Tewari — 4th-year CSE, Uttar Pradesh |

---

## What is SANKET?

Citizen complaints reach the UP government through many doors (the 1076 helpline, Jansunwai and
more) in Hindi, Awadhi, Bhojpuri, Urdu, Hinglish and English, as text, voice notes and photos.
Sorting them by hand is slow, and a misrouted complaint costs the citizen weeks.

SANKET turns any complaint into one structured, audited record and routes it to the right
department **only when two independent models agree and the confidence is measured to be honest**.
Everything else goes to an officer, with the AI's suggestions and reasons already filled in.
It then follows the complaint to the end: the officer's "resolved" reply is checked for
substance, and **only the citizen can close the complaint**.

## Why it is different

| | What it means | Where to see it |
|---|---|---|
| 🔐 **Dual-key routing** | An LLM proposes; an independent offline model (*Sentinel*) must not confidently disagree. A confident veto caps the confidence and sends the case to a human. No single model can misroute a citizen alone. | Audit timeline on `/dashboard/:id` (`dual_key_verified` / `dual_key_disagreement`) |
| ✈️ **Works offline** | If the LLM is unreachable (no Wi-Fi, quota exhausted), Sentinel classifies locally in milliseconds at ₹0, and the **same** confidence gate decides. | Unset `LLM_API_KEY` and submit a complaint |
| 🔍 **Explains itself live** | As the citizen types, the intake page shows department probabilities, district, urgency, the PII found, and *which words* drove the decision. | `/intake` → Live AI triage |
| 📏 **Measured calibration** | The scorecard reports Expected Calibration Error, a reliability diagram and a coverage-vs-precision curve, so "abstain when unsure" rests on measured numbers. | `/eval` → Trust layer |
| ✅ **Closing the loop** | Before an officer marks a complaint resolved, the *Resolution Integrity Check* grades the reply: stock copy-paste phrases, promises of future work and replies about a different problem are flagged with reasons. The citizen then confirms (closes) or reopens with a reason, on a public Hindi-first page. A disposal-quality panel shows flagged and reopened shares per department. | Ticket detail → Resolve; `/track/:ticket`; dashboard → Disposal quality |
| 🛡️ **Prompt-injection shield** | The complaint is fenced off in the LLM prompt, a deterministic guard (Hindi, Hinglish, English) spots text addressed to the AI and forces human review, and the offline second key can't be prompted at all. | Type *"ignore previous instructions"* on `/intake` |
| 🧪 **Hard, honest testing** | Besides the gold set, a 52-case adversarial stress set (paraphrases, misleading cues, typos, out-of-scope requests, injections) is reported with its misses: top-1 0.87, 96% precision on what auto-routes, 6/6 out-of-scope and 4/4 injections held for a human. | `/eval` → Stress test |
| 🔌 **Zero-code domain adapters** | One YAML file defines a department taxonomy, SLAs, thresholds **and the training examples** for the offline model. Switch 1076 → UP Tourism live with no restart. | `/admin/domain`, `config/domains/*.yaml` |

Plus: multimodal intake (text, voice via Whisper/IndicConformer, photo via a vision LLM),
deterministic pre-LLM PII redaction, an append-only audit log, mandatory-reason human override,
pgvector + HDBSCAN duplicate clustering, a 75-district choropleth with spike alerts, a
number-validated Hindi daily briefing, a live ₹/1,000 cost meter, and a script bridge so
Devanagari and romanised Hindi ("खतौनी" / "khatauni") are read as the same word.

## How a complaint flows

```mermaid
flowchart LR
    A[Citizen complaint<br/>text · voice · photo] --> B[PII redactor<br/>local, deterministic]
    B --> C{LLM reachable?}
    C -- yes --> D[LLM canonicaliser<br/>taxonomy-grounded JSON]
    D --> E[Dual-key check<br/>Sentinel + district gazetteer]
    C -- no --> F[Offline Sentinel<br/>+ district gazetteer]
    E --> G{Confidence gate<br/>weakest field ≥ threshold?}
    F --> G
    G -- yes --> H[Auto-routed to department]
    G -- no --> I[Human review queue<br/>suggestions pre-filled]
    H --> J[(Postgres + pgvector<br/>append-only audit log)]
    I --> J
    J --> K[Duplicate clusters · heatmap · Hindi briefing · eval]
```

### After routing: closing the loop

```mermaid
flowchart LR
    R[Routed to department] --> O[Officer writes reply]
    O --> Q{Resolution Integrity Check<br/>specific? on topic? not copy-paste?}
    Q -- flagged --> A[Officer must acknowledge<br/>audited]
    Q -- specific --> S[Resolved · awaiting citizen]
    A --> S
    S --> T["/track page (Hindi-first, no PII)"]
    T -- "Yes, solved" --> C[Closed by the citizen]
    T -- "No + reason" --> X[Reopened] --> O
```

## Quick start

**Prerequisites:** Node.js 20+, Python 3.11+, and either Docker Desktop or a local PostgreSQL 16 with pgvector.

```powershell
copy backend\.env.example backend\.env      # add LLM_API_KEY for live LLM routing (optional)
npm start                                    # venv, deps, Postgres, migrations, demo seed, API :8001, web :3000
```

Open <http://localhost:3000>. Other commands:

| Command | What it does |
|---|---|
| `npm start -- --seed` | Reset and re-seed the demo dataset (1,500 complaints, honest offline eval run) |
| `npm test` | Bootstrap everything, then run the backend test suite (123 tests) |
| `cd backend; python -m scripts.stress_eval` | Adversarial stress report (no DB needed) |
| `cd backend; .venv/Scripts/python ../scripts/e2e/api_check.py` | 60-check end-to-end run against the live API (re-seed afterwards) |
| `cd backend; .venv/Scripts/python ../scripts/e2e/ui_check.py` | 20-check UI run in headless Edge, with screenshots in a temp folder (re-seed afterwards) |
| `cd frontend; npm run typecheck; npm run build` | Frontend checks |

Without `LLM_API_KEY` the system still works end to end: the offline Sentinel handles
classification and the scorecard says so explicitly.

> [!WARNING]
> Never commit `.env` files, and never put provider API keys in `frontend/`.

## Documentation

| Read this | For |
|---|---|
| [`docs/PROJECT_KNOWLEDGE.md`](docs/PROJECT_KNOWLEDGE.md) | How the code actually works: module map, request lifecycle, API catalogue, data model |
| [`docs/COMPETITIVE_ANALYSIS.md`](docs/COMPETITIVE_ANALYSIS.md) | SANKET compared with CPGRAMS/IGMS, UP IGRS, Samadhan Didi and other teams, with sources |
| [`docs/WINNING_STRATEGY.md`](docs/WINNING_STRATEGY.md) | Review findings, what was enhanced and why, the demo story, what to build next |
| [`docs/JUDGE_QA.md`](docs/JUDGE_QA.md) | Hard questions judges will ask, with honest answers |
| [`docs/DEMO_RUN_SHEET.md`](docs/DEMO_RUN_SHEET.md) | Step-by-step live demo |
| [`docs/KNOWN_LIMITATIONS.md`](docs/KNOWN_LIMITATIONS.md) | What is not done, stated plainly |

### Submission package

| # | File | Contents |
|---|---|---|
| 1 | [`01_one_pager.md`](01_one_pager.md) | Problem, solution, differentiators, metrics, MVP scope |
| 2 | [`02_architecture.md`](02_architecture.md) | Components, schemas, data flows, scaling and cost |
| 3 | [`03_eval_plan.md`](03_eval_plan.md) | Gold set, metric formulas, baseline, harness |
| 4 | [`04_mockups.md`](04_mockups.md) | Intake, officer dashboard, heatmap / briefing / scorecard |
| 5 | [`05_data_sources.md`](05_data_sources.md) | Data ledger and exclusions |
| 6 | [`06_responsible_ai.md`](06_responsible_ai.md) | Risks, safeguards, equity monitoring, limitations |
| 7 | [`07_team.md`](07_team.md) | Team and execution plan |

## Responsible AI at a glance

| Safeguard | How it is enforced |
|---|---|
| PII never reaches a model | Regex + contextual + gazetteer redaction runs before storage and before any model call |
| Two keys to auto-route | LLM decision must survive the Sentinel's independent check |
| Abstain when unsure | Weakest critical confidence must clear the domain threshold; calibration is measured |
| Nothing is silent | Every decision, veto and override is in an append-only audit log (ORM guard + DB trigger) |
| Humans decide | Officers override anything (reason required); only the citizen's confirmation closes a complaint (enforced by a code-structure test) |
| Untrusted text stays data | Complaint fenced in the prompt; injection guard forces human review and is audited |
| Closure has substance | Officer replies graded with stated reasons; flagged replies need audited acknowledgement |
| Explainable | Word-level evidence and written routing reasons on every ticket |

---

<div align="center">

Built for the AI Kaushal Hackathon 2026 · IIIT Lucknow

</div>
