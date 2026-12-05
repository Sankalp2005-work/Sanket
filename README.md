# SANKET — Hackathon Submission Package

**Project Name:** SANKET (*Structured AI for Natural-language Knowledge Extraction & Triage*)  
**Tagline:** *"Har complaint ek signal hai — SANKET usse samajhta hai."*  
**Hackathon:** AI Kaushal Hackathon 2026 — InMobi + Government of Uttar Pradesh  
**Track:** Universal Intake, Triage & Routing Engine (CM Office + IT & Electronics Department)  
**Venue:** IIIT Lucknow | 8–9 December 2026  

---

## Package Contents (8 Files)

| File | Description |
| :--- | :--- |
| [README.md](file:///c:/Users/sankalp/Desktop/iiit/README.md) | Index and overview of the complete SANKET submission package. |
| [01_one_pager.md](file:///c:/Users/sankalp/Desktop/iiit/01_one_pager.md) | Executive one-pager covering the 1076/Jansunwai problem, multimodal solution, two key differentiators, Baseline vs. SANKET metrics, 24h MVP scope, Responsible AI highlights, and path to production. |
| [02_architecture.md](file:///c:/Users/sankalp/Desktop/iiit/02_architecture.md) | Detailed technical architecture: component breakdown, full `GrievanceObject` Pydantic schema, PostgreSQL + `pgvector` & audit schema, `up_1076.yaml` and `up_tourism.yaml` domain adapters, 3 end-to-end data flow walkthroughs, 75-district scaling, and cost projections. |
| [03_eval_plan.md](file:///c:/Users/sankalp/Desktop/iiit/03_eval_plan.md) | Evaluation methodology: 150-case stratified gold dataset design, formal metric formulas (Top-1/Top-3, Coverage@Precision, Urgency MAE, Cluster Purity, p95 Latency, ₹/1,000 cost), keyword router baseline, `pytest` + Langfuse harness, and projected results with stated assumptions. |
| [04_mockups.md](file:///c:/Users/sankalp/Desktop/iiit/04_mockups.md) | Detailed UI/UX specifications for the 3 core screens: Multimodal Intake Interface, Officer Dashboard Queue View (with override & master ticket badges), and District Heatmap + Hindi Daily Briefing + Eval Scorecard. |
| [05_data_sources.md](file:///c:/Users/sankalp/Desktop/iiit/05_data_sources.md) | Data transparency ledger documenting all 7 public, synthetic, and team-created data sources (CPGRAMS, Jansunwai, UP LGD, `data.gov.in`, synthetic dialect augmentation, team audio/photos) and explicit exclusions. |
| [06_responsible_ai.md](file:///c:/Users/sankalp/Desktop/iiit/06_responsible_ai.md) | Responsible AI implementation: risk inventory, 6 built & demo-verifiable safeguards (PII Redactor, Abstention Gate, Immutable Audit Log, Human Override, No Auto-Closure, Confidence Display), language/district equity monitoring, decision authority matrix, and honest limitations. |
| [07_team.md](file:///c:/Users/sankalp/Desktop/iiit/07_team.md) | Team profile (Adarsh & Sankalp Tewari — 4th-year CSE, UP), 24-hour execution plan with risk fallbacks, and key unfair advantages. |

---

## Packaging Note

All 8 Markdown files are complete and ready to be archived into `SANKET_submission.zip` for portal submission.

---

## Local Development Setup (Phase 1 Foundation)

### Prerequisites
- **Node.js 20+** and **npm** (or **pnpm**)
- **Python 3.11+** and **pip**
- **Docker Desktop** (for PostgreSQL 16 + `pgvector` and Redis 7)

### 1. Start Infrastructure (PostgreSQL + `pgvector` and Redis)
```powershell
docker compose up -d
```

### 2. Configure Environment Variables
Copy the example environment files and fill in any provider API keys needed for later phases:
```powershell
copy backend\.env.example backend\.env
copy frontend\.env.example frontend\.env.local
```
> **Security:** Never commit `.env` or `.env.local` files, and never place provider API keys in `/frontend`.

### 3. Install & Run Backend (FastAPI on port `8001`)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
```

### 4. Install & Run Frontend (Next.js on port `3000`)
```powershell
cd frontend
npm install
npm run dev
```

### 5. Expected `/health` Response
When PostgreSQL (`pgvector` enabled) and Redis are running, `GET http://localhost:8001/health` returns:
```json
{
  "status": "healthy",
  "service": "SANKET API",
  "version": "0.1.0",
  "components": {
    "api": { "status": "healthy", "detail": "FastAPI process running" },
    "database": { "status": "healthy", "detail": "PostgreSQL + pgvector reachable" },
    "redis": { "status": "healthy", "detail": "Redis PING succeeded" }
  }
}
```

