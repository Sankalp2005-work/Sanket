# Deploying SANKET

How to run SANKET on a server for real users, or as a public demo. Everything runs in
three containers; the only things you provide are a server with Docker, a domain name and
the keys listed below.

## 1. What runs

```
citizen / officer browser ──https──▶ TLS proxy (bundled Caddy, Cloudflare Tunnel, or yours)
                                          │
                                          ▼
                                   web  (nginx: React app + /api proxy)   port 8080
                                          │ /api/*  →  /*
                                          ▼
                                   api  (FastAPI, 1 worker)               internal
                                          │
                                          ▼
                                   db   (PostgreSQL 16 + pgvector)        internal, volume "pgdata"
```

- The browser talks to one origin; `/api` is proxied to the API. WhatsApp and Twilio
  webhooks use the same `/api` path.
- The API runs database migrations on every start, then serves on port 8001.
- It runs one worker on purpose: the loop watchdog and the offline Sentinel model live in
  that process.
- Redis is not needed.

Files: `docker-compose.prod.yml`, `backend/Dockerfile`, `backend/docker-entrypoint.sh`,
`frontend/Dockerfile`, `frontend/nginx.conf.template`, `deploy/Caddyfile`,
`backend/.env.production.example`.

## 2. Server

- Any Linux server with Docker Engine and the Compose plugin. 2 vCPU and 4 GB RAM is enough for a
  district pilot.
- For data residency, use an Indian region or a state data centre / NIC MeghRaj (see
  `docs/INDIA_STACK.md` §6).
- Open ports 80 and 443 for the bundled Caddy. The web container listens on
  `127.0.0.1:8080` only, so plain HTTP is never reachable from outside; a proxy on the same
  machine (or a Cloudflare Tunnel) can still use it. `WEB_BIND=0.0.0.0` exposes it, which
  sends officer keys unencrypted: use that only on a closed test network.
- A domain name pointing at the server, for example `sanket.example.in`.

## 3. First deployment

```bash
git clone https://github.com/Sankalp2005-work/Sanket.git && cd Sanket

# 1. Database password (read only by docker compose; never committed)
echo "POSTGRES_PASSWORD=$(openssl rand -hex 24)" > .env

# 2. Application settings
cp backend/.env.production.example backend/.env.production
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"   # CONTACT_ENCRYPTION_KEY
python3 -c "import secrets; print(secrets.token_urlsafe(32))"                                 # OFFICER_ACCESS_KEY or OFFICER_ACCESS_KEYS
#    (no local Python? run them in a container:
#     docker run --rm python:3.12-slim sh -c "pip -q install cryptography && python -c '...'")
nano backend/.env.production   # fill in the domain, both keys, and the provider keys you have

# 3. Check the settings, then start
docker compose -f docker-compose.prod.yml run --build --rm --no-deps api python -m app.core.deploy_check
SANKET_DOMAIN=sanket.example.in docker compose -f docker-compose.prod.yml --profile https up -d --build
```

Without the `--profile https` part, the site is served on `http://127.0.0.1:8080` of the
server. Put your own HTTPS proxy or a Cloudflare Tunnel in front of it.

Then:

- **Citizens** open `https://sanket.example.in/intake` to file and `/track` to follow a
  complaint. They never need a key.
- **Officers** open `/dashboard`. The browser asks once for the officer access key and
  keeps it on that device.
- **Check it works:**
  - `https://sanket.example.in/api/health` should show `"database":{"status":"healthy"}`.
  - `https://sanket.example.in/api/grievances` should answer 401 without the key.

## 4. What production mode enforces

`APP_ENV=production` (the compose default) makes the API refuse to start, with a list of
problems, until all of the following are true:

| Must be true | Why |
| --- | --- |
| `CONTACT_ENCRYPTION_KEY` is a valid Fernet key | Phone numbers, phone hashes and one-time tokens all derive from it. Without it a container restart makes stored numbers unreadable. **Back this key up.** |
| `OFFICER_ACCESS_KEY` or `OFFICER_ACCESS_KEYS` is set, 24+ characters per key | Otherwise anyone could override routing, resolve complaints, read complaint text or change the domain configuration. `OFFICER_ACCESS_KEYS` gives each officer a named key (`name:key, name:key`) so overrides and replies are audited under their verified name. |
| `DEMO_OUTBOX=false` | The developer outbox shows message text, including one-time codes, and the simulators skip signature checks. |
| `CITIZEN_OTP_REQUIRED=true` | Otherwise anyone who knows a ticket number could confirm or reopen it. |
| Twilio configured ⇒ `TWILIO_VALIDATE_SIGNATURE=true` and `PUBLIC_BASE_URL=https://<site>/api` | Forged calls are rejected. |
| WhatsApp configured ⇒ `WHATSAPP_APP_SECRET` and `WHATSAPP_VERIFY_TOKEN` set | Forged webhook calls are rejected. |
| `FRONTEND_ORIGIN`, `PUBLIC_WEB_URL` are the public address | Links in messages must work; CORS stays closed. |
| `DATABASE_URL` does not use the development password | |

It also turns off the interactive API docs (`/docs`). It warns, but still starts, when
there is no LLM key, no WhatsApp, no SMS, no SMS OTP template, or no automatic loop sweep.

**One-time codes without WhatsApp.** Citizens choose "WhatsApp" or "SMS" on `/track`. With
`SMS_PROVIDER=msg91`, `MSG91_AUTH_KEY`, `SMS_SENDER_ID` and `SMS_TEMPLATE_OTP` set, the code
goes by SMS when asked, when WhatsApp is not configured, or when the WhatsApp send fails
(for example a number that never messaged the business number). Register the `otp` text
from `backend/app/services/sms.py` (`TEMPLATES["otp"]`) on your DLT portal as a
service-implicit template first. Without WhatsApp **and** without the SMS template the web
confirmation stays locked and citizens confirm by phone keypad only.

### Access model

| Who | How | Can do |
| --- | --- | --- |
| Citizen | nothing | File complaints (rate-limited per client address); track by ticket number; read back the complaint they just filed (a receipt token valid for that complaint only); confirm, reopen, add details or delete their number after verifying it with a one-time code |
| Officer | `OFFICER_ACCESS_KEYS` (per-officer, recommended) or shared `OFFICER_ACCESS_KEY` | Everything in the officer workspace; named keys bypass public rate limits and record the verified officer name on `/ops/whoami`, overrides, and resolutions |
| WhatsApp / Twilio | provider signature | Webhooks only |

With `OFFICER_ACCESS_KEYS="sdm_chinhat:<key1>, je_jal_lko:<key2>"`, the header badge shows who is signed in and the backend ignores any typed `officer_id`. When using only the shared `OFFICER_ACCESS_KEY`, `officer_id` stays editable and unverified. Before a state-wide rollout, put the officer workspace behind NIC SSO / RBAC at the proxy. Public routes (`file`, `triage/preview`, `otp`, `track`, `sahayak`) are also protected by both nginx `limit_req` (20 req/s, burst 60) and the API's in-process per-route rate limiter (`RATE_LIMIT_ENABLED`, on automatically for `APP_ENV=production` and `demo`). See `docs/KNOWN_LIMITATIONS.md`.

## 5. Webhooks

| Provider | URL to register |
| --- | --- |
| WhatsApp Cloud API (Meta app → WhatsApp → Configuration) | `https://<site>/api/whatsapp/webhook`, verify token = `WHATSAPP_VERIFY_TOKEN` |
| Twilio number → Voice → "A call comes in" | `https://<site>/api/voice/twilio/incoming` (HTTP POST) |

## 6. Public demo server

For judges, trainings or stakeholder walk-throughs with sample data, run in demo mode:

```bash
APP_ENV=demo SEED_DEMO=true docker compose -f docker-compose.prod.yml up -d --build
```

`APP_ENV=demo` keeps the hardening that matters on any public server (valid
`CONTACT_ENCRYPTION_KEY`, no development database password, public https URLs, signed
webhooks, API docs off, CORS closed). The demo switches are allowed and only reported as
warnings: `DEMO_OUTBOX=true` (the WhatsApp/SMS and phone simulators work and show the
one-time codes), `CITIZEN_OTP_REQUIRED` on or off, and an empty `OFFICER_ACCESS_KEY` (the
officer console is open, which is fine only with synthetic data; set a key if you do not
want visitors to change the demo). Every page shows a red banner: "Demo server with
synthetic data. For a real complaint call 1076."

`SEED_DEMO=true` loads the 1,500-complaint demo dataset only when the database is empty.

Never use demo mode with real citizens' numbers.

### A 3-minute demo on that server

1. Phone: open the site, tap **शिकायत दर्ज करें**, type or speak a complaint naming a
   district; the preview shows where it will go. Submit and note the ticket.
2. Officer (laptop): **Officer console → Queue**, open the ticket, write a specific reply
   and send it.
3. Phone: **स्थिति देखें**, verify the number (choose SMS; read the code in **WhatsApp
   demo** on the officer menu), tap **नहीं** to reopen, then after a second officer reply
   tap **हाँ, हल हो गई**. The ticket closes only on the citizen's confirmation, and the
   audit trail shows every step.
4. Officer: **QR posters** prints a poster for a district; scanning it opens the form with
   the place already filled in (`source=qr`), and submitted scans appear in **Loops** (`by_source`).

## 6a. Installable app and offline page

The web app is a PWA: `manifest.webmanifest`, icons and `sw.js` are served from the site
root, so Android Chrome offers "Add to home screen" (also a button on the home page).
The service worker caches only the hashed build files and an offline page ("no internet:
call 1076"); it never caches API answers, so complaint data stays on the server. After a
deployment, visitors get the new version on their next page load. It is registered in
production builds only.

## 7. Updating, backups, logs

```bash
git pull && docker compose -f docker-compose.prod.yml up -d --build    # migrations run on start
docker compose -f docker-compose.prod.yml logs -f api
# Nightly backups into ./backups (14 days kept):
docker compose -f docker-compose.prod.yml --profile backup up -d
# One-off backup:
docker compose -f docker-compose.prod.yml exec db pg_dump -U sanket sanket_db | gzip > sanket-$(date +%F).sql.gz
```

- Copy `./backups` off the server (object storage, another machine): a backup on the same
  disk does not survive the disk.
- Logs: every container keeps at most 5 × 10 MB (`x-logging` in the compose file).
  `LOG_LEVEL=INFO` shows loop sweeps and provider fallbacks; complaint text and phone
  numbers are never logged.
- Limits: the API answers 429 when one client address goes over its per-minute budget
  (filing 12, live preview 90, one-time codes 10, tracking 120, Sahayak 40); nginx also
  caps each address at 20 requests a second to `/api`. Officers with a valid key are not
  limited by the API.
- Security headers on every page: a strict Content-Security-Policy (scripts only from the
  site), `X-Frame-Options: DENY`, `nosniff`, a referrer policy, microphone-only permissions,
  and HSTS from Caddy.

- See `docs/BACKUP_RESTORE.md` for restores.
- A database backup is useless without `CONTACT_ENCRYPTION_KEY`: store the key separately,
  never next to the dump.

## 8. How this is verified

On every push, GitHub Actions (`.github/workflows/ci.yml`) runs three jobs:

1. **Backend tests:** the backend suite against PostgreSQL + pgvector.
2. **Frontend:** the type-check and production build.
3. **Production stack:**
   - builds both images;
   - runs the deployment check;
   - starts the stack in production mode;
   - drives it through nginx: health, the PWA manifest and service worker, the security
     headers, the privacy notice, officer routes closed without the key and open with it,
     API docs off, a citizen filing, reading it back with the receipt token, tracking it,
     the developer outbox off, and the per-client rate limit.

The same flow was run locally on Windows on 8 Dec 2026 (API in production mode behind an
`/api` proxy, production build): 13/13 API checks and 9/9 browser checks passed. Docker
itself could not run on that machine, so the images are built and tested in CI.

## 9. Troubleshooting

| Symptom | Fix |
| --- | --- |
| `api` exits with "Refusing to start with APP_ENV=production" | The message lists each problem; fix them in `backend/.env.production`. |
| Officers keep getting the access-key prompt | The key changed: enter the new one. Each browser stores its own copy. |
| Stored numbers show as unreadable after a redeploy | `CONTACT_ENCRYPTION_KEY` changed. Restore the old key; numbers cannot be recovered without it. |
| Voice or photo upload fails | nginx accepts up to 25 MB; check the API log for the provider error. |
| Building the frontend on Windows Git Bash gives a broken API path | Git Bash rewrites `/api` into a Windows path. Build with `MSYS_NO_PATHCONV=1`, or build in Docker. |
| AI duplicate matching uses the offline embedder | `EMBEDDING_API_URL` is empty or unreachable (the Colab tunnel URL changes on every restart). |
