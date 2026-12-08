# SANKET — Project Understanding & Phase Implementation Log

**Project:** SANKET (*Structured AI for Natural-language Knowledge Extraction & Triage*)  
**Tagline:** *"Har complaint ek signal hai — SANKET usse samajhta hai."*  
**Event:** AI Kaushal Hackathon 2026 (InMobi + Government of Uttar Pradesh)  
**Target Domain:** CM Helpline 1076 / Jansunwai UP (with zero-code YAML domain switch to UP Tourism)  
**Last Updated:** 2026-12-05  

---

## 1. Final Build Status (Phases 0–19 Complete)

All **20 phases (Phase 0 through Phase 19)** of `SANKET_MASTER_IMPLEMENTATION_PLAYBOOK.md` are now implemented and verified against a local PostgreSQL 16 + `pgvector` instance (`127.0.0.1:5433/sanket_db`), `backend/.venv`, and `frontend` Next.js production build.

- **Backend Tests (`pytest -v`):** `50 passed` across 15 test suites (`test_health`, `test_models`, `test_audit_log_guard`, `test_intake_text`, `test_pii_redactor`, `test_canonicaliser`, `test_urgency_model`, `test_router`, `test_grievance_list`, `test_override`, `test_deduplicator`, `test_analytics`, `test_briefing_generator`, `test_voice_intake`, `test_image_intake`, `test_domain_adapter`, `test_baseline_router`, `test_eval_harness`, `test_tracing`, `test_cost_meter`, `test_responsible_ai_validation`, `test_integration_e2e`).
- **Frontend Verification:** `npm run typecheck` (`tsc --noEmit`) and `npm run build` (`next build`) pass cleanly across all 10 routes (`/`, `/intake`, `/dashboard`, `/dashboard/[id]`, `/heatmap`, `/briefing`, `/eval`, `/admin/domain`).
- **One-Command Demo Seed (`python -m scripts.seed_demo`):** Idempotently resets and seeds `1,500` grievances, a `47`-complaint Ward 12 broken handpump duplicate cluster, 48-hour Lucknow spikes, `150` stratified gold cases, `jansunwai_1076` (active) + `up_tourism` (inactive) domain configs, and rolling telemetry traces.
- **Backup & Restore:** Verified via `pg_dump -Fc` (`129,727` bytes) and clean-DB `pg_restore --no-owner` preserving all 9 FK constraints on `grievances` (`50/50` pytest pass afterwards).

---

## 2. Master Phase Tracker (Phases 0–19)

| Phase | Name | Status | Key Deliverables |
|---|---|---|---|
| **0** | Repository Inspection & Project Planning | **DONE** (`c2def4d`) | `PHASE_0_INSPECTION_REPORT.md`, stack/risk assessment, folder plan. |
| **1** | Project Foundation | **DONE** (`c2def4d`) | `docker-compose.yml`, `backend/app/main.py`, `core/{config,db,redis_client}.py`, `api/health.py`, `frontend/src/lib/api.ts`, `.env.example`, `README.md`. |
| **2** | UI Foundation & Design System | **DONE** (`4be7e8c`) | `frontend/src/styles/tokens.css`, `COMPONENTS.md`, `AppShell`, `Button`, `ConfidenceBar`, `UrgencyBadge`, `StatusChip`, `LoadingSkeleton`, `ErrorBanner`, `EmptyState`, `DataTable`. |
| **3** | Database & Data Models | **DONE** (`673386f`) | Alembic `0001_phase3_core_schema.py`, SQLAlchemy models, ORM + PG trigger `audit_log` guard, `seed_db.py`, `test_models.py`, `test_audit_log_guard.py`. |
| **4** | Core Grievance Intake (Text) | **DONE** (`89adb03`) | `POST /grievances/text`, `GET /grievances/{id}`, `ticket_id.py`, `frontend/src/app/intake/page.tsx`, `test_intake_text.py`. |
| **5** | PII Redaction | **DONE** (`75f284d`) | `pii_redactor.py` (deterministic regex + Indian name gazetteer), synchronous pre-storage wiring, `test_pii_redactor.py`. |
| **6** | AI Canonicalisation & Extraction | **DONE** (`5ec9308`) | `grievance_object.py`, `llm_client.py`, `canonicaliser.py` (taxonomy-grounded prompt, 1 retry, abstention fallback), `test_canonicaliser.py`. |
| **7** | Urgency, SLA & Routing Engine | **DONE** (`f16ec34`) | `urgency_model.py`, `router.py`, `routing_config.yaml`, `test_router.py`, `test_urgency_model.py`. |
| **8** | Officer Dashboard | **DONE** | `GET /grievances`, `GET /grievances/meta/filters`, `PATCH /grievances/{id}/override`, `GET /grievances/{id}/audit`, `GrievanceQueueRow`, `OverrideModal`, `AuditTimeline`, `/dashboard`, `/dashboard/[id]`, `test_grievance_list.py`, `test_override.py`. |
| **9** | Duplicate Detection | **DONE** | Alembic `0002_phase9_dedup_vectors.py`, `embedder.py`, `deduplicator.py` (`pgvector` + `sklearn.cluster.HDBSCAN`), `api/dedup.py` (`GET /clusters`, `GET /clusters/{id}`), `seed_duplicate_demo.py`, `test_deduplicator.py`, duplicate badges in `/dashboard`. |
| **10** | District Analytics & Heatmap | **DONE** | `backend/assets/up_districts.geojson`, `spike_detector.py`, `analytics_service.py`, `api/analytics.py` (`/districts/heatmap`, `/analytics/{trends,backlog,spikes}`), `DistrictMap.tsx` (offline Leaflet), `BacklogChart.tsx` (Recharts), `SpikeAlert.tsx`, `/heatmap`, `test_analytics.py`. |
| **11** | Hindi Daily Briefing | **DONE** | `briefing_generator.py` (grounded in Phase 10 metrics, hallucination validation + Hindi template fallback), `GET /analytics/briefing`, `HindiBriefingPanel.tsx`, `/briefing` + `/heatmap`, `test_briefing_generator.py`. |
| **12** | Voice Intake | **DONE** | Alembic `0003_phase12_voice_fields.py`, `dialect_normaliser.py`, `asr.py` (Whisper large-v3 + IndicConformer fallback), `POST /grievances/voice`, ASR confidence routing propagation, `VoiceRecorder.tsx` on `/intake`, `test_voice_intake.py`. |
| **13** | Image Intake | **DONE** | Alembic `0004_phase13_image_fields.py`, `vision_tagger.py` (Pillow EXIF strip + Qwen2.5-VL civic-only prompt), `POST /grievances/photo`, canonicaliser tag fusion & tag-confidence propagation, `PhotoUpload.tsx` on `/intake`, `test_image_intake.py`. |
| **14** | Zero-Code Domain Adapter | **DONE** | Alembic `0005_phase14_domain_configs.py`, `config/domains/{jansunwai_1076,up_tourism}.yaml`, `domain_loader.py`, `api/admin.py`, live per-request taxonomy/threshold/urgency loading, `/admin/domain` UI + live `AppShell` pill, `test_domain_adapter.py`. |
| **15** | Evaluation Harness | **DONE** | Alembic `0006_phase15_16_eval_and_traces.py`, `eval/build_gold_set.py`, `eval/gold_set.jsonl` (`150` synthetic stratified cases), `baseline_router.py`, `eval_harness.py`, `api/eval.py` (`GET /eval/scorecard`, `POST /eval/run`), `/eval` UI, `test_baseline_router.py`, `test_eval_harness.py`. |
| **16** | Observability & Cost Monitoring | **DONE** | `core/tracing.py` (fail-safe Langfuse + `ai_call_traces`), all 5 AI call sites instrumented, `cost_meter.py`, `GET /analytics/{cost-meter,system-health}`, `CostMeterWidget.tsx`, `test_tracing.py`, `test_cost_meter.py`. |
| **17** | Responsible AI & Security Validation | **DONE** | Surfaced `transcription_confidence` & `tag_confidence` in `/dashboard` & `/dashboard/[id]`, `test_responsible_ai_validation.py`, `docs/RESPONSIBLE_AI_SECURITY_VALIDATION.md`. |
| **18** | Integration Testing & Demo Prep | **DONE** | `backend/scripts/seed_demo.py`, `backend/tests/test_integration_e2e.py`, `docs/DEMO_RUN_SHEET.md`. |
| **19** | Deployment & Production Readiness | **DONE** | `docs/BACKUP_RESTORE.md`, `docs/PRODUCTION_READINESS.md`, `docs/KNOWN_LIMITATIONS.md`, verified `pg_dump`/`psql` & `/health`. |

---

## 3. Environment & Honest Gaps Summary

- **Database:** Local PostgreSQL 16 + `pgvector 0.8.6` running on `127.0.0.1:5433/sanket_db` (`healthy`).
- **Redis:** Not installed natively on this Windows host (`docker` absent from `PATH`); `/health` reports `components.redis.status = "unhealthy"` while `api` and `database` are `healthy` (see `docs/KNOWN_LIMITATIONS.md`).
- **External API Keys:** `.env` holds placeholder provider keys (`LLM_API_KEY`, `ASR_API_KEY`, `VISION_API_KEY`, `LANGFUSE_*`). Populate real keys in `backend/.env` before live external AI calls during judging.
- **LGD & Gold Set:** `seed_db.py` marks `PLACEHOLDER_LGD_*` codes and `eval/gold_set.jsonl` marks `is_synthetic: true` (`synthetic_stratified_150`).
