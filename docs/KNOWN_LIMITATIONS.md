# SANKET — Known Limitations & Technical Debt

Honest technical gaps, from Phases 0–19 and the enhancement rounds of 7 Dec 2026:

1. **Redis Service on Windows Dev Machine:**
   - `docker` is not installed in the current Windows environment, and Redis is not running natively on `localhost:6379`.
   - `/health` honestly reports `status: "degraded"` with `components.redis.status = "unhealthy"` while `api` and `database` (`PostgreSQL 16 + pgvector`) are `healthy`.
   - Async intake currently runs via FastAPI `BackgroundTasks` rather than a Redis worker queue; running `docker compose up -d` (or Memurai/Redis) restores `healthy` status on `/health`.

2. **Placeholder LGD Codes in Reference Seed:**
   - `backend/scripts/seed_db.py` uses placeholder database identifiers for the five seeded districts and 12 seeded blocks. The read-only gazetteer includes verified LGD codes for 826 development blocks and 350 tehsils. Formal onboarding still needs district-code reconciliation and a database import.

3. **Offline Embedding & Seed-Time Evaluation Fallbacks:**
   - When `EMBEDDING_API_URL` is unset, `embedder.py` uses `LocalMultilingualCivicEmbedder` (`bge-m3-local-civic-fallback-v1`) combining multilingual civic concept normalization + character n-grams rather than live `BAAI/bge-m3` neural weights.
   - `eval/gold_set.jsonl` contains `150` synthetically generated stratified cases (`gold_set_provenance = "synthetic_stratified_150"`, `is_synthetic: true`), not externally double-annotated live 1076 grievances.
   - The old hand-written seed evaluator (`_DemoSeedEvalLLM`) was removed. `seed_demo.py` now records a real offline run (Sentinel only, labelled as such). The gold set saturates (150/150) because it is built from 30 keyword-rich templates; the adversarial stress set (item 9) is the harder test. `POST /eval/run` uses the configured LLM plus dual-key, or the Sentinel fallback when no key is set.

4. **External Provider Keys Required for Live Multimodal Inference:**
   - Live LLM canonicalisation, Whisper ASR on audio clips and photo tagging need one real provider key in `backend/.env` (`LLM_API_KEY`; the demo is set up for Groq, and ASR/vision reuse it). Langfuse cloud tracing needs `LANGFUSE_*`. Without keys: text is classified by the offline Sentinel, voice works through browser dictation (needs internet and Edge/Chrome), photos are classified from their caption, and an audio clip or uncaptioned photo goes to an officer. `scripts/e2e/provider_check.py` verifies the live providers.
   - Browser dictation sends audio to the browser vendor's speech service before SANKET's redaction (disclosed on the Voice tab).

5. **PII Redactor Name Coverage & Image PII:**
   - `pii_redactor.py` uses deterministic regex + contextual cues + curated Indian name gazetteer (zero external calls). Unlisted rare names without contextual prefixes (`"Mera naam ..."`, `"Shri ..."`) may not be masked; similarly, `vision_tagger.py` strips EXIF metadata and forbids person descriptions in the prompt, but does not run pixel-level face/license-plate blurring.

6. **Database Role Enforcement vs Trigger Guard:**
   - `audit_log` immutability is enforced at both SQLAlchemy ORM (`before_update`/`before_delete`) and PostgreSQL trigger (`trg_audit_log_append_only`) levels. Separating a non-superuser PostgreSQL application role with `REVOKE UPDATE, DELETE` is recommended for production deployment.

7. **Offline Sentinel model and dual-key verification (added 2026-12-07):**
   - Sentinel is trained on team-written synthetic examples in `config/domains/*.yaml` (257 across 10 departments for `jansunwai_1076`, 120 for `up_tourism`; max word overlap with any gold case 0.27). It is a second key and an offline fallback, not a replacement for the LLM; its standalone accuracy and calibration are reported separately on `/eval`.
   - Dual-key verification only vetoes when Sentinel is at least 0.50 confident in a *different* department. When Sentinel has no in-vocabulary signal or is unsure, the LLM decision stands and the audit log records `dual_key_unverified`.
   - The fallback runs only when the LLM is unreachable. A reachable LLM that returns invalid output twice still abstains.
   - District gazetteer confidences (0.95 explicit, 0.85 via block, 0.40 ambiguous) are a documented rule-based policy, not learned. Everyday-word aliases ("basti", Latin "banda") need a district cue ("jila", "जिला", "district") nearby.
   - Urgency remains rule-based (keyword tiers + YAML priors). A learned model (e.g. LightGBM) needs resolution timestamps and is planned, not built.
   - Verified: `npm test` passes (see item 11 for the Windows set-up used).
   - The script bridge (Devanagari romanisation with schwa deletion + phonetic folds) is a hand-written approximation, not a full transliteration standard. Rare conjuncts and Urdu-script text are not bridged; Urdu still reaches the LLM.

8. **Prompt-injection guard (added 2026-12-07):**
   - The guard is a deterministic pattern list (English, Hinglish, Hindi). A novel phrasing it does not know can get past it; the fenced prompt and the dual-key check are the other two layers. In tests it catches 8/8 known attack phrasings and flags 0/7 look-alike benign complaints (`tests/test_injection_guard.py`), which is a small sample.
   - A false positive only costs an officer review, never a misroute.
   - The guard runs on both the LLM path and the offline Sentinel path (the second was missing until the 8 Dec end-to-end run caught it).

9. **Adversarial stress set (added 2026-12-07):**
   - `eval/stress_set.jsonl` contains 74 team-written cases. One case (STRESS-014) has 0.45 word overlap with a Sentinel training example. Four emergency misses informed the safety-rule changes, so the emergency result measures regression coverage. Independent evaluation is still open.
   - It measures Sentinel alone. With an LLM key, the dual-key result on it is not yet reported.

10. **Closing the loop (added 2026-12-07):**
   - The Resolution Integrity Check is rules plus Sentinel's topic check, not a learned model. A specific-sounding false reply passes; only the citizen's confirmation catches that. Its thresholds (pass score 60, copy-paste similarity 0.75) are set by judgement on synthetic replies.
   - `/track` feedback has **no OTP**: anyone with a ticket number can confirm or reopen. Ticket numbers are random 6-hex suffixes (16.7 million values), which slows guessing but does not authenticate. Production needs OTP to the registered mobile and rate limiting.
   - No automatic escalation yet on repeated reopening, and no SMS/IVR notice to the citizen; the 1076 feedback call remains the main channel.
   - Seeded resolutions and citizen outcomes are synthetic, generated with illustrative per-department rates. The disposal-quality panel shows how the analysis works, not findings about real departments.
   - Migration `0008` adds `resolved`/`reopened` to the status enum. PostgreSQL cannot drop enum values, so the downgrade maps those tickets back to `overridden` and leaves the values in the type.

12. **Sahayak 24×7 voice agent (added 2026-12-08):**
   - Web-only: speech recognition and synthesis run in the browser (best in Edge and Chrome; Firefox has no recognition, so the citizen types). Recognition sends audio to Microsoft or Google; there is no 1076 phone-line (IVR) bridge yet, so feature-phone callers cannot reach it.
   - Half-duplex: the agent listens after it finishes speaking; tapping the mic interrupts it. No streaming speech, so each turn takes about 1–3 s with Groq.
   - Like `/track`, anyone with the ticket number can open a call and ask questions. Adding details needs a verified number when `CITIZEN_OTP_REQUIRED=true` (item 15).
   - The offline engine uses keyword intents in Hindi, Hinglish and English; unusual phrasing gets the status overview. The department guidance in `config/sahayak/guidance.yaml` was written by us and must be approved by each department.
   - English answers to "what next" in offline mode are a generic sentence (the guidance file is in Hindi); with an LLM the guidance is translated in the reply.

15. **WhatsApp, phone line and OTP (added 2026-12-08, free demo setup):**
   - Ownership: the first verified number owns a complaint; a number typed in at filing (web or CSC, with consent, encrypted) holds the claim until then. Complaints filed with no number can still be claimed by whoever verifies first with the ticket number.
   - Meta's test number reaches at most 5 pre-registered recipients, its temporary token lasts 24 hours, and free-form messages (including codes) only arrive within 24 hours of the citizen's last message. Without an approved authentication template the citizen must message the number first, or send `CODE` on WhatsApp.
   - Voice notes on WhatsApp are not transcribed yet (the citizen is asked to type or call). Replies are text only, with no buttons.
   - The Twilio trial number is a US number: dialling it from India is an international call, so the demo uses "call me" (Twilio calls a verified number). Trial calls play Twilio's notice first. Hindi speech recognition and the voice come from Twilio and Amazon Polly, not Bhashini.
   - Conversation state (WhatsApp sessions, call history, webhook de-duplication, developer outbox) is kept in memory and lost on restart; with several API workers it should move to Redis or the database.
   - `CONTACT_ENCRYPTION_KEY` defaults to a development key in `.sanket/contact.key`. Losing or changing it makes stored numbers unreadable: no updates can be sent to them, but they can verify again.
   - The demo outbox and simulator (`DEMO_OUTBOX=true`) show masked numbers and message text, including codes. They must be off in any deployment with real citizens (`APP_ENV=demo` allows them for synthetic-data demos only).
   - One-time codes can go by SMS (added 2026-12-08): on request, when WhatsApp is not configured, or when the WhatsApp send fails. This needs a DLT-registered OTP template (`SMS_TEMPLATE_OTP`) and a sender ID; until those are approved SMS codes appear only in the demo outbox. Codes are not yet offered as a voice call for people who cannot read SMS.

16. **Filing by phone/WhatsApp and the loop watchdog (added 2026-12-08):**
   - Phone registration relies on Twilio's hi-IN speech recognition. It is untested on real Awadhi/Bhojpuri calls; the read-back and keypad confirmation guard against bad transcripts, and a complaint with no keypad confirmation is filed but flagged for the officer.
   - A caller-ID match verifies a number typed in at filing. Caller ID can be spoofed; production should add an OTP or a callback for actions beyond confirming a fix.
   - Escalation levels (L2 district nodal officer, L3 DM's office, L4 state monitoring cell) are labels in the audit trail and messages. There is no officer hierarchy or real assignment behind them yet; IGRS integration would map them to its levels.
   - The watchdog runs on demand unless `LOOP_SWEEP_INTERVAL_MINUTES` is set; with several API workers only one should run it. Reminder calls need Twilio; without it they appear in the developer outbox. Phone, CSC and web filers also get SMS (DLT templates via MSG91); without MSG91 keys the SMS appear in the developer outbox only (see item 17).
   - `simulate_days` (demo mode only) pretends time has passed for the sweep and the loop-health view; audit entries still carry the real time.
   - In demo mode the browser phone simulator (`X-Sanket-Simulator: 1`) skips the Twilio signature check, like the WhatsApp simulator. Keep `DEMO_OUTBOX=false` in any shared deployment.

17. **India stack and the Colab AI server (added 2026-12-08, see `docs/INDIA_STACK.md`):**
   - Bhashini, Sarvam and MSG91 are tested only with mocked HTTP; no live keys were available. The Bhashini pipeline ID is MeitY's public one and may need changing. SMS will not be delivered until the sender header and the three templates are DLT-registered.
   - Officer translation and Indian-language speech-to-text need a Bhashini or Sarvam key; without one the translate button says it is not set up, and speech uses Whisper.
   - DPDP: notice, consent version, withdrawal, erasure and retention are implemented. Not done: a Data Protection Impact Assessment, processor agreements, a breach-notification runbook. Groq processes redacted text in the United States.
   - The Colab AI server (CPU) serves BGE-M3 embeddings for duplicate matching (~7 s per call; tunnel URL changes on every restart; on failure SANKET uses its offline embedder and never mixes the two models' vectors). Its chat model returned unusable output and its speech-to-text and TTS returned HTTP 500 on 8 Dec 2026, so Groq stays the chat, speech and vision provider.
   - With hosted BGE-M3, the 0.78 duplicate threshold was checked on a handful of examples only (same complaint across scripts 0.71–0.81). Some cross-script duplicates will not merge; re-tune on real data.

13. **Running on a free LLM tier (added 2026-12-08, measured with Groq):**
   - Limits seen on the demo key: 8,000 tokens/minute and 1,000 requests/day for `openai/gpt-oss-120b` (the 20b model has its own 8,000 tokens/minute). One classification is about 1,500 tokens, one Sahayak turn about 1,000.
   - Under bursts, complaints are decided by the offline Sentinel after one short retry (audited; the scorecard's engine mix shows it), Sahayak answers from `gpt-oss-20b` or templates, and the briefing shows its verified template. Nothing hangs, but fewer decisions use the LLM.
   - The `/eval` button measures the offline engine. A full LLM evaluation (150 calls) needs a paid tier or `python -m scripts.run_eval --engine llm --limit 30` (about 6 minutes on the free tier).
   - Sahayak replies on `gpt-oss-120b` with `reasoning_effort=low`: about 1–3 s. The model sometimes mixes Roman and Devanagari script, or answers an English question in Hindi late in a Hindi-heavy call; a per-turn language reminder reduces this.
   - Backend tests write to the development database (as before): re-seed after `pytest` before a demo.

14. **Local PostgreSQL on Windows (added 2026-12-08):**
   - When the terminal that started the bundled PostgreSQL was killed, new server processes failed with `0xC0000142` and PostgreSQL shut down (data intact; normal crash recovery on restart). `npm start` now starts PostgreSQL detached in its own hidden console, and restarts it if the port is open but `pg_isready` gets no answer.

11. **Development machine set-up (Windows 11, 7 Dec 2026):**
   - Docker Desktop could not start (WSL had no distribution; fixing it needs admin rights and a reboot), so Redis is absent (item 1) and PostgreSQL ran from the `pgserver` pip package's bundled binaries (with pgvector) on port 5433. `pgserver` is not in `requirements.txt`; install it into the venv and put `.venv/Lib/site-packages/pgserver/pginstall/bin` on `PATH` so `scripts/run.mjs` finds `pg_ctl`.
   - Windows Smart App Control blocks unsigned native files. Workarounds used: SQLAlchemy installed without its C extension (`DISABLE_SQLALCHEMY_CEXT=1 pip install --no-binary sqlalchemy …`); psycopg's pure-Python mode with pgserver's `libpq` on `PATH`; and `run.mjs` now runs `python -m alembic|pytest|uvicorn` instead of the venv's `.exe` launchers. On Linux, macOS or a machine without Smart App Control none of this is needed.

18. **Deployment and officer access (added 2026-12-08, see `docs/DEPLOYMENT.md`):**
   - Named officer keys (`OFFICER_ACCESS_KEYS="name:key, ..."`) now verify the acting officer (`GET /ops/whoami`, audited under that name on overrides and resolutions), while the shared fallback `OFFICER_ACCESS_KEY` still relies on an unverified typed `officer_id`. There are still no per-department roles/permissions or NIC SSO integration.
   - The key is kept in the officer's browser storage (`Sign out` clears it); anyone using that browser profile has officer access until they sign out.
   - Public routes (`POST /grievances/*`, `/triage/preview`, `/track/*`, `/sahayak/*`) are rate-limited per client IP and route group inside the API (`backend/app/core/rate_limit.py`, on by default in `production` and `demo`) behind nginx `limit_req` (20 req/s, burst 60). Rate-limit counters are in-memory in the single API worker (and generous so carrier-NAT mobile users and CSC operators are not blocked).
   - The Docker images and the production compose file are built and smoke-tested in CI; they could not be run on the Windows development machine (no Docker).
   - The API runs one worker (the loop watchdog and Sentinel model live in-process); scaling out needs the watchdog moved to a single scheduler.
   - The 14-step journey tracker (officer view) shows field steps (site visit, repair approval, crew) that SANKET does not record: they stay "upcoming" until the department reports the work done.

19. **Citizen front end (added 2026-12-08):**
   - Citizen pages are Hindi-first with English alongside; there is no language switcher or full Urdu (right-to-left) interface yet, and officer pages are English.
   - QR poster links (`/intake?source=qr&...`) and installed-app launches (`source=pwa`) record `filing_source` in the audit trail on submission and aggregate under `by_source` on `/loops`. Scans that do not submit a complaint are not tracked to avoid extra telemetry.
   - The offline page tells people to call 1076; complaints typed while offline are not queued for sending later.
   - "Add to home screen" depends on the browser: Android Chrome and desktop Edge/Chrome show the prompt; on iPhone the citizen uses Share → Add to Home Screen.

