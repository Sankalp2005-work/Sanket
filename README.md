<div align="center"> <h1>🚦 SANKET</h1> <h3><em>Structured AI for Natural-language Knowledge Extraction &amp; Triage</em></h3> <p><strong>"Har complaint ek signal hai — SANKET usse samajhta hai."</strong></p> <p> <img alt="Hackathon" src="https://img.shields.io/badge/AI%20Kaushal%20Hackathon-2026-1f6feb?style=for-the-badge"> <img alt="Track" src="https://img.shields.io/badge/Track-Intake%2C%20Triage%20%26%20Routing-8957e5?style=for-the-badge"> <img alt="Status" src="https://img.shields.io/badge/Package-Ready%20to%20Submit-2da44e?style=for-the-badge"> </p> <p> <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white"> <img alt="Next.js" src="https://img.shields.io/badge/Next.js-000000?logo=nextdotjs&logoColor=white"> <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL%2016-4169E1?logo=postgresql&logoColor=white"> <img alt="pgvector" src="https://img.shields.io/badge/pgvector-336791"> <img alt="Redis" src="https://img.shields.io/badge/Redis%207-DC382D?logo=redis&logoColor=white"> <img alt="Python" src="https://img.shields.io/badge/Python%203.11+-3776AB?logo=python&logoColor=white"> <img alt="Node" src="https://img.shields.io/badge/Node.js%2020+-339933?logo=nodedotjs&logoColor=white"> </p> </div>
At a Glance
	
Hackathon	AI Kaushal Hackathon 2026 — InMobi + Government of Uttar Pradesh
Track	Universal Intake, Triage & Routing Engine (CM Office + IT & Electronics Department)
Venue	IIIT Lucknow
Dates	8–9 December 2026
Team	Adarsh & Sankalp Tewari — 4th-year CSE, Uttar Pradesh
Table of Contents
What is SANKET?
High-Level Flow
Submission Package
Responsible AI at a Glance
Quick Start
Verify the Setup
Packaging for Submission
Team
What is SANKET?

Citizen complaints reach the government through many doors — the 1076 helpline, Jansunwai, and more — in different formats, languages and dialects. Sorting them by hand is slow, and urgent cases can get buried.

SANKET is a universal intake, triage and routing engine. It takes a complaint in any supported form, converts it into one structured record, and routes it to the right department with an urgency score and a confidence level, with a human officer always in control.

Highlights

🎙️ Multimodal intake — text, voice and photo complaints in one interface.
🧩 Structured output — every complaint becomes a validated GrievanceObject.
🔌 Domain adapters — behaviour is configured through YAML (up_1076.yaml, up_tourism.yaml), so new departments plug in without code changes.
🔗 Duplicate clustering — related complaints are grouped under a master ticket using pgvector similarity.
🛡️ Human in the loop — the system abstains when unsure, and officers can override any decision.
High-Level Flow
Yes
No
Citizen complainttext · voice · photo
PII Redactor
Extraction intoGrievanceObject
Domain adapterYAML
Triage & routingdepartment · urgency
Abstention Gateconfident?
Officer dashboard
Human review
Human override
pgvectorduplicate clusters
Immutableaudit log

This is a simplified view. See 02_architecture.md for the full component breakdown, schemas and data-flow walkthroughs.

Submission Package

Eight Markdown files make up the complete submission.

#	File	What's inside
0	README.md	Index and overview of the package (this file) and local setup.
1	01_one_pager.md	Executive summary: the 1076 / Jansunwai problem, the multimodal solution, two key differentiators, baseline vs. SANKET metrics, 24-hour MVP scope, Responsible AI highlights and path to production.
2	02_architecture.md	Technical architecture: components, the full GrievanceObject Pydantic schema, PostgreSQL + pgvector and audit schema, the two domain adapters, 3 end-to-end data flows, 75-district scaling and cost projections.
3	03_eval_plan.md	Evaluation method: 150-case stratified gold dataset, metric formulas (Top-1/Top-3, Coverage@Precision, Urgency MAE, Cluster Purity, p95 latency, ₹ per 1,000 complaints), keyword-router baseline, pytest + Langfuse harness and projected results with stated assumptions.
4	04_mockups.md	UI/UX specs for 3 screens: Multimodal Intake, Officer Dashboard Queue (override and master-ticket badges), and District Heatmap + Hindi Daily Briefing + Eval Scorecard.
5	05_data_sources.md	Data transparency ledger for all 7 public, synthetic and team-created sources (CPGRAMS, Jansunwai, UP LGD, data.gov.in, synthetic dialect augmentation, team audio and photos) plus explicit exclusions.
6	06_responsible_ai.md	Risk inventory, 6 built and demo-verifiable safeguards, language and district equity monitoring, decision authority matrix and honest limitations.
7	07_team.md	Team profile, 24-hour execution plan with risk fallbacks and key advantages.
Responsible AI at a Glance

Six safeguards are built into the system and can be verified live in the demo. Details are in 06_responsible_ai.md.

Safeguard	Purpose
🔒 PII Redactor	Strips personal data before it reaches downstream models.
🤚 Abstention Gate	Declines to decide when confidence is low and hands off to a human.
📜 Immutable Audit Log	Records every decision so it can be reviewed later.
🧑‍⚖️ Human Override	Officers can change any routing or urgency decision.
🚫 No Auto-Closure	The system never closes a complaint on its own.
📊 Confidence Display	Shows the model's confidence next to every decision.
Quick Start
Prerequisites
Tool	Version	Used for
Node.js + npm (or pnpm)	20+	Next.js frontend
Python + pip	3.11+	FastAPI backend
Docker Desktop	latest	PostgreSQL 16 + pgvector, Redis 7
1. Start the infrastructure
powershell
docker compose up -d
2. Configure environment variables
powershell
copy backend\.env.example backend\.env
copy frontend\.env.example frontend\.env.local

[!WARNING] Never commit .env or .env.local files, and never place provider API keys in /frontend.

3. Run the backend (FastAPI · port 8001)
powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
4. Run the frontend (Next.js · port 3000)
powershell
cd frontend
npm install
npm run dev

Then open http://localhost:3000.

Verify the Setup

With PostgreSQL (pgvector enabled) and Redis running, GET http://localhost:8001/health should return:

<details> <summary><strong>Expected <code>/health</code> response</strong></summary>
json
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
</details>
Packaging for Submission

All 8 Markdown files are complete and ready to be archived into SANKET_submission.zip for the portal.

Team

Adarsh & Sankalp Tewari — 4th-year CSE students from Uttar Pradesh. The full profile and 24-hour execution plan are in 07_team.md.

<div align="center"> <br>

Built for the AI Kaushal Hackathon 2026 · IIIT Lucknow

</div>
