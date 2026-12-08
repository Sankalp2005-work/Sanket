# SANKET — Phase 0 Inspection & Planning Report

**Phase:** Phase 0 — Repository Inspection & Project Planning  
**Date:** 2026-12-05  
**Status:** Complete — **Awaiting Human Decision on Database/Queue Stack before Phase 1**

---

## 1. Workspace Contents Found & Reusability Assessment

Inspected root directory `c:/Users/sankalp/Desktop/iiit`:

| Existing File | Size | Reusability Decision |
| :--- | :--- | :--- |
| `01_one_pager.md` | 8,592 B | **Keep (Docs):** Submission one-pager; reference for scope & metrics. |
| `02_architecture.md` | 19,122 B | **Keep (Docs):** Architecture & `GrievanceObject` / YAML adapter reference. |
| `03_eval_plan.md` | 8,311 B | **Keep (Docs):** 150-case gold eval spec & metric formulas. |
| `04_mockups.md` | 7,973 B | **Keep (Docs):** UI/UX design spec for Phase 2 & 8. |
| `05_data_sources.md` | 7,173 B | **Keep (Docs):** Data transparency ledger. |
| `06_responsible_ai.md` | 9,502 B | **Keep (Docs):** Responsible AI & security checklist. |
| `07_team.md` | 6,324 B | **Keep (Docs):** Team profile & 24h execution plan. |
| `README.md` | 2,932 B | **Keep (Docs):** Submission docs index. |
| `SANKET_MASTER_IMPLEMENTATION_PLAYBOOK.md` | 182,848 B | **Keep (Master Plan):** 20-phase implementation playbook. |

- **Application Code / Manifests / DBs Found:** None (`package.json`, `pyproject.toml`, `requirements.txt`, `.env`, `/frontend`, `/backend` do not exist yet).
- **Files Deleted or Overwritten:** None.

---

## 2. Technology & Runtime Verification

| Technology (Part A6) | Status | Verified Details / Exact Error | Proposed Fallback (if Failed) |
| :--- | :--- | :--- | :--- |
| **Node.js 20+ / npm / pnpm** | **PASS** | `node v22.17.0`, `npm 11.5.1`, `pnpm` installed (`C:\Users\sankalp\AppData\Roaming\npm\pnpm.ps1`). | N/A |
| **Python 3.11+ / pip** | **PASS** | `Python 3.11.7`, `pip 23.2.1` installed. | N/A |
| **PostgreSQL 15+ & `pgvector`** | **FAIL (Local)** | `psql` / `pg_ctl` not found in PATH; `C:\Program Files\PostgreSQL` does not exist. `docker.exe` exists (`DockerDesktop`) but daemon is not running (`open //./pipe/docker_engine: The system cannot find the file specified` + sandbox `Access is denied` on `.docker/config.json`). | **Option A (Recommended if no Docker/Cloud):** SQLite + SQLAlchemy for relational data + in-process `numpy`/FAISS cosine-similarity index for `BGE-M3` embeddings.<br>**Option B:** Start Docker Desktop (`pgvector/pgvector:pg16`) or provide a hosted PostgreSQL+pgvector `DATABASE_URL` (e.g., Neon/Supabase). |
| **Redis 7+** | **FAIL (Local)** | `redis-server` / `redis-cli` not found in PATH; `C:\Program Files\Redis` does not exist; Docker daemon not running. | **Option A:** Python `asyncio.Queue` / FastAPI `BackgroundTasks` + SQLite-backed job table for the local MVP.<br>**Option B:** Start Docker Desktop (`redis:7-alpine`) or provide a hosted `REDIS_URL` (e.g., Upstash). |

> **Flagged Deviation:** Adopting SQLite + in-process vector similarity + `asyncio.Queue` would deviate from Part A's `PostgreSQL + pgvector + Redis` stack and requires explicit human approval before Phase 1/3 begins.

---

## 3. Proposed Top-Level Folder Structure (Not Yet Created)

No code folders were created in Phase 0. Proposed layout for Phase 1+:

```text
/frontend                   # Next.js (TypeScript) App Router + Tailwind + Leaflet + Recharts
/backend                    # FastAPI application
  /app
    /api                    # Route handlers (intake, grievances, dedup, analytics, eval, admin)
    /services               # Modular services (pii_redactor, asr, vision, canonicaliser, dedup, urgency, router)
    /models                 # Pydantic schemas (GrievanceObject) & SQLAlchemy ORM models
    /core                   # Config, DB session, queue client, Langfuse setup
  /migrations               # Incremental DB migrations (Alembic)
/config                     # Zero-code YAML domain adapters (up_1076.yaml, up_tourism.yaml) + LGD reference data
/eval                       # 150-case gold_eval_150.jsonl + pytest eval harness
/scripts                    # One-command demo seed script (seed_demo.py)
```

---

## 4. Environment Variables Status (Names Only)

Checked in current shell environment:
- **Present:** None
- **Missing:** `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `GROQ_API_KEY`, `HF_TOKEN`, `HUGGINGFACE_API_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`, `DATABASE_URL`, `REDIS_URL`

*(All required keys will be placed in server-side `.env` files in Phase 1 and git-ignored.)*

---

## 5. Environment Risk List & Fallbacks

| Risk | Impact | Concrete Fallback |
| :--- | :--- | :--- |
| **No running PostgreSQL+pgvector / Redis** | Blocks Phase 1 `/health` DB/Redis checks and Phase 3 schema | Use SQLite + `numpy`/FAISS vector store + `asyncio.Queue` (if approved), OR start Docker Desktop / connect hosted Postgres+Redis URLs |
| **No API keys set in environment yet** | Blocks live LLM, ASR, Vision, and Langfuse calls in Phases 6, 12, 13, 16 | Populate `.env` with chosen provider keys before Phase 6; maintain deterministic mock/cached fixtures for offline demo resilience |
| **No local GPU verified** | Local `Whisper large-v3`, `Qwen2.5-VL`, and `BGE-M3` could be slow on CPU | Use hosted APIs for ASR/Vision/LLM; run `BGE-M3` (or lightweight multilingual embedding fallback) on CPU for ~1,500 demo records |
| **Sandbox network restrictions** | External API calls or `npm`/`pip` installs inside sandbox may be blocked | Run package installs (`pnpm`/`pip`) with appropriate approval/bypass as needed; verify API connectivity outside sandbox before Phase 6 |

---

## 6. Phase 0 Confirmation & Next Gate

- **Explicit Confirmation:** Zero application code, API routes, database schemas, or UI components were written in Phase 0.
- **Readiness for Phase 1:** **Requires Human Decision First** on whether to:
  1. **Approve the local fallback stack** (SQLite + in-process `numpy`/FAISS vector search + FastAPI `asyncio.Queue`), **OR**
  2. **Start Docker Desktop / provide hosted `DATABASE_URL` (PostgreSQL+pgvector) and `REDIS_URL`** so Phase 1 can use the exact Part A stack.
