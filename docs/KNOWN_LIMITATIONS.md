# SANKET — Known Limitations & Technical Debt

Honest technical gaps, from Phases 0–19 and the enhancement rounds of 7 Dec 2026:

1. **Redis Service on Windows Dev Machine:**
   - `docker` is not installed in the current Windows environment, and Redis is not running natively on `localhost:6379`.
   - `/health` honestly reports `status: "degraded"` with `components.redis.status = "unhealthy"` while `api` and `database` (`PostgreSQL 16 + pgvector`) are `healthy`.
   - Async intake currently runs via FastAPI `BackgroundTasks` rather than a Redis worker queue; running `docker compose up -d` (or Memurai/Redis) restores `healthy` status on `/health`.

2. **Placeholder LGD Codes in Reference Seed:**
   - `backend/scripts/seed_db.py` uses explicit `PLACEHOLDER_LGD_*` identifiers for the 5 demo districts and 12 blocks. Verified `lgdirectory.gov.in` integer LGD codes should be substituted before formal production onboarding.

3. **Offline Embedding & Seed-Time Evaluation Fallbacks:**
   - When `EMBEDDING_API_URL` is unset, `embedder.py` uses `LocalMultilingualCivicEmbedder` (`bge-m3-local-civic-fallback-v1`) combining multilingual civic concept normalization + character n-grams rather than live `BAAI/bge-m3` neural weights.
   - `eval/gold_set.jsonl` contains `150` synthetically generated stratified cases (`gold_set_provenance = "synthetic_stratified_150"`, `is_synthetic: true`), not externally double-annotated live 1076 grievances.
   - The old hand-written seed evaluator (`_DemoSeedEvalLLM`) was removed. `seed_demo.py` now records a real offline run (Sentinel only, labelled as such). The gold set saturates (150/150) because it is built from 30 keyword-rich templates; the adversarial stress set (item 9) is the harder test. `POST /eval/run` uses the configured LLM plus dual-key, or the Sentinel fallback when no key is set.

4. **External Provider Keys Required for Live Multimodal Inference:**
   - Live LLM canonicalisation, Whisper/IndicConformer ASR, Qwen2.5-VL photo tagging, and Langfuse cloud tracing require real `LLM_API_KEY`, `ASR_API_KEY`, `VISION_API_KEY`, and `LANGFUSE_*` credentials in `backend/.env`. All failure paths have been integration-tested to degrade gracefully to `status="abstained"` or local fallback without crashing.

5. **PII Redactor Name Coverage & Image PII:**
   - `pii_redactor.py` uses deterministic regex + contextual cues + curated Indian name gazetteer (zero external calls). Unlisted rare names without contextual prefixes (`"Mera naam ..."`, `"Shri ..."`) may not be masked; similarly, `vision_tagger.py` strips EXIF metadata and forbids person descriptions in the prompt, but does not run pixel-level face/license-plate blurring.

6. **Database Role Enforcement vs Trigger Guard:**
   - `audit_log` immutability is enforced at both SQLAlchemy ORM (`before_update`/`before_delete`) and PostgreSQL trigger (`trg_audit_log_append_only`) levels. Separating a non-superuser PostgreSQL application role with `REVOKE UPDATE, DELETE` is recommended for production deployment.

7. **Offline Sentinel model and dual-key verification (added 2026-12-07):**
   - Sentinel is trained on team-written synthetic examples in `config/domains/*.yaml` (167 for `jansunwai_1076`, 120 for `up_tourism`; max word overlap with any gold case 0.30). It is a second key and an offline fallback, not a replacement for the LLM; its standalone accuracy and calibration are reported separately on `/eval`.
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
   - `eval/stress_set.jsonl` (52 cases) is team-written, so it reflects what we thought was hard. It was written after the training examples were frozen and is not used to tune them, but one case (STRESS-014) has 0.45 word overlap with a training example. Disclosed rather than reworded.
   - It measures Sentinel alone. With an LLM key, the dual-key result on it is not yet reported.

10. **Closing the loop (added 2026-12-07):**
   - The Resolution Integrity Check is rules plus Sentinel's topic check, not a learned model. A specific-sounding false reply passes; only the citizen's confirmation catches that. Its thresholds (pass score 60, copy-paste similarity 0.75) are set by judgement on synthetic replies.
   - `/track` feedback has **no OTP**: anyone with a ticket number can confirm or reopen. Ticket numbers are random 6-hex suffixes (16.7 million values), which slows guessing but does not authenticate. Production needs OTP to the registered mobile and rate limiting.
   - No automatic escalation yet on repeated reopening, and no SMS/IVR notice to the citizen; the 1076 feedback call remains the main channel.
   - Seeded resolutions and citizen outcomes are synthetic, generated with illustrative per-department rates. The disposal-quality panel shows how the analysis works, not findings about real departments.
   - Migration `0008` adds `resolved`/`reopened` to the status enum. PostgreSQL cannot drop enum values, so the downgrade maps those tickets back to `overridden` and leaves the values in the type.

11. **Development machine set-up (Windows 11, 7 Dec 2026):**
   - Docker Desktop could not start (WSL had no distribution; fixing it needs admin rights and a reboot), so Redis is absent (item 1) and PostgreSQL ran from the `pgserver` pip package's bundled binaries (with pgvector) on port 5433. `pgserver` is not in `requirements.txt`; install it into the venv and put `.venv/Lib/site-packages/pgserver/pginstall/bin` on `PATH` so `scripts/run.mjs` finds `pg_ctl`.
   - Windows Smart App Control blocks unsigned native files. Workarounds used: SQLAlchemy installed without its C extension (`DISABLE_SQLALCHEMY_CEXT=1 pip install --no-binary sqlalchemy …`); psycopg's pure-Python mode with pgserver's `libpq` on `PATH`; and `run.mjs` now runs `python -m alembic|pytest|uvicorn` instead of the venv's `.exe` launchers. On Linux, macOS or a machine without Smart App Control none of this is needed.
