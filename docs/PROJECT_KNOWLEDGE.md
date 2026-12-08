# SANKET — Project Knowledge Base

> What the code actually does, where each piece lives, and where the pitch documents and the
> implementation disagree. Read this before changing anything or answering a judge.

**Snapshot:** reviewed at `main` @ `68591b9`; updated for branch `feat/sentinel-dual-key-triage` (2026-12-07, two rounds).
Items marked **new** were added on that branch. Competitor comparison: [`COMPETITIVE_ANALYSIS.md`](COMPETITIVE_ANALYSIS.md). Hackathon: AI Kaushal 2026, IIIT Lucknow, 8–9 Dec 2026.

---

## 1. One-paragraph summary

SANKET is a grievance **intake → triage → routing** engine for UP's CM Helpline 1076 / Jansunwai.
A citizen complaint arrives as text, voice or photo. PII is stripped locally. An LLM maps the redacted text
onto a YAML-defined department taxonomy and the UP district list, returning per-field confidences. An
independent offline model (**Sentinel**) and a district gazetteer verify that answer (**dual-key**), and
take over entirely when the LLM is unreachable. A router scores urgency/SLA and **auto-routes only when
the weakest critical confidence clears a threshold**; otherwise it abstains to a human queue. Every step
writes to an append-only audit log. Officers work a queue, can override any decision (reason mandatory),
and see duplicate clusters, a district choropleth, spike alerts, a Hindi daily briefing, a cost meter
and an evaluation scorecard that measures calibration and reports an adversarial stress set. After
routing, an officer's "resolved" reply is graded by the **Resolution Integrity Check**, and only the
citizen (on the public `/track` page) can close the ticket or reopen it. A deterministic
**prompt-injection guard** sends instruction-like complaints to a human.

---

## 2. Repository map

```
Sanket/
├── 01_one_pager.md … 07_team.md   Hackathon submission package (pitch-level; see §8 for drift)
├── SANKET_MASTER_IMPLEMENTATION_PLAYBOOK.md   The 20-phase build plan the code followed
├── log.md                         Phase-by-phase build log
├── docs/                          Knowledge base, strategy, judge Q&A, run sheet, limitations, ops docs
├── config/domains/*.yaml          Zero-code domain adapters (taxonomy, SLAs, threshold, Sentinel examples)
├── eval/gold_set.jsonl            150 synthetic, stratified gold cases (+ build_gold_set.py)
├── eval/stress_set.jsonl          52 adversarial cases (new) → eval/stress_report.json
├── scripts/run.mjs, start.*       One-command launcher (venv, Postgres, alembic, seed, API + web, --test)
├── docker-compose.yml             pgvector/pgvector:pg16 on :5433, redis:7 on :6379
├── backend/                       FastAPI (Python 3.11+)
│   ├── app/main.py                App, CORS, routers, background Sentinel warm-up
│   ├── app/core/                  config (pydantic-settings), db, redis, tracing (Langfuse + DB traces)
│   ├── app/api/                   HTTP layer (see §4)
│   ├── app/models/                SQLAlchemy models + Pydantic schemas
│   ├── app/services/              All business / AI logic (see §5)
│   ├── migrations/versions/       Alembic 0001 → 0008
│   ├── scripts/                   seed_db, seed_demo (1,500 tickets, resolutions + citizen outcomes, offline eval run), seed_duplicate_demo, stress_eval (new)
│   └── tests/                     26 pytest modules (sentinel, stress_eval, injection_guard need no DB; the rest need Postgres + pgvector)
└── frontend/                      React 19 + Vite + react-router + Framer Motion + Leaflet + Recharts
    └── src/app/*/page.tsx         9 routes (see §6)
```

> Earlier pitch drafts said "Next.js" (fixed 8 Dec 2026). The frontend is **React + Vite + react-router** (`frontend/package.json`);
> the `src/app/**/page.tsx` folder layout is a leftover naming convention.

---

## 3. Lifecycle of one complaint (text path)

```
POST /grievances/text
  │ 1. pii_redactor.redact()            Aadhaar / phone / names → typed placeholders (local regex + gazetteer)
  │ 2. ticket_id.detect_script_language  Devanagari vs Latin → "hi" | "en"
  │ 3. persist Grievance(status=pending) + audit: created, pii_redacted
  │ 4. 201 returned immediately with ticket_id
  ▼ BackgroundTasks → canonicaliser.run_canonicalisation_background()
  │ 5. load_taxonomy_context()           domain departments + categories, districts/blocks, cached Sentinel
  │ 6. build_canonicalisation_messages() taxonomy-grounded JSON prompt (redacted text only)
  │ 7. LLM call (OpenAI-compatible)      1 retry with the validation error fed back
  │    └─ LLM unreachable → _canonicalise_with_sentinel(): Sentinel + gazetteer classify      [new]
  │       locally, audit canonicalisation_failed → ai_canonicalised (sentinel), then step 9
  │ 8. _extract_json_and_validate()      Pydantic GrievanceObject + taxonomy membership checks
  │    └─ 2× invalid output → status=abstained, audit canonicalisation_failed
  │ 8a. scan_for_injection()             instruction-like text → dept/category confidence capped at 0.20,   [new]
  │                                      audit prompt_injection_suspected (actor guard). The prompt also
  │                                      fences the complaint in <complaint> tags.
  │ 8b. dual_key_check()                 Sentinel confidently prefers another dept → dept confidence   [new]
  │                                      capped; text names another district → district capped; district
  │                                      missing → gazetteer fills it. Audit dual_key_* (actor sentinel)
  │ 9. router.route_grievance()          urgency_model (rules) → overall = min(dept, category, district,
  │                                      [transcription], [vision_tags]) vs domain threshold (0.78)
  │                                      → auto_routed | abstained, audit routed|abstained + reason
  │10. deduplicator.embed_and_deduplicate()  embed summary → pgvector store → HDBSCAN within
  │                                      same dept + district, 30-day window → DuplicateCluster
  ▼
GET /grievances/{id}  (frontend polls) → status, fields, confidences, audit timeline
```

Voice (`/grievances/voice`) adds ASR → dialect normaliser before step 1; photo (`/grievances/photo`)
strips EXIF and calls a vision model for civic tags that are fused into the prompt (and into the
Sentinel's input). Both add their modality confidence to the router's `min()`.

### After routing: closing the loop (new)

```
auto_routed | overridden | reopened
  │ POST /grievances/{id}/resolution-check   dry run: integrity report while the officer types
  │ POST /grievances/{id}/resolve            409 if department not confirmed or wrong status;
  │                                          422 + report if flagged and acknowledge_flags=false
  ▼ status=resolved ("awaiting citizen"), GrievanceResolution row, audit resolved
GET  /track/{ticket_id}                      public, no PII: stage (Hindi + English), timeline, SLA, reply
POST /track/{ticket_id}/feedback
  ├─ satisfied → _close_on_citizen_confirmation() → status=closed, audit closed (actor citizen)
  └─ not satisfied + reason (+ redacted comment) → status=reopened, audit reopened
```

`_close_on_citizen_confirmation` is the only code that sets `closed`;
`test_responsible_ai_validation.py` parses the source (AST) to enforce that.

**Resolution Integrity Check** (`services/resolution_integrity.py`, `sanket-ric-v1`): score 0–100, pass
at 60, verdict *specific* only with no high-severity flag. Strengths: action verbs, date, number,
official/reference, photo evidence, place. Flags: `too_short`, `generic_only`, `promise_not_done`,
`copy_paste` (5-gram char Jaccard ≥ 0.75 with digits folded, vs replies on other complaints; ≥ 2 → high,
1 → `near_duplicate` medium), `off_topic` (Sentinel reads the reply as another department at ≥ 0.60),
`no_overlap`. A filled-in template (action + date/reference) is not treated as copy-paste.

---

## 4. HTTP API catalogue

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | API / Postgres / Redis component health |
| POST | `/grievances/text` | Text intake (JSON `{text, language?}`) |
| POST | `/grievances/voice` | Multipart audio + `language_hint` |
| POST | `/grievances/photo` | Multipart image + optional caption |
| GET | `/grievances` | Officer queue (filters, pagination, abstained-first) |
| GET | `/grievances/meta/filters` | Filter dropdown values |
| GET | `/grievances/{id}` | Ticket detail |
| PATCH | `/grievances/{id}/override` | Human override (reason code mandatory) |
| GET | `/grievances/{id}/audit` | Append-only audit trail |
| GET | `/clusters`, `/clusters/{id}` | Duplicate clusters |
| GET | `/districts/heatmap` | Per-district counts for the choropleth |
| GET | `/analytics/trends` · `/backlog` · `/spikes` | Trend, backlog, 48-h spike detection |
| GET | `/analytics/briefing` | Hindi *Dainik Samiksha* (LLM, number-validated, template fallback) |
| GET | `/analytics/cost-meter` · `/system-health` | ₹/1,000, spend, p95 per call type |
| GET/POST | `/admin/domain-configs`, `/{id}/activate` | Upload / activate YAML domain adapter |
| GET | `/eval/scorecard` · POST `/eval/run` | Latest eval run / re-run harness (incl. `extra_metrics`) |
| POST | `/triage/preview` | **New.** Redact → Sentinel → gazetteer → urgency → gate decision + word evidence. Stores nothing. |
| GET | `/triage/model-card` | **New.** How the active domain's Sentinel was trained and how well it cross-validates |
| POST | `/grievances/{id}/resolution-check` | **New.** Grade a draft reply (no write) |
| POST | `/grievances/{id}/resolve` | **New.** Record the reply; flagged replies need `acknowledge_flags` |
| GET | `/grievances/{id}/resolutions` | **New.** Reply history with integrity reports and citizen feedback |
| GET | `/track/{ticket_id}` | **New.** Public, PII-free status for the citizen |
| POST | `/track/{ticket_id}/feedback` | **New.** Citizen confirms (closes) or reopens with a reason |
| GET | `/analytics/resolution-quality` | **New.** Flagged / copy-paste / reopen rates per department, most repeated replies |

---

## 5. AI & logic components — what is really implemented

| Component | File | Implementation | Earlier pitch drafts claimed (all corrected 8 Dec 2026) |
|---|---|---|---|
| PII redaction | `services/pii_redactor.py` | Regex (Aadhaar 4-4-4, Indian mobiles), contextual name cues (Hindi + Latin), ~100-name gazetteer | regex + spaCy/Presidio NER, Verhoeff check |
| Canonicaliser | `services/canonicaliser.py` | OpenAI-compatible chat call, `temperature=0`, JSON mode, 1 retry, strict taxonomy validation, dual-key check, offline fallback | ✔ (+ new) |
| **Sentinel** (new) | `services/sentinel.py` | TF-IDF (words `w:`, phonetic words `p:`, phonetic bigrams `b:`, consonant skeletons `s:`, char 3–4-grams on the phonetic key `c:`, concepts `k:`; stop-list matched by phonetic key) → logistic regression over dept×category → temperature scaling fitted on out-of-fold logits; trained from YAML `examples:`; leave-one-word-out evidence in log-odds | — |
| **Gazetteer** (new) | `services/geo_gazetteer.py` | 75 districts, Latin + Devanagari + renamed aliases, block → district, context rules for everyday words, phonetic cross-script fallback (e.g. "चिनहट" → Chinhat), `display_name()` with current names; 0.95 / 0.85 / 0.40 policy | — |
| Text handling (new) | `services/text_norm.py` | Unicode-range tokenizer (Python `\w` drops Devanagari matras), nukta / chandrabindu folding, **script bridge**: `phonetic_key()` (Devanagari romanised with schwa deletion, then folds aa→a, w→v, z→j, ph→f, c→k, doubled letters) and `consonant_skeleton()` | — |
| **Injection guard** (new) | `services/injection_guard.py` | Deterministic patterns (English, Hinglish, Hindi): override, role reassignment, prompt probe, output tampering, markup. Fires → confidence cap 0.20 + audit | — |
| **Resolution integrity** (new) | `services/resolution_integrity.py` | Rules + Sentinel topic check on officer replies (see §3) | — |
| Confidence | `services/router.py` | LLM self-report, adjusted by dual-key into `calibrated_confidence_value`; overall = min of critical fields; calibration measured on `/eval` | "calibrated" |
| Urgency / SLA | `services/urgency_model.py` | 4 keyword tiers + per-dept prior from YAML | LightGBM |
| Embeddings | `services/embedder.py` | Hosted BGE-M3 if `EMBEDDING_API_URL` set, else hashed concept + char n-gram 1024-d vector | BGE-M3 |
| Dedup | `services/deduplicator.py` | sklearn `HDBSCAN(metric="cosine")` scoped to dept+district, 30-day window | HDBSCAN, 14-day window |
| ASR | `services/asr.py` | Whisper endpoint → IndicConformer fallback; needs `ASR_API_KEY` | ✔ |
| Dialect | `services/dialect_normaliser.py` | Awadhi/Bhojpuri → Hindi phrase map | ✔ |
| Vision | `services/vision_tagger.py` | Pillow EXIF strip + Qwen2.5-VL JSON tags; needs `VISION_API_KEY` | ✔ |
| Briefing | `services/briefing_generator.py` | Facts from SQL → LLM → every number checked against source facts → template fallback | ✔ (strong) |
| Spikes | `services/spike_detector.py` | Count ≥ `min_count` in a 48-h window per district × category | ✔ |
| Baseline | `services/baseline_router.py` | Keyword-count router, always guesses | ✔ |
| Eval | `services/eval_harness.py` | Mirrors production engines over the gold set; Top-1/3, Cov@95%P, MAE, pair-purity, p95, ₹; **new:** ECE + reliability bins, risk-coverage, Sentinel-only and dual-key stats, engine mix, district accuracy, stress-set summary (`scripts/stress_eval.py`) | ✔ |
| Domain adapter | `services/domain_loader.py` | YAML validated by Pydantic (now with `examples:` and `dual_key_verification`), stored in `domain_configs`, activated per request | ✔ (strong) |
| Tracing / cost | `core/tracing.py`, `services/cost_meter.py` | Every AI call → `ai_call_traces` + optional Langfuse (new call types `sentinel_verify`, `sentinel_canonicalise`) | ✔ |

### Taxonomy actually seeded (`jansunwai_1076`)
`JAL_NIGAM`, `PWD_ROADS`, `UPPCL_POWER`, `HEALTH_CMO`, `EDUCATION_BSA`, `REVENUE_DM` (6 departments, 26 categories,
167 Sentinel examples; Tourism has 120; 5-fold CV accuracy 0.88 and 0.71). Earlier pitch drafts listed `WCD_ANGANWADI` and `NAGAR_NIGAM`; the submission docs now use the real taxonomy.

### Districts
All 75 UP districts are seeded (from `backend/assets/up_districts.geojson`) with placeholder LGD codes where
the GeoJSON has none. Some stored names are pre-rename (Allahabad, Faizabad, Mahamaya Nagar); the gazetteer maps
Prayagraj, Ayodhya and Hathras to them, and the UI shows current names (`geo_gazetteer.CURRENT_NAMES`,
`frontend/src/lib/districts.ts`).

### Configuration switches
`SENTINEL_ENABLED` (env, default true) turns dual-key and the offline fallback on or off globally;
`dual_key_verification` (domain YAML, default true) turns dual-key on or off per domain;
`canonicalise_grievance(..., sentinel_fallback=False)` disables the fallback per call.

---

## 6. Frontend routes

| Route | File | What the officer / judge sees |
|---|---|---|
| `/` | `app/page.tsx` | Landing page, live stats, navigation |
| `/intake` | `app/intake/page.tsx` | Text / Voice / Photo tabs, **live triage preview** (`LiveTriagePreview`), status polling |
| `/dashboard` | `app/dashboard/page.tsx` | Filterable queue, abstained-first, duplicate badges, **disposal-quality panel** (`ResolutionQualityPanel`) |
| `/dashboard/:id` | `app/dashboard/[id]/page.tsx` | Ticket detail, confidences, **second-key explanation**, override modal, **close-the-loop panel** (`ResolutionPanel`, live integrity meter), audit timeline |
| `/track`, `/track/:ticketId` | `app/track/page.tsx` | **New.** Public, Hindi-first status; citizen confirms or reopens |
| `/heatmap` | `app/heatmap/page.tsx` | 75-district choropleth, spikes, backlog chart, briefing, cost meter |
| `/briefing` | `app/briefing/page.tsx` | Hindi daily briefing + "verify source facts" |
| `/eval` | `app/eval/page.tsx` | Scorecard vs keyword baseline, **Trust layer** (`EvalTrustPanel`, incl. stress-test card), language & district equity tables |
| `/admin/domain` | `app/admin/domain/page.tsx` | Upload / activate YAML domain adapter |

All HTTP calls go through `frontend/src/lib/api.ts`. Design tokens live in `src/styles/tokens.css`;
reusable components are exported from `src/components/index.ts` (documented in `frontend/COMPONENTS.md`).
Styling convention: inline styles over CSS variables, no CSS framework.

---

## 7. Data model (PostgreSQL 16 + pgvector)

`departments`, `districts`, `blocks` (reference) · `grievances` (core ticket, status enum
`pending|auto_routed|abstained|overridden|resolved|reopened|closed`; the last three via migration 0008) · `grievance_field_confidence` (`confidence_value` = raw
model report; `calibrated_confidence_value` = after dual-key, gated on when set) ·
`audit_log` (**append-only**: ORM `before_update/delete` guard + PG trigger; new actions
`dual_key_verified|dual_key_disagreement|dual_key_unverified|prompt_injection_suspected|resolved|reopened|closed`) · `grievance_embeddings` (`vector(1024)`) ·
`duplicate_clusters`, `duplicate_cluster_members` · `domain_configs` · `eval_gold_cases`,
`eval_runs` (+ `extra_metrics` JSON, migration 0007) · `ai_call_traces` ·
`grievance_resolutions` (new, 0008: officer reply redacted, integrity score/verdict/flags/version,
`flags_acknowledged`, citizen `citizen_satisfied`/`feedback_reason`/redacted comment/`feedback_at`).

---

## 8. Honest gaps found during review, and their status

| # | Gap | Why it matters on judging day | Status |
|---|---|---|---|
| G1 | Every live complaint abstained without an LLM key; no local model existed. | Venue Wi-Fi drops or the key's quota runs out → the core demo shows "Human Review" on every complaint. | **Fixed:** offline Sentinel fallback |
| G2 | Seeded scorecard came from `_DemoSeedEvalLLM`, a hand-written stub keyed on gold-set words → Top-1 = 100 %. | A judge who opens `seed_demo.py` would read the headline numbers as fabricated. | **Fixed:** stub removed; seed records a real, labelled offline run |
| G3 | Confidence = the LLM's self-reported number; nothing measured calibration. | "Calibrated abstention" is the main differentiator but was never measured. | **Fixed:** ECE, reliability diagram, risk-coverage on `/eval`; dual-key on top |
| G4 | Eval "Top-3" padded the LLM's answer with the *keyword baseline's* ranking. | The Top-3 number partly measured the baseline. | **Fixed:** uses SANKET's own Sentinel ranking |
| G5 | Officers saw *what* was decided but not *which words* drove it. | Explainability is the first thing a government judge asks about. | **Fixed:** evidence in live preview, ticket detail and audit reasons |
| G6 | Pitch docs promise LightGBM, spaCy/Presidio, Verhoeff, 14-day window, different departments, Next.js. | Claim/code mismatch is easy to spot and costs trust. | **Fixed (8 Dec):** `01`–`07` rewritten against the code and measured numbers; `05` now states that all data is synthetic or team-written and LGD codes are placeholders; `04` embeds real screenshots (`docs/screenshots/`) |
| G7 | `README.md` was pasted from rendered HTML: headings, code blocks and tables broken. | It is the first file every judge opens. | **Fixed** |
| G8 | Nothing after routing: no resolution, citizen confirmation or tracking. | UP's open question is disposal *quality*; IGRS and CPGRAMS already have feedback and tracking. | **Fixed:** integrity check, citizen confirm/reopen, `/track`, disposal-quality panel |
| G9 | Complaint text went into the LLM prompt unfenced. | A judge can type "ignore previous instructions" live. | **Fixed:** fenced prompt + deterministic guard + forced human review |
| G10 | Sentinel cross-validated at 0.56; Devanagari and romanised spellings didn't share features. | A weak second key can't credibly veto. | **Fixed:** script bridge + examples → 0.88 |
| G11 | Only an easy gold set (saturates at 100%). | Experts distrust 100%. | **Fixed:** 52-case adversarial stress set on `/eval` |
| G12 | Stale tests (assumed 5 districts, exact audit sequences) and a seed bug (hub weight keyed "Prayagraj" though stored as "Allahabad"). | `npm test` failed. | **Fixed:** 124 tests pass |
| G13 | Date filters read as UTC days; a complaint filed at 01:00 IST missed "today". A cost-meter test compared rounded totals with a 1e-6 tolerance. | Both failed only at certain hours, i.e. likely on judging morning. | **Fixed:** dates are Indian calendar days (`api/grievances.py` `IST`); tolerance = one rounding step |
| G14 | Found by the end-to-end run: the injection guard ran only on the LLM path. With no LLM key (the venue set-up), a submitted injection complaint was auto-routed; only the live preview caught it. | The demo's own attack beat would have failed on a submitted ticket. | **Fixed:** guard on the offline path too; regression test `test_injection_is_caught_on_the_offline_path_too` (fails without the fix) |

---

## 9. Running & testing

```powershell
npm start                      # scripts/run.mjs: venv, deps, Postgres (docker or local pg_ctl), alembic, seed, API :8001, web :3000
npm start -- --seed            # force re-seed demo data
npm test                       # bootstrap, then the backend pytest suite (124 tests)
cd backend; .\.venv\Scripts\python -m pytest tests/test_sentinel.py tests/test_injection_guard.py tests/test_stress_eval.py -q   # no DB needed
cd backend; .\.venv\Scripts\python -m scripts.stress_eval --json ../eval/stress_report.json
cd frontend; npm run typecheck; npm run build
```

Environment (`backend/.env`): `DATABASE_URL`, `LLM_API_KEY`/`LLM_BASE_URL`/`LLM_MODEL` (any OpenAI-compatible
provider), optional `ASR_*`, `VISION_*`, `EMBEDDING_API_URL`, `LANGFUSE_*`, `SENTINEL_ENABLED`.

Windows with Smart App Control: see [`KNOWN_LIMITATIONS.md`](KNOWN_LIMITATIONS.md) item 11 (pure-Python
SQLAlchemy and psycopg, `pgserver` Postgres, `python -m` launchers).
