# Final round: audit, plan and phases (10 Dec 2026)

## 1. Audit: what was checked and what was found

| Area | State before this round | Problem |
|---|---|---|
| Backend tests | 270 pass, 6 warnings | `HTTP_422_UNPROCESSABLE_ENTITY` is deprecated in Starlette (27 uses) |
| Frontend | `tsc` clean, no unused modules | — |
| Officer sign-in | One shared access key typed into a dialog | No email + password login; judges and officers expect a normal sign-in |
| Home hero | Illustration of Rumi Darwaza | Decorative only; says nothing about what SANKET does |
| First load | Blank page while the JavaScript loads | No brand moment, and on slow 3G it looks broken |
| Cloud deploy (Render free) | API sleeps after 15 min, ~1 min cold start | Vercel's proxy can time out while Render wakes: the first visitor sees an error |
| Repository root | `log.md`, `PHASE_0_INSPECTION_REPORT.md`, `SANKET_MASTER_IMPLEMENTATION_PLAYBOOK.md` | Stale (describe a Next.js build and 50 tests); clutter next to the submission docs |

## 2. Phases

### Phase 1: officer accounts (email + password)
- `OFFICER_ACCOUNTS` setting: `email|Display name|password-hash` entries (PBKDF2-SHA256,
  600,000 rounds); `scripts/hash_officer_password.py` makes the hash.
- Demo servers (`APP_ENV=demo` or development) get a built-in demo officer
  **sanket.officer.demo@gmail.com / Sanket@1076** unless accounts are configured. Production refuses
  to start with it (deploy check).
- `POST /auth/login` → signed session token (12 h), accepted wherever the officer key is;
  `GET /auth/options` tells the sign-in screen what to show. Login is rate-limited (10/min).
- The audit trail records the signed-in officer's name.
- Sign-in dialog: email + password first, "use access key" as the fallback.

### Phase 2: first impression
- Start-up animation in `index.html` (no JavaScript needed to show it): signal rings, the mark
  drawing itself, "संकेत" letter by letter, then a curtain opening onto the site. Full version
  once per browser session, a short fade after that, skipped for reduced motion and automated
  browsers; click to skip.
- Hero: replace the illustration with a **live complaint journey**: a citizen's message is
  typed, SANKET reads it (department, district, urgency, deadline, personal details hidden),
  a ticket is issued, and the four steps through to "you confirm the fix" light up. Three
  examples rotate (text, voice, photo). Under it, live public numbers from a new cached
  `GET /public/stats`.

### Phase 3: deployment strength
- Front end: GET requests retry through a cold start (network error, 502/503/504) and a banner
  says "server is waking up"; the site pings `/health/live` on load to wake Render early.
- `/public/stats` is cached for 5 minutes so page views do not keep Neon awake.
- `render.yaml` and `cloud_deploy.py` pass `OFFICER_ACCOUNTS` through.

### Phase 4: clean-up
- Move the stale build logs to `docs/archive/`; fix links.
- Replace the deprecated 422 constant.
- Remove hero images that are no longer used.

### Phase 5: verify and ship
Backend tests, `tsc`, production build, `ui_check`, `api_check`, browser screenshots in both
languages and on mobile; commit and push; CI green.

## 3. Enhancement backlog (after this round)

| Idea | Why it matters | Effort |
|---|---|---|
| Public transparency page (`/transparency`): resolution times by department and district | Accountability is the pitch; numbers already exist | S |
| Officer accounts in the database with roles (district officer, department head, admin) and password reset by email | Real deployment needs per-district views | M |
| Telegram bot channel on the same `handle_message` | Free, works on 2G, no Meta approval | S |
| Web push notifications for status changes (PWA already installed) | Citizens without WhatsApp still get updates | M |
| Offline filing queue in the service worker | Villages with patchy data | M |
| Photo storage on object storage (Cloudflare R2 free tier) | Render's disk is wiped on restart | S |
| Hindi/English pass on `/heatmap`, `/eval`, `/about`, `/admin` | Consistency for officers | S |

## 4. Status (10 Dec 2026)

All five phases are done. Checks: backend 279 passed (warnings 6 → 1), `tsc` clean, production
build clean, `ui_check` 45/45, `api_check` 110/110 (one earlier run hit 108/109 on a timing-sensitive
check; two reruns were clean). Screens checked in a real browser: start-up animation frames, the
hero in Hindi and English on desktop and a 390 px phone, sign-in with the demo account landing
on the queue as "Demo officer (Lucknow)".
