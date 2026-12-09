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
| 📞 **Sahayak 24×7, the citizen's AI helpline** | After filing, the citizen opens a voice call with the ticket number (no login, no phone number). They ask in Hindi or English what happens next, by when and what to do meanwhile; the agent answers aloud from the ticket's public facts and per-department guidance, never the complaint text. New details they give (a landmark, how many households) are redacted and added for the officer. Works with Groq (fallback model on failure) or fully offline. | `/sahayak`, "Talk to Sahayak" on the receipt and on `/track/:ticket` |
| 📞 **Every citizen, every channel, every loop closed** | A citizen with only a keypad phone calls, says the problem, presses 1 and hears the ticket's phone code; a WhatsApp user just describes the problem in chat; a CSC operator files for someone without a phone and enters a family number. All three go through the same redaction, triage and audit. A **loop watchdog** escalates overdue complaints (L2 district → L3 DM → L4 state), reminds silent citizens on WhatsApp or by an automated call with a keypad answer, and puts the rest on the helpline's callback list. Nothing closes without the citizen's own "yes". | `/demo/phone`, `/loops`, [END_TO_END_LOOPS.md](docs/END_TO_END_LOOPS.md) |
| 💬 **WhatsApp, phone line and OTP, free for the demo** | The citizen links a complaint on WhatsApp (`START <ticket>`), gets every status change, replies `1`/`2` to confirm or reopen a fix and asks questions answered by Sahayak. Before confirming, reopening or adding details they verify their number with a one-time code sent on WhatsApp (no SMS, so no DLT). A Twilio trial line lets Sahayak talk by phone in Hindi. Numbers are hashed and encrypted, never logged. Without any account everything runs in demo mode with a WhatsApp simulator. | `/demo/whatsapp`, the verification card on `/track/:ticket`, [setup guide](docs/DEMO_SETUP_WHATSAPP_PHONE.md) |
| 🛡️ **Prompt-injection shield** | The complaint is fenced off in the LLM prompt, a deterministic guard (Hindi, Hinglish, English) spots text addressed to the AI and forces human review, and the offline second key can't be prompted at all. | Type *"ignore previous instructions"* on `/intake` |
| 🧪 **Adversarial stress test** | Across 74 team-written cases, offline Sentinel achieved 86% top-1 accuracy and 96.4% precision on in-scope cases it would auto-route. All 14 out-of-scope requests and four prompt injections were held for review. All 10 emergency cases triggered an alert and were held. | `/eval` → Stress test |
| 🚨 **Safety alert & 112 escalation** | Complaints mentioning violence, threats, harassment, active floods, trapped people or life-threatening hazards never auto-route (held for immediate officer action with a `safety_alert` audit) and display the 112 emergency advice live on `/intake`, `/track` and in Sahayak. | Type *"padosi jaan se maarne ki dhamki de raha hai"* on `/intake` |
| 🔌 **Zero-code domain adapters** | One YAML file defines a department taxonomy (10 UP departments, 41 categories for 1076), SLAs, thresholds **and the training examples** for the offline model. Switch 1076 → UP Tourism live with no restart. | `/admin/domain`, `config/domains/*.yaml` |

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
    R --> V["Sahayak 24×7 voice call<br/>status · by when · next steps"]
    V -- "new detail (redacted)" --> O
    R -- "deadline passed" --> E[Loop watchdog escalates<br/>L2 → L3 → L4, citizen told]
    S -- "citizen silent" --> M[Reminder on WhatsApp / keypad call<br/>then helpline callback list]
    M --> T
```

The citizen can answer on the web page, on WhatsApp (`1`/`2`) or on the keypad of any
phone; it is the same function (`apply_citizen_feedback`), the only one that can close.

## Quick start

**Prerequisites:** Node.js 20+, Python 3.11+, and either Docker Desktop or a local PostgreSQL 16 with pgvector.

```powershell
copy backend\.env.example backend\.env      # optional: paste a Groq key into LLM_API_KEY
npm start                                    # venv, deps, Postgres, migrations, demo seed, API :8001, web :3000
```

Open <http://localhost:3000>. The home page is the citizen's front door (Hindi first: file,
track, ask Sahayak, call 1076); **अधिकारी · Officer console** in the menu or footer leads to
the officer workspace, and `/about` explains how SANKET works. Other commands:

| Command | What it does |
|---|---|
| `npm start -- --seed` | Reset and re-seed the demo dataset (1,500 complaints, honest offline eval run) |
| `npm test` | Bootstrap everything, then run the backend test suite |
| `cd backend; python -m scripts.stress_eval` | Adversarial stress report (no DB needed) |
| `cd backend; .venv/Scripts/python ../scripts/e2e/api_check.py` | End-to-end API checks for safety, location lookup, OTP, phone and WhatsApp filing, CSC intake, and the loop watchdog. Use a seeded test database. |
| `cd backend; .venv/Scripts/python ../scripts/e2e/ui_check.py` | Browser checks in headless Edge with screenshots in a temp folder. Use a seeded test database. |
| `cd backend; .venv/Scripts/python ../scripts/e2e/provider_check.py` | Live check of the real providers in `backend/.env`: LLM, Whisper on real speech, vision, then the full pipeline |
| `$env:SANKET_WEB_PORT=3100; npm start` | Serve the UI on another port when 3000 is taken |
| `$env:SANKET_API_RELOAD=1; npm start` | Development: restart the API automatically when backend code changes |
| `cd backend; .venv/Scripts/python -m scripts.run_eval --engine llm --limit 30` | Gold-set evaluation through the LLM + dual-key pipeline on a 30-case sample (the `/eval` button runs the offline engine) |
| `cd frontend; npm run typecheck; npm run build` | Frontend checks |

**AI providers.** One Groq key (`LLM_API_KEY` in `backend/.env`) powers classification
(`openai/gpt-oss-120b`), voice clips (Whisper large-v3) and photo tagging (Qwen vision);
any OpenAI-compatible provider works (see `.env.example`). Without a key the system still
works end to end: the offline Sentinel classifies text, the Voice tab uses browser dictation,
photos are classified from their caption, Sahayak answers from built-in Hindi/English templates,
and the scorecard says which engine decided. Set `LLM_FALLBACK_MODEL` (e.g. `openai/gpt-oss-20b`)
so Sahayak retries a second model before falling back to templates.

Groq's free tier allows about 8,000 tokens a minute (roughly 5 classifications or 7 Sahayak
turns). SANKET is built for that: a complaint waits at most one short retry before the offline
Sentinel decides, Sahayak never waits (fallback model, then templates), the Hindi briefing uses its
verified template and caches validated LLM briefings, and the `/eval` button runs the offline
engine. A paid tier removes these limits without code changes.

**WhatsApp, phone and OTP.** `backend/.env` turns on `CITIZEN_OTP_REQUIRED` and the developer
outbox, so the full flow works with no account: codes and messages appear on the **WhatsApp**
page (`/demo/whatsapp`). To use a real phone, add Meta's free WhatsApp test number, an optional
Twilio trial number and a free `cloudflared` tunnel, as described in
[`docs/DEMO_SETUP_WHATSAPP_PHONE.md`](docs/DEMO_SETUP_WHATSAPP_PHONE.md). No registration with
DLT or a telecom operator is needed for the demo. Citizens without WhatsApp can ask for the
code by SMS; in production that needs a DLT-registered OTP template (`SMS_TEMPLATE_OTP`).

> [!WARNING]
> Never commit `.env` files, and never put provider API keys in `frontend/`.

## Deploy

For the public demo across Vercel, Render and Neon, see [Cloud deployment](docs/DEPLOY_CLOUD.md).

Three containers (PostgreSQL + pgvector, the API, nginx serving the app and proxying `/api`):

```bash
echo "POSTGRES_PASSWORD=$(openssl rand -hex 24)" > .env
cp backend/.env.production.example backend/.env.production    # fill in domain + keys
SANKET_DOMAIN=sanket.example.in docker compose -f docker-compose.prod.yml --profile https up -d --build
```

With `APP_ENV=production` the API refuses to start with demo settings, a missing encryption
key or open officer routes. Officers sign in with an **email and password** (`OFFICER_ACCOUNTS`,
hashed with `python -m scripts.hash_officer_password`) or a named/shared access key; either way
overrides and resolutions are audited under the signed-in officer. Demo servers offer a built-in
demo officer, **sanket.officer.demo@gmail.com / Sanket@1076** (never active in production).
Citizen pages never need a sign-in.
CI builds both images and smoke-tests the production stack on every push. For a public
demo with synthetic data use `APP_ENV=demo SEED_DEMO=true` (same hardening, simulators on,
a "demo data" banner on every page). The site installs as an app on Android (PWA) and
officers can print QR posters (`/poster`) that open the complaint form for a district. Full guide:
[`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).

## Documentation

| Read this | For |
|---|---|
| [`docs/PROJECT_KNOWLEDGE.md`](docs/PROJECT_KNOWLEDGE.md) | How the code actually works: module map, request lifecycle, API catalogue, data model |
| [`docs/COMPETITIVE_ANALYSIS.md`](docs/COMPETITIVE_ANALYSIS.md) | SANKET compared with CPGRAMS/IGMS, UP IGRS, Samadhan Didi and other teams, with sources |
| [`docs/WINNING_STRATEGY.md`](docs/WINNING_STRATEGY.md) | Review findings, what was enhanced and why, the demo story, what to build next |
| [`docs/JUDGE_QA.md`](docs/JUDGE_QA.md) | Hard questions judges will ask, with honest answers |
| [`docs/DEMO_RUN_SHEET.md`](docs/DEMO_RUN_SHEET.md) | Step-by-step live demo |
| [`docs/KNOWN_LIMITATIONS.md`](docs/KNOWN_LIMITATIONS.md) | What is not done, stated plainly |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | What to build next, in order, with effort and dependencies |
| [`docs/END_TO_END_LOOPS.md`](docs/END_TO_END_LOOPS.md) | Every citizen type and channel, the 16 loops and how each closes, competitors and USP, UP integration path, 6-minute pitch |
| [`docs/DEMO_SETUP_WHATSAPP_PHONE.md`](docs/DEMO_SETUP_WHATSAPP_PHONE.md) | Free demo setup: Meta WhatsApp test number, Twilio trial line, tunnel; what is protected and how |
| [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) | Production deployment: containers, required keys, what production mode enforces, officer access, webhooks, demo server, backups, CI verification |
| [`docs/INDIA_STACK.md`](docs/INDIA_STACK.md) | India set-up: Bhashini / Sarvam, SMS under TRAI's DLT rules, DPDP Act mapping, IST, Indian phone providers, where the AI runs, Colab AI server status |
| [`docs/PLAN_PHONE_MESSAGING_INDIA.md`](docs/PLAN_PHONE_MESSAGING_INDIA.md) | Plan for the phone line, OTP, WhatsApp/SMS updates, AI queue and retraining, with Indian regulatory requirements |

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
| Only the citizen's verified number can act | Confirming, reopening and adding details need a WhatsApp one-time code; the first verified number owns the complaint; numbers are hashed and encrypted, and audit entries never contain them |
| The voice agent knows only public facts | Sahayak sees the same PII-free view as `/track` plus department guidance; citizen words are redacted and injection-checked; it cannot route, close or reopen |

---

<div align="center">

Built for the AI Kaushal Hackathon 2026 · IIIT Lucknow

</div>
