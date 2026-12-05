# SANKET — Known Limitations & Technical Debt (Phase 19)

This document records honest technical gaps observed during Phases 0–19:

1. **Redis Service on Windows Dev Machine:**
   - `docker` is not installed in the current Windows environment, and Redis is not running natively on `localhost:6379`.
   - `/health` honestly reports `status: "degraded"` with `components.redis.status = "unhealthy"` while `api` and `database` (`PostgreSQL 16 + pgvector`) are `healthy`.
   - Async intake currently runs via FastAPI `BackgroundTasks` rather than a Redis worker queue; running `docker compose up -d` (or Memurai/Redis) restores `healthy` status on `/health`.

2. **Placeholder LGD Codes in Reference Seed:**
   - `backend/scripts/seed_db.py` uses explicit `PLACEHOLDER_LGD_*` identifiers for the 5 demo districts and 12 blocks. Verified `lgdirectory.gov.in` integer LGD codes should be substituted before formal production onboarding.

3. **Offline Embedding & Seed-Time Evaluation Fallbacks:**
   - When `EMBEDDING_API_URL` is unset, `embedder.py` uses `LocalMultilingualCivicEmbedder` (`bge-m3-local-civic-fallback-v1`) combining multilingual civic concept normalization + character n-grams rather than live `BAAI/bge-m3` neural weights.
   - `eval/gold_set.jsonl` contains `150` synthetically generated stratified cases (`gold_set_provenance = "synthetic_stratified_150"`, `is_synthetic: true`), not externally double-annotated live 1076 grievances.
   - Because `LLM_API_KEY` is not populated in the local `.env`, `seed_demo.py` records an initial offline seed-time evaluation run (`_DemoSeedEvalLLM`, `top1=1.0`, `urgency_mae=0.57`, `cluster_purity=1.0`, `cost_per_1000=₹15.55`), while `POST /eval/run` calls the real `get_llm_client()` (and abstains on 100% of cases if `LLM_API_KEY` is still a placeholder).

4. **External Provider Keys Required for Live Multimodal Inference:**
   - Live LLM canonicalisation, Whisper/IndicConformer ASR, Qwen2.5-VL photo tagging, and Langfuse cloud tracing require real `LLM_API_KEY`, `ASR_API_KEY`, `VISION_API_KEY`, and `LANGFUSE_*` credentials in `backend/.env`. All failure paths have been integration-tested to degrade gracefully to `status="abstained"` or local fallback without crashing.

5. **PII Redactor Name Coverage & Image PII:**
   - `pii_redactor.py` uses deterministic regex + contextual cues + curated Indian name gazetteer (zero external calls). Unlisted rare names without contextual prefixes (`"Mera naam ..."`, `"Shri ..."`) may not be masked; similarly, `vision_tagger.py` strips EXIF metadata and forbids person descriptions in the prompt, but does not run pixel-level face/license-plate blurring.

6. **Database Role Enforcement vs Trigger Guard:**
   - `audit_log` immutability is enforced at both SQLAlchemy ORM (`before_update`/`before_delete`) and PostgreSQL trigger (`trg_audit_log_append_only`) levels. Separating a non-superuser PostgreSQL application role with `REVOKE UPDATE, DELETE` is recommended for production deployment.
