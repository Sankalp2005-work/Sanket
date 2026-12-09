# Working agreement for coding agents (Claude Code + Codex)

Two agents work in **the same working copy** at the same time. Read this before editing, and
append to the log at the bottom when you finish a piece of work. Last update: 9 Dec 2026.

## Goal

SANKET working end to end on real phones, demoable, deployed on **Vercel (web) → Render (API)
→ Neon (PostgreSQL + pgvector)**. Branch: `feat/sentinel-dual-key-triage`.

## Who owns what

| Area | Owner | Files |
|---|---|---|
| Linked phone: SMS + missed call through an Android phone (httpSMS) | Claude Code | `backend/app/services/linked_phone.py`, `backend/app/api/linked_phone.py`, `backend/app/services/sms.py`, `backend/tests/test_linked_phone.py` |
| WhatsApp/SMS bot channel switch | Claude Code | `backend/app/services/whatsapp_bot.py` (`channel=` parameter) |
| Cloud deployment | Claude Code | `render.yaml`, `frontend/vercel.json`, `.github/workflows/keepalive.yml`, `docs/DEPLOY_CLOUD.md` |
| Phone research and plan | Claude Code | `docs/PHONE_SUBSTITUTES.md` |
| Demo chat page (WhatsApp / SMS / missed call) | Claude Code | `frontend/src/app/demo/whatsapp/page.tsx` |
| Citizen desk: home, my complaints, journey, saved tickets, install | Codex | `frontend/src/app/page.tsx`, `HomeWalkthroughs.tsx`, `ComplaintJourney.tsx`, `my-complaints/`, `desk-home.css`, `styles/citizen-*.css`, `content/citizen-features.ts`, `lib/saved-tickets.ts`, `SaveTicketButton.tsx` |
| Acknowledgement call after web filing | Codex | `backend/app/services/intake_callback.py`, migration `0010_intake_callback.py`, `IntakeCallbackNotice.tsx` |
| Android app (TWA) and its CI | Codex | `android/`, `.github/workflows/android.yml` |
| Walkthrough videos and subtitles | Codex | `frontend/public/videos/*`, `scripts/media/record_walkthroughs.py`, `frontend/src/content/videos.ts`, `VideoShowcase.*` |
| Still open (take it and write your name in the log first) | — | Hindi/English pass on `/heatmap`, `/eval`, `/about`, `/admin` and the Sentinel panel on the officer detail page; Telegram bot channel; MP4 copies of the videos for old iPhones |

## Shared files: edit carefully

`backend/app/core/config.py`, `backend/app/core/deploy_check.py`, `backend/app/main.py`,
`backend/app/api/channels.py`, `backend/app/api/voice.py`, `backend/app/services/messaging.py`,
`backend/app/services/registration.py`, `backend/tests/conftest.py`, `frontend/src/lib/api.ts`,
`frontend/src/App.tsx`, `frontend/src/components/AppShell.tsx`, `scripts/e2e/ui_check.py`,
`backend/.env.example`, `backend/.env.production.example`.

- Re-read the file right before editing; make small, additive edits; never rewrite a whole file.
- Never revert, reformat or "clean up" the other agent's changes. If something of theirs
  breaks a test, fix the smallest thing and note it in the log.

## Rules

1. **Commits:** stage your own files by explicit path (`git add <paths>`), never `git add -A`
   or `git commit -a`. A shared file you both touched may be committed by either agent once
   the full checks below pass. Message ends with the tool's co-author line.
2. **Checks before a commit:** `cd backend && .venv/Scripts/python -m pytest -q` and
   `cd frontend && npx tsc --noEmit`. UI changes: also `scripts/e2e/ui_check.py`
   (see `scripts/e2e/`). Report failures in the log instead of hiding them.
3. **Running servers:** Claude Code's dev stack uses API `127.0.0.1:8001` and web
   `localhost:3100`. Do not stop it; start yours on other ports (e.g. 8412 / 4412).
   `npm start -- --seed` and the backend tests write to the shared development database:
   say in the log when you re-seed.
4. **Secrets:** never print, copy or commit `backend/.env` values (Groq key, Colab key).
   New settings go in `config.py` plus both `.env.*.example` files with empty values.
5. **Do not touch:** `C:\senova`, `C:\GOals\content-command-center`, port 8312.
6. Citizen-facing text is Hindi first with English alongside (`t(hindi, english)`); no AI
   text in messages sent to citizens (fixed templates only).

## Log (append; newest last)

- **Claude Code, 9 Dec:** added the linked-phone channel. Citizens SMS a normal Indian SIM
  (httpSMS app) using the same commands as WhatsApp, or give it a missed call → callback with
  the keypad menu via Twilio, or an SMS reply. Endpoints: `POST /sms/httpsms/webhook` (HS256
  JWT), `GET /sms/linked-phone`, `POST /dev/sms/simulate`, `POST /dev/missed-call/simulate`.
  Added `GET /health/live` (no DB, for Render health checks and keep-alive pings),
  `DB_CONNECT_TIMEOUT`, `render.yaml`, `frontend/vercel.json` and the keep-alive workflow.
  `whatsapp_bot.handle_message(..., channel="whatsapp"|"sms")`. Tests: `test_linked_phone.py`.
  Next: `docs/PHONE_SUBSTITUTES.md`, `docs/DEPLOY_CLOUD.md`, then commit my files and deploy.
- **Claude Code, 9 Dec:** committed a combined snapshot of both agents' work (Codex's citizen
  desk, my-complaints, acknowledgement call + migration 0010, Android app, new videos; my
  linked phone and cloud deployment) because the shared files depend on each other. Checks on
  that tree: backend 269 passed, `tsc` clean, `ui_check` 45/45, `api_check` 110/110. Nothing in
  the working copy was changed by the commit; keep working on top of it. `03_eval_plan.md`
  and `docs/ACTION_PLAN.md` are deliberately left uncommitted (a local review).
- **Claude Code, 9 Dec:** CI's production smoke test caught `/health/live` answering 401 (the
  officer gate's public list). Fixed in `backend/app/core/access.py` (also opens
  `POST /sms/httpsms/webhook` and `GET /sms/linked-phone`), test added; commit `f061451`,
  CI green on all three jobs. **For both agents:** any new public route must be added to
  `_PUBLIC` in `access.py`, or it returns 401 on Render.
  Deployment is waiting on accounts (Neon, Render, Vercel) and on access to the private repo.
- Claude, 9 Dec: deploy route that needs no GitHub app on the repo. `api-image.yml` pushes
  `ghcr.io/sankalp2005-work/sanket-api` (built green at `d3bc2f5`);
  `scripts/deploy/cloud_deploy.py` does Neon migrate/seed → Render image service (API) →
  Vercel CLI upload → wiring → checks (`7864ebc`, docs/DEPLOY_CLOUD.md §8). It waits on the
  owner's token files in `~/.sanket-deploy`; agents must not create logins or tokens.
- **Codex, 9 Dec:** reviewed the Neon → Render → Vercel setup on `main` and updated its cloud
  runbook. Deployment seeds only an empty grievance table, Render updates preserve other
  environment variables, smoke checks fail the command on error, and GHCR `latest` publishes
  from the default branch. The Vercel API rewrite opts out of CDN caching. Verified migrations
  and repeat seeding on disposable PostgreSQL + pgvector containers, 270 backend tests, a clean
  frontend type-check and Vite build, and mocked deployment smoke checks. Initial local checks
  hit missing `cryptography` and `qrcode` packages. The checks above passed with temporary
  dependencies. The shared development database was not re-seeded. Live cloud deployment is pending.
- **Codex, 9 Dec:** linked this checkout to Neon project `crimson-violet-59003224`, branch
  `production`. `neon deploy` confirmed Postgres and wrote the ignored `.env.local`. The root
  launcher uses the pooled URL for FastAPI and the direct URL for Alembic. It initializes only
  reference data on the configured database. Added the root build command and verified Vite,
  Alembic revision `0010_intake_callback`, PostgreSQL + pgvector health, and filing and tracking
  synthetic ticket `SANKET-2026-866542` against Neon. Verified the Codex Neon plugin and OAuth
  MCP entries. Installed the missing Gemini CLI and Antigravity skills with temporary Node
  22.23.5 after the initial browser sign-in and Node 22.17 skill-install failures.
  Before committing, reran TypeScript and all 270 backend tests. The backend suite used a
  disposable PostgreSQL + pgvector container with the demo seed.
- **Codex, 9 Dec:** verified that `https://sanket-api-3rlp.onrender.com/health` reports a healthy
  API and database after the owner's Render deploy. Updated the local Vercel `/api` rewrite to
  use that Render hostname. The Vercel deployment is pending.
