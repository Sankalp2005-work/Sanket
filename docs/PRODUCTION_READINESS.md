# SANKET — Production Readiness Assessment (Phase 19)

> **Update 8 Dec 2026:** this assessment predates the deployment work. For how to deploy now (containers, production start-up check, officer access key, CI smoke test) see [`DEPLOYMENT.md`](DEPLOYMENT.md); for what is still missing see [`KNOWN_LIMITATIONS.md`](KNOWN_LIMITATIONS.md) item 18. Rows below about 5 districts, IVR and authentication are out of date: all 75 districts are loaded, the IVR phone line exists, and officer routes are behind an access key.

**Confirmed Judging-Day Format:** Local full-stack demo (React + Vite on `http://localhost:3000` + `FastAPI` on `http://localhost:8001` + `PostgreSQL 16 + pgvector` on `127.0.0.1:5433`). CORS is explicitly scoped to `FRONTEND_ORIGIN=http://localhost:3000` (no wildcard `*`).

---

## MVP Feature Status Matrix (Part A3 Traceability)

| Feature | Status in Current Build | Production / Department Partnership Requirement |
|---|---|---|
| Hindi/English/Urdu Text Intake (`POST /grievances/text`) | **Deploy-Ready (MVP)** | Rate limiting & WAF rules at NIC edge |
| Pre-LLM Deterministic PII Redaction (`pii_redactor.py`) | **Deploy-Ready (MVP)** | CERT-In security audit + optional Indic NER upgrade |
| Taxonomy-Grounded `GrievanceObject` Canonicalisation | **Deploy-Ready (MVP)** | Provision production `LLM_API_KEY` & SLA budget |
| Confidence-Gated Abstention & Written Reasons | **Deploy-Ready (MVP)** | Calibrate threshold $\tau$ on historical 1076 logs |
| Officer Dashboard, Mandatory Override, Immutable `audit_log` | **Deploy-Ready (MVP)** | Integrate NIC SSO / RBAC & `REVOKE UPDATE, DELETE` DB role |
| Duplicate Detection (`pgvector` + BGE-M3 + HDBSCAN) | **Deploy-Ready (MVP w/ local fallback)** | Host `BAAI/bge-m3` inference GPU + HNSW index partitioning |
| District Heatmap (Offline GeoJSON), Trends, Backlog, Spikes | **Deploy-Ready (5 districts)** | Load all 75 UP districts & 826 blocks GeoJSON |
| Hindi Daily Briefing (*Dainik Samiksha*) | **Deploy-Ready (LLM + template fallback)** | Department-head distribution channel (email/portal) |
| Voice Intake (`POST /grievances/voice`) | **Demo-Ready (needs `ASR_API_KEY`)** | Telephony IVR SIP bridge + IndicConformer GPU cluster |
| Image Intake (`POST /grievances/photo`) | **Demo-Ready (needs `VISION_API_KEY`)** | Face/plate blur pre-processor if policy requires visual PII masking |
| Zero-Code YAML Domain Adapter (`1076` ↔ `up_tourism`) | **Deploy-Ready (zero restart)** | Admin authentication & role guard before `/admin/domain` |
| Evaluation Harness & Scorecard (`/eval`) | **Deploy-Ready (harness)** | Replace synthetic gold set with human-annotated 1076 tickets |
| Langfuse Observability & Live Cost Meter | **Deploy-Ready (fail-safe)** | Populate `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` |

---

## Explicitly Out of Scope (Not Built for 24h MVP)
1. **Real 1076 / Jansunwai Write-Back API:** Requires official UP IT & Electronics Department API credentials.
2. **75-District / 826-Block Rollout:** Architecture supports it via YAML/DB config; demo is scoped to 5 districts.
3. **Live IVR Telephony Integration:** Voice intake accepts browser mic & audio uploads rather than PSTN SIP trunks.
4. **Multi-Tenant Authentication / RBAC:** Officer override uses an MVP `officer_id` field; NIC SSO is required for production.
5. **Custom Fine-Tuned Models & Mobile App:** Intentionally deferred in favor of prompt-grounded + YAML-configurable models.
