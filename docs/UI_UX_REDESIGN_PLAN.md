# SANKET UI/UX redesign: audit, plan and phases

**Date:** 8 Dec 2026 · **Scope:** every page in `frontend/` · **Method:** full-page screenshots of all
21 routes at 1440 px and 390 px (Edge, seeded demo data), plus a crawl for overflow, tap targets,
labels and console errors.

---

## 1. Audit: what is wrong today

Severity: **H** = hurts a citizen or officer completing a task · **M** = looks unfinished or
inconsistent · **L** = polish.

### Citizen pages

| Page | Finding | Sev |
|---|---|---|
| Home `/` | The hero says what to do, but nothing shows *how*: no walkthrough, no examples of what to write, no picture of the product. | H |
| Home | No starting templates. A citizen facing an empty box does not know what details matter (place, since when, how many people affected). | H |
| Home | Channels other than the web (WhatsApp, phone 1076, CSC, QR) are not explained in one place. | M |
| Home | No user manual or "how to use" page anywhere in the app. | H |
| Home | Disabled "स्थिति देखें" button is a washed-out pink that reads as broken. | M |
| Home | Sections are visually flat: same card style everywhere, weak hierarchy below the hero, a bare footer with four links. | M |
| `/intake` | The language picker is the first field, although "auto-detect" is right for almost everyone. | M |
| `/intake` | The live-preview box starts with an awkward line ("लिखते-लिखते अंदाज़ा: भेजने तक कुछ सेव नहीं होता"). | L |
| `/track` (empty) | A single input on an empty page: no hint where the ticket number is, no way forward without one. | H |
| `/track/:id` | The status is text only; there is no visual "where is my complaint" progress bar. | M |
| `/sahayak` | Large empty area; the page does not say what you can ask. | M |
| 404 | Bare heading and a link. | L |

### Officer and admin pages

| Page | Finding | Sev |
|---|---|---|
| `/dashboard` | Mixed languages in one table: Hindi column names next to "Ticket & Summary", "Urgency", "Confidence", "Actions", "Grievance Queue", "Previous/Next". | M |
| `/dashboard` (phone) | The table squeezes into three columns; ticket IDs break over three lines. | H |
| `/dashboard` | Two actions per row ("देखें" and "पूरा विवरण") with no visible difference. | M |
| `/dashboard/:id` | English-only panels in a Hindi UI; uses 1040 of 1440 px and leaves the right third empty; "Officer ID (MVP)" label leaks a build note. | M |
| `/loops` | Mixed languages; seven KPI tiles wrap into an orphan row. | M |
| `/heatmap` | 75 district tiles make the page ~3,000 px tall; the backlog chart's x-axis labels overlap. | M |
| `/briefing` | English title around Hindi content; most of the page is empty. | L |
| `/admin` | Three cards on an otherwise empty page. | L |
| `/about` | A rich product page, but English-only and disconnected from the citizen home. | M |

### Cross-cutting

| Finding | Sev |
|---|---|
| Typography: Hindi falls back to Noto Sans Devanagari at the same metrics as Latin text, so Hindi headings look heavy and body text cramped. There is no type scale; sizes are set per page. | M |
| Spacing and widths vary per page (840, 1040, 1100, 1180, 1320 px). | M |
| The header gives citizens no "file a complaint" button once they scroll. | M |
| The footer is a strip of links: no helplines, no manual, no "which department handles what". | M |

---

## 2. Design principles

1. **Citizen first, Hindi first.** Every citizen screen answers: *what can I do here, what do I need, what happens next?*
2. **Show, don't tell.** Real screenshots, short captioned videos and fill-in templates instead of paragraphs.
3. **One clear action per screen.** The primary button is always the same colour and shape; secondary actions are quieter.
4. **Low-end phones are the main device.** 360–390 px first, no layout that depends on hover, media loads only on request.
5. **Honest numbers.** The public home shows capabilities (10 departments, 75 districts, 4 languages), not synthetic statistics.
6. **One language at a time.** Officer pages switch fully between Hindi and English with the header toggle.

---

## 3. Full-stack plan: what lives where

| Concern | Where | Notes |
|---|---|---|
| Design tokens (colour, type scale, spacing, radius, elevation) | `frontend/src/styles/tokens.css` | Keep the cherry brand; add a type scale and Devanagari-tuned line heights. |
| Shared page building blocks | `frontend/src/app/globals.css` (`.ui-*` classes) and `src/components/PageHeader.tsx` | One page header, section and card pattern for every page. |
| Complaint templates | `frontend/src/content/templates.ts` | Client-side text only. The complaint is still classified on the server, and templates do not pre-select a department. |
| Walkthrough videos | `frontend/public/videos/*.webm` + `*.jpg` posters, listed in `src/content/videos.ts` | Self-hosted: the CSP allows `media-src 'self'`, and YouTube would need `frame-src`. Replace a file to swap in a professionally edited video; no code change. |
| Video production | `scripts/media/record_walkthroughs.py` | Drives the real app in headless Edge, captures each step and renders a captioned WebM in the browser (MediaRecorder). Reproducible from a seeded stack. |
| User manual (in app) | `/help` route, content in `src/content/manual.ts`, screenshots in `public/manual/` | Bilingual, with a table of contents and deep links (`/help#track`). |
| User manual (document) | `docs/USER_MANUAL.md` | Same structure, for printing and for CSC operators. |
| Backend | No change | Templates and the manual need no API. Track, intake and Sahayak use the existing endpoints. |
| nginx / service worker | No change needed | `/videos` and `/manual` are static files; the service worker does not cache them, so videos stream with range requests. |

---

## 4. Re-check of the plan (risks found and how they are handled)

| Risk | Decision |
|---|---|
| Template text pushes the classifier toward a department with false confidence. | Templates describe the problem in the citizen's words and leave blanks (`[गाँव/मोहल्ला]`). Submission is blocked until every blank is filled, so a template is never filed unedited. The server still decides the department, and the confidence gate still applies. |
| Videos slow the home page on 3G. | `preload="none"`, a poster JPEG (~60 KB), and the video loads only when the user presses play. The WebM files are VP9 at about 420 kbps, 1.1–2.1 MB each (above the first ~1.5 MB target for two of the four), and nothing is downloaded until the user presses play. |
| Videos without sound are inaccessible / with sound are noisy in public places. | Captions are burned in (Hindi and English) and every video has a text transcript of its steps below it. |
| The redesign breaks E2E checks and documented demo scripts. | Visible strings the checks use and `data-testid`s stay as they are, and `ui_check` and `api_check` are re-run. |
| WebM does not play on old iPhones. | The poster and the step transcript stay visible; the manual covers the same steps with screenshots. |
| Officer pages lose information when translated. | Only labels are translated. Data, IDs and model names stay as they are. |

---

## 5. Phase plan

| Phase | Scope | Done when |
|---|---|---|
| **1. Foundation** | Tokens and type scale; header with a persistent "शिकायत दर्ज करें" button; footer with helplines, manual, privacy and portals; shared page header. | Every page uses the same widths and header pattern, and type sizes come from the scale. |
| **2. Home** | New hero with product preview; templates; "how it works" video section; channels (web, WhatsApp, 1076, CSC, QR); departments covered; manual and FAQ. | Home answers what / how / where at 390 px and 1440 px; Lighthouse-style checks show no overflow; videos load only on play. |
| **3. Content** | Template prefill in `/intake` with blank-check; `/help` manual; recorded videos; `docs/USER_MANUAL.md`. | A first-time citizen can file from a template without reading anything else; every manual section has a screenshot. |
| **4. Citizen flows** | Track empty state and progress bar; Sahayak "what can I ask"; 404 page. | No citizen page ends in an empty screen without a next step. |
| **5. Officer and admin** | Full Hindi/English switch on the queue, detail, follow-up and briefing pages; queue as cards on phones; admin hub. | No mixed-language page in either locale; the queue is usable at 390 px. |
| **6. QA and ship** | tsc, build, backend tests, `api_check`, `ui_check`, 21-route crawl at 390/1440 px, before/after screenshots. | All checks pass; the commit is pushed and CI is green. |

---

## 6. Status (8 Dec 2026)

| Phase | Status | Notes |
|---|---|---|
| 1. Foundation | Done | `styles/tokens.css` (scale, spacing, shadows, tints) and `styles/ui.css` (buttons, sections, cards, page head, footer). Citizen header has a persistent CTA (hidden on `/intake` and below 1024 px, where the drawer carries it). New footer with 1076/112, guide, privacy and portals. |
| 2. Home | Done, one change of plan | Hero, 112 strip, 10 templates, video section, journey, channels, departments, help band and FAQ. The hero carries a ticket-tracking card instead of a product preview: tracking is the second most common citizen task, and the video section already shows the product. |
| 3. Content | Done | `?template=` prefill with blank-check (submit blocked while `[ ]` remain); `/help`; four walkthrough videos and seven guide screenshots, all generated from the real app by `scripts/media/record_walkthroughs.py`; `docs/USER_MANUAL.md`. |
| 4. Citizen flows | Done | Track empty state and four-step progress bar; Sahayak example questions; 404 with next steps. |
| 5. Officer and admin | Partly done | Queue, detail labels, override dialog, resolution panels, follow-ups and briefing switch languages; the queue becomes cards below 760 px. **Not done:** `/heatmap`, `/eval`, `/about` and `/admin` are still mostly English; part of the Sentinel (second-key) panel on the detail page is English; no admin hub page. |
| 6. QA and ship | Done locally | `tsc` and `vite build` clean; backend 254 passed; `api_check` 110/110; `ui_check` 41/41; crawl of 23 routes at 390 and 1440 px finds no overflow, JS errors or failed requests. Remaining crawl flags are small tap targets on staff pages only (Leaflet zoom buttons, the loops date select, the briefing translate toggle). |

**Known follow-ups**

1. Finish the Hindi/English pass on heatmap, eval, about and admin, and on the Sentinel panel.
2. Consider an MP4 (H.264) copy of each video for older iOS Safari. Today those users see the poster and the written steps.
3. The recorder files synthetic complaints. Re-seed the dev database after running it (`npm start -- --seed`).

## 7. Citizen Desk product audit

The React routes in `frontend/src/App.tsx`, FastAPI routers in `backend/app/api/`, database models and migrations, deployment configuration, and integration tests provide the feature inventory below. The former status table describes the earlier redesign. The current layout uses the approved Citizen Desk design.

| Module | Where people use it | Working application path | Release work |
|---|---|---|---|
| Start a complaint | Citizen, CSC operator | `/intake` supports text, templates, browser dictation, clip upload, photo with caption, location hints and CSC consent. `/poster` creates a QR deep link with filing context. | Check recording, image upload and dictation on physical Android devices and low-bandwidth connections. Test live ASR and vision credentials ahead of a pilot. |
| Receipt and status | Citizen | Filing receipt, copy and share actions, optional saved tickets, `/track/:ticketId` with public timeline, escalation notices, and due date. | Define call-centre help for lost tickets. Validate delivery of receipts with a live provider. |
| My complaints | Citizen | `/my-complaints` lists tickets saved explicitly to the device and complaints verified against one mobile number. Enter an existing ticket, verify a one-time code, then open the list. It includes links to filing, tracking, Sahayak and help. | Run a real OTP pilot with shared phone numbers, changed numbers and poor coverage. Tickets linked only by an unverified number are intentionally excluded. |
| Confirm, reopen and correct details | Citizen and officer | Officer reviews a reply before sending it. The tracking page prioritizes the reply and the citizen's response. Feedback closes or reopens the ticket. Sahayak accepts follow-up questions and verified updates. | Test real delivery of the prompt to respond. Record the precise policy for callback and unresolved cases in the pilot handbook. |
| Sahayak and channels | Citizen | `/sahayak` accepts text and browser speech; SMS/WhatsApp OTP, WhatsApp filing/status/feedback and the phone workflow use existing backend adapters. `/demo/whatsapp` and `/demo/phone` exercise the simulated channels. | Live rollout needs approved WhatsApp and SMS templates and an authorised phone number or integration. 1076 remains the public helpline; SANKET's IVR is a separate test integration. |
| Guides, language and installation | Citizen | One persistent Hindi/English switch, Help guide, install button, task videos with selectable captions and transcripts, and five mobile navigation shortcuts. Browser install uses the PWA manifest. | Verify accessibility, video playback on older iPhones, hardware Back and TalkBack. Android distribution needs the production HTTPS origin and signing configuration. |
| Complaint queue and review | Officer | `/dashboard`, `/dashboard/:id`: queue, filters, ticket lookup, review/override, duplicate clusters, routing evidence, translation, resolution quality, and audit history. | Finish language coverage of technical routing detail, test narrow screens, and validate scoped officer permissions before pilot. |
| Follow-ups and reporting | Officer or supervisor | `/loops` tracks follow-ups and runs sweeps; `/heatmap` shows coverage and spikes; `/briefing` presents summaries; queue provides backlog and disposal-quality views. | Define which districts, departments and actions a supervisor can access; verify escalations using a real operating schedule. |
| Routing, evaluation and demo | Administrator | `/admin` links to domain/version config, evaluation scorecards, simulation tools and QR poster generation. Domain activation, model-card metrics, stress evaluation, cost and health endpoints support operations. | Separate API authorization for operational admin and officer actions before exposing both workspaces in production. Restrict developer outbox and simulators to demo deployments. |
| Platform and processing | Operator | PostgreSQL/pgvector, migrations, redaction, retry/fallback paths, Sentinel and its LLM cross-check, append-only audit, privacy/erasure, rate limits, deployment and backups. | Make intake processing and provider session state durable across restarts, verify backup restore, and evaluate routing on independently reviewed data. |

### Priority for the pilot

1. Verify the citizen loop on an Android handset using two tickets, from filing by photo or voice through receipt, response, reopening and closure. Check the offline and permission-denied paths too.
2. Connect a production HTTPS deployment, then verify OTP and resolution messages over approved provider accounts. Test on one controlled district dataset before opening access.
3. Put role and department scopes on staff operations and validate the admin/officer boundary. Complete translation of model and analytics screens with the officers who will use them.
4. Measure routing and escalation on independently annotated cases before using the results to compare departments or select a wider rollout.

### Android build and release

`android/` packages the same PWA as a Trusted Web Activity so the Android build uses the browser's camera/file picker, microphone, speech, and link handling. It requires JDK 17, Gradle 8.13 and Android SDK platform 36 with build-tools 35.0.0. The [Android Gradle Plugin compatibility matrix](https://developer.android.com/build/releases/agp-8-13-0-release-notes) lists the supported toolchain.

For a local handset test, run the web frontend on `127.0.0.1:4412` and the demo API on `127.0.0.1:8412`. Set `VITE_API_BASE_URL=http://127.0.0.1:8412` for the frontend and `FRONTEND_ORIGIN=http://localhost:4412` for the API. With USB debugging enabled on the test device:

```powershell
gradle -p android :app:assembleDebug
adb reverse tcp:4412 tcp:4412
adb reverse tcp:8412 tcp:8412
adb install -r android/app/build/outputs/apk/debug/app-debug.apk
```

Open SANKET on the handset to use the local stack. The APK may display a browser bar on localhost. The manual `Android test APK` workflow builds and verifies the same debug variant.

For release, deploy the React app and real API to the chosen HTTPS origin, then build with `gradle -p android :app:assembleRelease -PsanketOrigin=https://your-live-host`. Use the team release key to sign the APK. Publish `/.well-known/assetlinks.json` on that origin for `in.sanket.citizendesk` and the release certificate fingerprint, then verify installation and fullscreen launch on a handset. Play distribution uses a signed app bundle and the Play app-signing certificate fingerprint. [Trusted Web Activity release guide](https://developer.chrome.com/docs/android/trusted-web-activity/quick-start/)
