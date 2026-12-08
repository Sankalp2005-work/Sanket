# Deploying the public demo: Vercel + Render + Neon (free tiers)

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

Files: `render.yaml` (Render Blueprint), `frontend/vercel.json`,
`.github/workflows/keepalive.yml`.

## 1. Neon (database), 5 minutes

1. <https://console.neon.tech> → **New project**: name `sanket`, Postgres 16 or 17, region
   **AWS Asia Pacific (Singapore)**. The region cannot be changed later.
2. **Connect** → turn **Connection pooling off** (direct connection) → copy the string and
   rewrite its start for SQLAlchemy + psycopg:
   ```
   postgresql+psycopg://USER:PASSWORD@ep-xxxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require
   ```
   pgvector is available on every plan; the first migration creates it.
3. Load the schema and the demo data **from your laptop**, which is much faster than
   Render's 0.1 CPU (PowerShell, in `backend`):
   ```powershell
   $env:DATABASE_URL = "postgresql+psycopg://...?sslmode=require"
   .venv\Scripts\python -m alembic upgrade head
   .venv\Scripts\python -m scripts.seed_demo
   Remove-Item Env:DATABASE_URL
   ```
   Without a laptop: set `SEED_DEMO=true` on Render for the first deploy (the container seeds
   an empty database before it starts; the first deploy then takes several minutes).

## 2. Render (API), 10 minutes

1. <https://dashboard.render.com> → **New → Blueprint** → connect GitHub and pick this
   repository and branch. Render reads `render.yaml` and creates `sanket-api` (free, Docker,
   Singapore).
2. Fill in the values it asks for (`sync: false`):

   | Key | Value |
   |---|---|
   | `DATABASE_URL` | the Neon string from step 1 |
   | `CONTACT_ENCRYPTION_KEY` | `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`, and keep a copy |
   | `OFFICER_ACCESS_KEY` | `python -c "import secrets; print(secrets.token_urlsafe(32))"`; give it to the people demoing the officer side. Empty means anyone can use the officer console. |
   | `FRONTEND_ORIGIN`, `PUBLIC_WEB_URL` | the Vercel URL (step 3); put a placeholder first, then update |
   | `PUBLIC_BASE_URL` | `https://sanket-api.onrender.com` (the URL Render shows) |
   | `LLM_API_KEY` | your Groq key (use a fresh one, see §6) |
   | others | leave empty until you set up that channel |
3. Wait for the deploy, then open `https://sanket-api.onrender.com/health`. It should show
   `"database": {"status": "healthy"}` and `"app_env": "demo"`. If the service refuses to start,
   the log lists each setting to fix (`app/core/deploy_check.py`).

## 3. Vercel (web app), 5 minutes

1. <https://vercel.com/new> → import the repository → **Root Directory: `frontend`**.
   `frontend/vercel.json` sets the build (`VITE_API_BASE_URL=/api`), the `/api` proxy, the SPA
   fallback and the security headers. Deploy.
2. If Render gave the API a different URL than `sanket-api.onrender.com`, change the
   `destination` of the `/api/:path*` rewrite in `frontend/vercel.json` and push.
3. Put the Vercel URL (e.g. `https://sanket.vercel.app`) into Render's `FRONTEND_ORIGIN` and
   `PUBLIC_WEB_URL`. Render redeploys.
4. Open the site: the home page loads, `/track/<a seeded ticket>` shows a status, and
   `/api/health` answers through the proxy.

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

Security notes:
- The Groq and Colab keys that were in the local `backend/.env` should be **rotated** before
  being pasted into Render. Never commit them.
- Neon and Render are outside India (Singapore). That is acceptable for synthetic demo data
  only.
- `APP_ENV=demo` keeps the simulators and the developer outbox on (they show one-time codes).
  Do not use real citizens' numbers on this server.

## 7. Updating

Push to the branch: Render rebuilds the API (migrations run on start) and Vercel rebuilds the
web app. To reset the demo data, re-run the seed commands from §1 against Neon.

## 8. Option B: deploy without installing the Render or Vercel GitHub apps

Use this when you cannot install apps on the GitHub repository (for example, you have write
access but are not an admin). Nothing on the repository changes, and the API image comes
from GitHub's own registry:

1. `.github/workflows/api-image.yml` builds the API and pushes
   `ghcr.io/sankalp2005-work/sanket-api:latest` on every push that touches the backend.
2. `scripts/deploy/cloud_deploy.py` (run on your laptop) migrates and seeds Neon, creates a
   Render **image** service through the Render API, uploads the web app with the Vercel CLI,
   connects the two, and checks everything.

Put one value per file in `C:\Users\<you>\.sanket-deploy\` (outside the repository; never commit
these):

| File | Where to get it |
|---|---|
| `neon_database_url.txt` | Neon console → new project, region **AWS Asia Pacific (Singapore)** → Connect → turn **off** "Connection pooling" → copy the string |
| `render_api_key.txt` | Render dashboard → Account settings → API keys → Create |
| `vercel_token.txt` | vercel.com/account/tokens → Create (scope: your account) |
| `ghcr_username.txt` | your GitHub username |
| `ghcr_token.txt` | github.com/settings/tokens → **classic** token, only `read:packages` (Render pulls the private image with it) |
| `groq_api_key.txt` | optional; a **new** Groq key (console.groq.com/keys). Without it the offline Sentinel model routes complaints |
| `env_<NAME>.txt` | optional; any extra API setting, e.g. `env_SMS_PROVIDER.txt` = `httpsms`, `env_HTTPSMS_API_KEY.txt`, `env_TWILIO_AUTH_TOKEN.txt` |

Then, from the repository root:

```
backend/.venv/Scripts/python scripts/deploy/cloud_deploy.py check   # tests every token, prints no secrets
backend/.venv/Scripts/python scripts/deploy/cloud_deploy.py all     # db → render → vercel → wire → verify
```

Officers sign in with **sanket.officer.demo@gmail.com / Sanket@1076** (the built-in demo officer,
shown on the sign-in screen). For your own accounts put an `env_OFFICER_ACCOUNTS.txt` with lines
from `python -m scripts.hash_officer_password`; that replaces the demo officer.

The script creates `officer_access_key.txt` (the fallback access key) and
`contact_encryption_key.txt` (back it up: it decrypts stored phone numbers) in the same folder,
and remembers the service and URLs in `state.json`. Re-run single steps when needed, e.g.
`... cloud_deploy.py render` after a new image is built. If the rewrite target in
`frontend/vercel.json` changes, the script edits it; commit that change.

Keep-alive: scheduled workflows only run on the default branch, so instead create a free
monitor at cron-job.org or UptimeRobot that opens `https://<api>.onrender.com/health/live` every
10 minutes. That route never touches the database, so Neon still sleeps.
