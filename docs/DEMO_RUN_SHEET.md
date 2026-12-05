# SANKET — Judge Demo Run Sheet (Phase 18)

Cross-referenced to **Part C** of `SANKET_MASTER_IMPLEMENTATION_PLAYBOOK.md`.

## Pre-Demo Reset (One Command, ~3s)
```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.seed_demo
```
Expected summary: `{'grievances': 1500, 'ward12_cluster_members': 47, 'gold_cases': 150, 'eval_run_id': 1}`.

Start backend (`8001`) and frontend (`3000`):
```powershell
# Terminal 1 (backend)
cd backend; .\.venv\Scripts\uvicorn.exe app.main:app --port 8001

# Terminal 2 (frontend)
cd frontend; npm run dev
```

---

## Step-by-Step Run of Show (17 Steps)

| Step | Action | Live / Pre-seeded | Exact Input / Route | Expected Visible Output |
|---|---|---|---|---|
| 1 | Open **Intake** (`/intake`), Text tab | **LIVE** | `"CM sahib, ward 12 ka handpump 3 mahine se kharab hai, Lucknow"` | Ticket ID `SANKET-2026-...` issued immediately; `StatusChip` moves `Pending` → `Auto-Routed`. |
| 2 | Submit second text with synthetic PII | **LIVE** | `"Mera naam Ramesh Kumar, Aadhaar 4321 8765 1098, phone 9876501234, Chinhat Lucknow handpump kharab hai"` | Result card shows `[NAME_REDACTED]`, `[AADHAAR_REDACTED]`, `[PHONE_REDACTED]` before AI extraction. |
| 3 | Click **Refresh Triage Status (GET)** | **LIVE** | Same result card | Department = `UP Jal Nigam / Water Supply`, District = `Lucknow`, per-field confidence shown. |
| 4 | Point out Urgency & Reason | **LIVE** | Same result card / `/dashboard/[id]` | `U4 High`, `SLA: 2d`, written reason citing category, district, and confidence. |
| 5 | Submit vague input for Abstention | **LIVE** | `"Kuch samasya hai kripya dekhen."` | `StatusChip` = `Human Review` (`abstained`), reason names missing/low-confidence field. |
| 6 | Switch to **Officer Dashboard** (`/dashboard`) | **PRE-SEEDED + LIVE** | `/dashboard` (`Show Abstained First` ON) | Filterable 1,500-row queue; abstained tickets at top with `UrgencyBadge` & `ConfidenceBar`. |
| 7 | Inspect abstained ticket & apply Override | **LIVE** | Select abstained ticket → choose Dept + Reason `"Wrong Department"` + note → **Save Override** | Status becomes `Overridden`; `AuditTimeline` shows `created`, `pii_redacted`, `ai_canonicalised`/`abstained`, AND `overridden`. |
| 8 | Show Duplicate Cluster badge | **PRE-SEEDED** | Filter `JAL_NIGAM` + `Lucknow` or click `SANKET-2026-W12-001` | Amber pill `47 similar merged` (`Cluster #1`), or query `GET /clusters/1`. |
| 9 | Open **District Heatmap** (`/heatmap`) | **PRE-SEEDED** | `/heatmap` | Offline UP GeoJSON map shaded for 5 districts + Top-5 categories + Recharts department backlog. |
| 10 | Point to **Spike Alert** banner | **PRE-SEEDED** | Top of `/heatmap` | Red `Spike Alert Detected` banners for Lucknow (`Handpump Repair: 47` and `Waterlogging: 34`). |
| 11 | Show **Hindi Daily Briefing** | **PRE-SEEDED / LIVE** | Bottom of `/heatmap` or `/briefing` | 5-line Devanagari *Dainik Samiksha* + **Verify Source Facts** button showing exact underlying counts. |
| 12 | Return to `/intake` → **Voice Note (ASR)** | **LIVE** | Select `Awadhi`, record or upload `.wav`/`.ogg` sample clip | Stage tracker `Transcribing → Normalising → Redacting → Routing`; redacted transcript + ASR confidence shown. |
| 13 | Switch to **Civic Photo (Vision)** | **LIVE** | Upload civic `.jpg` + caption `"Ward 12 adhoora nirman"` | Evidence tags (`#...`) + `Vision Tag Confidence` displayed (or graceful abstention if `VISION_API_KEY` unset). |
| 14 | Open **Domain Adapter** (`/admin/domain`) | **LIVE** | Click **Activate Domain** on `up_tourism` → **Confirm & Switch Now** | Topbar pill updates from `Domain: jansunwai_1076` to `Domain: up_tourism` with zero restart; existing tickets untouched. |
| 15 | Submit UP Tourism complaint on `/intake` | **LIVE** | `"Varanasi ghat par tourist drinking water kiosk kharab hai."` | Routes against `up_tourism` (`TOURIST_FACILITIES`) without redeploy. *(Re-activate `jansunwai_1076` afterwards.)* |
| 16 | Open **Evaluation Scorecard** (`/eval`) | **PRE-SEEDED / LIVE** | `/eval` (optionally click **Re-run Evaluation**) | 7 metrics vs Keyword Baseline, `synthetic_stratified_150` provenance, language & district equity tables. |
| 17 | Point to **Live Cost Meter** | **LIVE** | Top of `/heatmap` and `/eval` | Shows `₹X / 1,000 complaints`, today's spend, processed/auto-routed/abstained counts, and p95 latency per call type. |
