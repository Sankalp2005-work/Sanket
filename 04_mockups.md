# SANKET — UI Screens (as built)

These are screenshots of the running application, captured by the automated UI test
(`scripts/e2e/ui_check.py`, headless Edge) on 8 Dec 2026 with the seeded demo data and no LLM key, so
classification is done by the offline Sentinel. Ticket numbers in the images are test tickets.

**Design system** (`frontend/src/styles/tokens.css`): a light, paper-toned government palette. Canvas `#e6e3dc`, surfaces `#f4f2ec`, primary accent maroon `#6e0d25`, text `#171415`. Status colours: auto-routed green `#146c43`, human review violet `#5b21b6`, awaiting citizen teal `#0f766e`, reopened red `#b42318`. Type: Plus Jakarta Sans for the interface, Devanagari text rendered at the same size as Latin, JetBrains Mono for ticket IDs, confidences and costs. Inline styles over CSS variables, no CSS framework; reusable components are documented in `frontend/COMPONENTS.md`.

---

## Screen 1: Intake with live AI triage (`/intake`)

**Purpose:** a citizen or 1076 operator submits text, a voice note or a photo, and sees, before submitting, how SANKET reads it.

![Live triage while typing](docs/screenshots/01_intake_live_triage.jpg)

- **Tabs:** Text, Voice Note, Civic Photo (Vision); language auto-detect (Devanagari / Latin).
- **Live AI triage panel** (re-analysed 350 ms after typing stops, nothing stored):
  - decision banner: *Would auto-route* or *Would go to human review*, with the reason;
  - **confidence gate meter**: the weakest critical field against the threshold line (0.85 / 0.78 here);
  - department probability bars (top three);
  - district (here *Lucknow, inferred from block Chinhat, 0.85*), category, urgency with SLA, and **PII redacted** (*1 phone*);
  - **evidence chips:** each word's share of the evidence for the department.

![Prompt-injection guard in the live panel](docs/screenshots/02_intake_injection_guard.jpg)

- **Injection guard:** text addressed to the AI triggers a red line, the gate drops to 0.20 and the decision becomes human review. The department bars still show the real complaint (Jal Nigam).

![Voice tab: browser dictation](docs/screenshots/09_intake_voice_dictation.jpg)

- **Voice Note:** *Speak your complaint* uses the browser's speech service (no ASR key); the words appear in an editable box, the same live triage runs on them, and a note says whether the text is the recogniser's (with its confidence) or corrected by the citizen. An audio clip can still be recorded or uploaded for server-side Whisper.

---

## Screen 2: Officer queue and disposal quality (`/dashboard`)

![Officer queue with disposal-quality panel](docs/screenshots/03_dashboard_disposal_quality.jpg)

- **Disposal quality · is "resolved" really resolved?** Replies graded, flagged share, copy-paste stock replies, reopened by citizens, average integrity; expandable per-department detail and the most repeated replies. (Seeded replies are synthetic.)
- **Filters:** department, district (current names, e.g. Prayagraj), status (including *Awaiting Citizen* and *Reopened*), urgency range, date range (Indian calendar days); **Show Abstained First** on by default.
- **Queue rows:** input mode (TXT / VOX / IMG), ticket ID, language, redacted snippet, department and district, urgency badge, confidence bar, status chip, *Inspect* and *Full View*.

---

## Screen 3: Ticket detail and closing the loop (`/dashboard/:id`)

![Officer reply flagged](docs/screenshots/04_officer_reply_flagged.jpg)

- **Top:** ticket, urgency and status chips, redacted text, the routing or abstention explanation, department, category, district, block, SLA, per-field confidence bars.
- **Second key · independent explanation:** how the offline Sentinel reads the stored text, its own gate decision, department bars and evidence chips.
- **Human override:** department and district selectors; **Save Override** stays disabled until a mandatory reason is chosen.
- **Close the loop:** the officer writes what was done. The integrity meter updates while typing. A stock reply (*"Your complaint has been resolved"*) scores 0 with stated flags, and **Send** stays disabled unless the officer ticks an acknowledgement, which is audited.

![Officer reply specific](docs/screenshots/05_officer_reply_specific.jpg)

- A specific reply (action, date, official, reference, photo, place) scores 100/100 and lists its strengths. *Send reply and ask citizen to confirm* sets the status to **Awaiting Citizen**.
- **Immutable audit history** at the bottom: every step with actor, model version, confidence and reason.

---

## Screen 4: Public tracking (`/track/:ticket`)

![Closed by the citizen](docs/screenshots/06_track_closed_by_citizen.jpg)

- No login and no personal data: no complaint text, name or phone.
- **Stage** in Hindi first, then English; department, district, category, filed date, **due date** (and a *past the deadline* badge when overdue).
- **Timeline:** received → sent to the department → department reported it resolved → reopened on your feedback → … → closed after your confirmation.
- **Department's reply**, then *"क्या आपकी समस्या हल हो गई? · Is your problem solved?"*: **Yes** closes the complaint; **No** asks for a reason (no one visited, problem still there, …) and an optional comment (redacted), and reopens it.

## Screen 4b: Sahayak 24×7, the citizen's AI helpline (`/sahayak/:ticket`)

![Sahayak voice call about a complaint](docs/screenshots/10_sahayak_call.jpg)

- Opened from the receipt (*"AI सहायक से बात करें"*) or the tracking page; or enter the ticket number on `/sahayak`. No login and no phone number.
- **Call view:** animated voice indicator, status (*speaking / listening / thinking*), call timer, and an engine badge (the AI model, or *Offline engine*).
- The assistant greets in Hindi, speaks each reply aloud and listens again (hands-free); tapping **Speak** while it talks interrupts it. Language toggle हिंदी / English, voice on/off, suggestion chips, and a text box for typing.
- Details the citizen adds show *"✓ अधिकारी के लिए जोड़ा गया · Added for the officer"*; the officer sees them in the ticket's audit timeline. Ending the call shows how many details reached the officer.
- A standing note says it is an AI assistant and not to share Aadhaar, phone numbers or OTPs.

---

## Screen 5: Evaluation and trust layer (`/eval`)

![Evaluation scorecard and trust layer](docs/screenshots/07_eval_trust_layer.jpg)

- **Header:** live cost and telemetry meter; run number, gold-set size and provenance (`synthetic_stratified_150`); *About this run* states which engine produced the numbers.
- **Headline cards:** top-1 and top-3 against the keyword baseline, coverage at ≥ 95% precision with the configured threshold's coverage and precision, urgency MAE, cluster purity, p95 latency, ₹ per 1,000.
- **Trust layer:** which engine decided each case; **reliability diagram with ECE**; **coverage vs precision by threshold** with the configured threshold marked; offline Sentinel card (with its model card); dual-key card (agreement, vetoes, LLM accuracy when vetoed; needs an LLM key); **adversarial stress set** card with the keyword baseline on the same cases and every miss listed.
- **Equity tables:** per language and per district, with baseline top-1, coverage and precision on routed cases.

---

## Screen 6: District heatmap, spikes and Hindi briefing (`/heatmap`, `/briefing`)

![Heatmap, spikes, backlog and briefing](docs/screenshots/08_heatmap.jpg)

- **Spike alerts:** a category crossing the YAML threshold in 48 hours in one district, with the department.
- **75-district choropleth** (offline GeoJSON) and a district grid; selecting a district lists its open issues with urgency and status and links to *Inspect & Override*.
- **Top 5 categories** for the last 7 days, and the **open department backlog** stacked by status (auto-routed, awaiting citizen, human review, overridden, pending, reopened).
- **दैनिक समीक्षा, Hindi daily briefing:** five lines generated from SQL facts. With an LLM key it is written by the model and every number is checked against the facts (otherwise a template is used); *Verify Source Facts* shows the underlying counts.

---

## Also built
- **`/admin/domain`:** upload and validate a YAML adapter, activate it live (1076 ↔ UP Tourism); the Sentinel retrains automatically.
- **`/briefing`:** the Hindi briefing on its own page.
- **Landing page `/`:** live counts and entry points.
