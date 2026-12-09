# Deploy the public demo on Vercel, Render and Neon

```
Browser ──https──▶ Vercel (React app; /api/* proxied)  ──▶  Render (FastAPI, Docker, Singapore)
                                                               │            ▲
                                                               ▼            │ webhooks (direct)
                                                  Neon (PostgreSQL + pgvector,   Twilio · WhatsApp · httpSMS
                                                        AWS Singapore)
```

- The browser talks to one origin (the Vercel site); `/api/*` is rewritten to Render, so the
  strict CSP (`connect-src 'self'`) and same-origin requests stay as in the Docker setup.
- Webhooks call Render directly: `PUBLIC_BASE_URL` is the onrender.com URL.
- This is a **demo** deployment (`APP_ENV=demo`, synthetic data, red banner). For real citizens
  use `docs/DEPLOYMENT.md` on Indian hosting.

The Git-connected setup below deploys from `main`. If Render or Vercel cannot access the
private GitHub repository, use the GHCR and Vercel CLI setup in §8.

## 1. Neon database

1. <https://console.neon.tech> → **New project**: name `sanket`, PostgreSQL 16, region
   **AWS Asia Pacific (Singapore)**. The region cannot be changed later.
2. **Connect** → turn **Connection pooling off** (direct connection) → copy the string and
   rewrite its start for SQLAlchemy + psycopg:
   ```
   postgresql+psycopg://USER:PASSWORD@ep-xxxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require
   ```
   Keep the TLS parameters supplied by Neon. Alembic enables `vector` in migration `0002`.
   The same direct URL goes into Render because the container applies migrations at startup and
   the API uses a small SQLAlchemy connection pool. [Neon connection pooling](https://neon.com/docs/connect/connection-pooling) · [pgvector](https://neon.com/docs/extensions/pgvector)
3. Load the schema and synthetic data from your laptop (PowerShell, in `backend`, with
   `requirements.txt` installed in `.venv`).
   ```powershell
   $env:DATABASE_URL = "postgresql+psycopg://...?sslmode=require"
   try {
       .\.venv\Scripts\python.exe -m alembic upgrade head
       if ($LASTEXITCODE -ne 0) { throw 'Migration failed' }
       .\.venv\Scripts\python.exe -m scripts.seed_demo --if-empty
       if ($LASTEXITCODE -ne 0) { throw 'Demo initialization failed' }
   } finally {
       Remove-Item Env:DATABASE_URL
   }
   ```
   You can also set `SEED_DEMO=true` in Render for the first deploy. The container migrates and
   initializes the database before it starts. Remove the variable after the first successful deploy.

### Run a Neon CLI-linked checkout

From the repository root, `neon deploy` writes the linked branch's database URLs to `.env.local`,
or to `.env` when it already exists. `npm run build` type-checks and builds the Vite frontend.
`npm start` reads the project database URLs, uses `DATABASE_URL_UNPOOLED` for Alembic, and uses
`DATABASE_URL` for the FastAPI connection pool. Startup inserts missing department and location reference
data to the configured database. With no database URL explicitly exported, `npm test` and
`npm start -- --seed` use the local demo database.

## 2. Render API

1. <https://dashboard.render.com> → **New → Blueprint** → connect GitHub and pick this
   repository and choose `main`. Render reads `render.yaml` and creates the `sanket-api` Web
   Service with the Docker runtime, Singapore region, Free instance, repository-root build context,
   `backend/Dockerfile`, and `/health/live` health check. [Render Blueprint settings](https://render.com/docs/blueprint-spec)
2. Fill in the values it asks for (`sync: false`):

   | Key | Value |
   |---|---|
   | `DATABASE_URL` | the Neon string from step 1 |
   | `CONTACT_ENCRYPTION_KEY` | Generate with `.\.venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` from `backend`. Keep a copy for future deploys. |
   | `OFFICER_ACCESS_KEY` | Generate with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Share it with the people using the officer console. |
   | `FRONTEND_ORIGIN`, `PUBLIC_WEB_URL` | The stable Vercel production URL, for example `https://sanket.vercel.app`. Use the intended HTTPS URL first and update it after §3 if Vercel assigns a different one. |
   | `PUBLIC_BASE_URL` | The actual `https://…onrender.com` service URL, with no trailing slash. Update it after creation if Render assigns a suffix. |
   | `LLM_API_KEY` | Optional Groq key. The offline Sentinel handles text routing when it is empty. |
   | SMS, WhatsApp and Twilio settings | Fill these in when connecting a channel in §5. |
3. Wait for Render to finish deploying. `/health/live` should return `status: alive`.
   `/health` should return `components.database.status: healthy` and `app_env: demo`.
   If the service refuses to start,
   the log lists each setting to fix (`app/core/deploy_check.py`).

## 3. Vercel web app

1. <https://vercel.com/new> → import the repository. Set **Root Directory** to `frontend`,
   **Framework Preset** to Vite, **Node.js Version** to `22.x`, and **Production Branch** to `main`.
   `frontend/vercel.json` provides `npm ci`, the type-check and Vite build, output directory `dist`,
   and `VITE_API_BASE_URL=/api`. Leave the Vercel environment-variable list empty for this setup.
   [Vercel Vite guide](https://vercel.com/docs/frameworks/frontend/vite)
2. Set the `destination` of the `/api/:path*` rewrite in `frontend/vercel.json` to
   `https://<actual-render-host>/:path*`, keeping the `/:path*` suffix. Push and deploy.
   [Vercel external rewrites](https://vercel.com/docs/routing/rewrites#rewrites-to-external-origins)
3. Put the Vercel URL (e.g. `https://sanket.vercel.app`) into Render's `FRONTEND_ORIGIN` and
   `PUBLIC_WEB_URL`. Render redeploys.
4. Open `/api/health` on the Vercel domain and confirm `components.database.status` is `healthy`.
   Open `/track/SANKET-2026-W12-001` to check the SPA route and a seeded ticket. Confirm
   `/api/grievances` returns HTTP 401 without the officer key. Try filing and tracking a synthetic
   complaint from a phone.

## 4. Keep it awake

Render's free service sleeps after 15 idle minutes and takes about a minute to wake. That is
longer than Twilio (15 s) or httpSMS (5 s) wait for a webhook. Either:

- set the repository variable `SANKET_API_URL` = the Render URL (GitHub → Settings → Secrets
  and variables → Actions → Variables). `.github/workflows/keepalive.yml` then pings
  `/health/live` every 10 minutes. GitHub runs scheduled workflows only from the default
  branch, and may run them late; or
- create a free monitor on cron-job.org or UptimeRobot for `https://<api>/health/live` every
  5–10 minutes. This is more punctual.

`/health/live` never touches the database, so Neon still scales to zero between real requests.

## 5. Connect the channels

| Channel | Where | URL |
|---|---|---|
| Linked phone (SMS, missed call) | httpsms.com → Webhooks | `https://<api>/sms/httpsms/webhook` |
| Twilio call-back / phone line | Twilio number → Voice → A call comes in | `https://<api>/voice/twilio/incoming` |
| WhatsApp | Meta app → WhatsApp → Configuration | `https://<api>/whatsapp/webhook` |

Settings and steps: [PHONE_SUBSTITUTES.md](PHONE_SUBSTITUTES.md) §3.

## 6. Free-tier limits and what they mean

| Service | Free limit | Effect on SANKET |
|---|---|---|
| Render | 512 MB RAM, 0.1 CPU; sleeps after 15 min; 750 instance-hours a month; filesystem wiped on restart | Fits (peak ~310 MB measured). One always-on service uses ~744 h. Restarts clear in-memory state: WhatsApp/SMS conversations in progress, the developer outbox. Complaints are in Neon and stay. |
| Neon | 100 CU-hours a month per project, 1 GB storage, scales to zero after 5 min | The demo data is a few MB. Health checks and keep-alive pings skip the database. The acknowledgement-call worker (polls every 2 s) is off, and the loop sweep runs every 3 h. |
| Vercel Hobby | 100 GB transfer a month | Plenty for a demo. Hobby is for personal, non-commercial projects: check Vercel's terms for anything beyond a demo. |
| Groq free | ~8,000 tokens/min | Bursts fall back to the offline Sentinel (audited), as on the laptop. |

See the current [Render free-tier limits](https://render.com/docs/free),
[Neon free-tier limits](https://neon.com/blog/neon-free-plan-1-gb-per-project), and
[Vercel Hobby plan](https://vercel.com/docs/plans/hobby).

Security notes:
- The Groq and Colab keys that were in the local `backend/.env` should be **rotated** before
  being pasted into Render. Never commit them.
- Neon and Render are outside India (Singapore). That is acceptable for synthetic demo data
  only.
- `APP_ENV=demo` keeps the simulators and the developer outbox on (they show one-time codes).
  Do not use real citizens' numbers on this server.

## 7. Updating

Push to the branch: Render rebuilds the API (migrations run on start) and Vercel rebuilds the
web app. The initialization command in §1 can be run again safely. To deliberately reset a
disposable demo database, run `python -m scripts.seed_demo` against that database. This clears
its existing complaints, audit records and related demo tables before seeding.

## 8. Option B: deploy without installing the Render or Vercel GitHub apps

Use this when you cannot install apps on the GitHub repository (for example, you have write
access but are not an admin). Nothing on the repository changes, and the API image comes
from GitHub's own registry:

1. `.github/workflows/api-image.yml` builds the API and pushes
   `ghcr.io/sankalp2005-work/sanket-api:latest` from `main` when the backend changes. Run the
   **API image** workflow on `main` manually if you need to publish the current image first.
2. `scripts/deploy/cloud_deploy.py` (run on your laptop) migrates and seeds Neon, creates a
   Render **image** service through the Render API, uploads the web app with the Vercel CLI,
   connects the two, and checks everything.

Put one value per file in `C:\Users\<you>\.sanket-deploy\` (outside the repository; never commit
these):

| File | Where to get it |
|---|---|
| `neon_database_url.txt` | Neon console → new project, region **AWS Asia Pacific (Singapore)** → Connect → turn **off** "Connection pooling" → copy the string |
| `render_api_key.txt` | Render dashboard → Account settings → API keys → Create |
| `render_owner_id.txt` | Render workspace ID from its Settings page if the API key can access multiple workspaces |
| `vercel_token.txt` | vercel.com/account/tokens → Create (scope: your account) |
| `ghcr_username.txt` | your GitHub username |
| `ghcr_token.txt` | github.com/settings/tokens → **classic** token, only `read:packages` (Render pulls the private image with it) |
| `groq_api_key.txt` | optional; a **new** Groq key (console.groq.com/keys). Without it the offline Sentinel model routes complaints |
| `env_<NAME>.txt` | optional; any extra API setting, e.g. `env_SMS_PROVIDER.txt` = `httpsms`, `env_HTTPSMS_API_KEY.txt`, `env_TWILIO_AUTH_TOKEN.txt` |

Then, from the repository root:

```
backend/.venv/Scripts/python scripts/deploy/cloud_deploy.py check   # tests every token, prints no secrets
backend/.venv/Scripts/python scripts/deploy/cloud_deploy.py all     # check → db → render → vercel → wire → verify
```

Officers sign in with **sanket.officer.demo@gmail.com / Sanket@1076** (the built-in demo officer,
shown on the sign-in screen). For your own accounts put an `env_OFFICER_ACCOUNTS.txt` with lines
from `python -m scripts.hash_officer_password`; that replaces the demo officer.

The script creates `officer_access_key.txt` (the fallback access key) and
`contact_encryption_key.txt` (back it up: it decrypts stored phone numbers) in the same folder,
and remembers the service and URLs in `state.json`. Use this folder again for future deploys.
This route links a standalone Vercel project named `sanket` from inside `frontend`, with its
Vercel Root Directory left at the project default. Re-run single steps when needed, e.g.
`... cloud_deploy.py render` after a new image is built. If the rewrite target in
`frontend/vercel.json` changes, the script edits it; commit that change.

Keep-alive: scheduled workflows only run on the default branch, so instead create a free
monitor at cron-job.org or UptimeRobot that opens `https://<api>.onrender.com/health/live` every
10 minutes. That route never touches the database, so Neon still sleeps.
