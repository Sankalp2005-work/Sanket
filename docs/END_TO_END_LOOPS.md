# SANKET end to end: every citizen, every channel, every loop closed

**Written:** 8 Dec 2026 · **For:** the SANKET team (pitch, build plan, integration talks)
**Companions:** [COMPETITIVE_ANALYSIS.md](COMPETITIVE_ANALYSIS.md) ·
[PLAN_PHONE_MESSAGING_INDIA.md](PLAN_PHONE_MESSAGING_INDIA.md) · [ACTION_PLAN.md](ACTION_PLAN.md)

---

## 1. The idea in one paragraph

A complaint is a promise the government makes to one citizen. Today the promise is
"closed" when an officer types a reply. SANKET keeps it open until the citizen says it is
kept, **whatever way the citizen reached us**: a website, WhatsApp, a call from a basic
phone, or a helper at a Common Service Centre. Every complaint follows one state machine,
every state has an owner and a deadline, and every way out of a state is written down. No
complaint can silently stall, and none can be closed without the citizen's yes.

---

## 2. Who files complaints in UP, and what they can use

| Who | Share / evidence | Can use | Cannot use |
|---|---|---|---|
| **Smartphone users** (urban, young) | Women's internet use in UP was 30.6% in NFHS-5 (24.5% rural, 50.2% urban); one analysis of NFHS-6 reports about 70% | Website, WhatsApp, calls | — |
| **WhatsApp-only users** | The most common app on cheap smartphones; rarely open a government website | WhatsApp, text or voice notes | Websites, forms, OTP pages |
| **Basic-phone users** (no internet, often low literacy) | Most rural households keep at least one basic phone; 1076 itself is a voice service | Calls, keypad, listening | Any screen with text |
| **People without their own phone** | Only 46.5% of women in UP own a mobile phone they use themselves (NFHS-5; 42.4% rural) | A family member's phone, a CSC or Panchayat helper, Tehsil/Thana Samadhan Diwas | Anything that assumes "your registered number" |
| **People in danger** | Threats, harassment, floods, fallen live wires | 112 first, then 1076 | Waiting days for a routing decision |
| **Officers** (L1 to district) | Reply, transfer, close | Dashboard | — |
| **Supervisors** (HoD, DM, CM office) | Watch quality and delays | Dashboards, daily briefing | — |

What UP runs today: the 1076 call centre (500 seats, reported capacity of 80,000 inbound and
55,000 outbound calls a day), the Jansunwai portal, and CSC/Lokvani centres feeding IGRS.
After disposal there is a feedback step, and dissatisfied feedback is reported to go one level
above the officer who approved the disposal (sources in §10).

**Design consequence:** the loop cannot depend on a website, an OTP screen or a smartphone.
Every step must be possible **by voice on a basic phone**, and every step must allow **a
helper acting for the citizen**.

---

## 3. One loop, the same for everyone

```mermaid
flowchart LR
  A[Complaint arrives<br/>web · WhatsApp · call · CSC] --> B{Danger words?}
  B -- yes --> S[Safety hold<br/>112 advice · officer now · SLA 1 day]
  B -- no --> C{Two keys agree<br/>and confident?}
  C -- yes --> R[Routed to department<br/>deadline set]
  C -- no --> H[Officer review<br/>suggestion + reason]
  S --> R
  H --> R
  R --> D{Deadline passed?}
  D -- yes --> E[Escalated one level<br/>citizen told]
  E --> R
  D -- no --> F[Officer reports fixed<br/>reply checked for substance]
  F --> G{Citizen answers?<br/>web · WhatsApp 1/2 · keypad 1/2}
  G -- yes, fixed --> X[Closed by the citizen]
  G -- not fixed --> O[Reopened with reason]
  O --> R
  O -- second reopen --> E
  G -- no answer --> M[Reminders, then a human<br/>callback. Never auto-closed]
  M --> G
```

**Acknowledgement goes back on the channel the citizen used.** A caller hears the ticket's
digits read out twice, a WhatsApp user gets them as a message, and a web user sees them on
screen. Every receipt includes a **phone code**: the ticket number as digits only, so that
it can be typed on a keypad.

---

## 4. Every loop, and how it closes

"Built" means it runs in the demo today; "Built 8 Dec" was added in this round and is covered
by `backend/tests/test_loops.py` (20 tests) and section L of `scripts/e2e/api_check.py`.

| # | Loop | Trigger | What SANKET does | Closes when | Status |
|---|---|---|---|---|---|
| L1 | **Registration** | Any channel | One record, PII removed before any model; ticket + phone code sent back on the same channel | The citizen has the ticket number | Web/voice note/photo: Built. **Call (IVR) and WhatsApp registration: Built 8 Dec** |
| L2 | **Routing** | Every complaint | LLM + offline model must agree; otherwise an officer decides with suggestions | A department owns it | Built |
| L3 | **Safety** | Threats, harassment, floods, people trapped… | Never auto-routed; urgency 5, 1-day SLA; citizen told to call 112 on every channel | An officer takes it | Built |
| L4 | **Out of scope / wrong department** | Low confidence or officer transfer | Held with the reason; override needs a written reason and is audited | Right department owns it | Built (10 departments) |
| L5 | **Deadline missed** | SLA passed, no resolution | One level per SLA period overdue: department (L1) → district nodal officer (L2) → DM's office (L3) → state monitoring cell (L4); audited, citizen told. The clock restarts on reopen | Resolved, or at L4 | **Built 8 Dec** |
| L6 | **"Resolved" claim** | Officer submits reply | Integrity check flags copy-paste, promises, wrong topic, no specifics | A specific reply is sent to the citizen | Built |
| L7 | **Citizen verification** | Officer marked resolved | Ask on web, WhatsApp (1 = yes, 2 = no) or keypad on a call | The citizen answers | Web/WhatsApp: Built. **Keypad answer on a phone call: Built 8 Dec** |
| L8 | **Citizen silent** | No answer after a fix | Reminders at day 2 and 4 (WhatsApp; a voice call with a keypad answer for phone/CSC filers); at day 7, or at once if no number is reachable, a **human callback is queued** for 1076. Never auto-closed | The citizen answers, or a 1076 agent records the answer | **Built 8 Dec** |
| L9 | **Reopen** | "Not fixed" + reason | Back to the department with the reason; a second reopen escalates one level | A later fix is confirmed | Reopen: Built. **Escalation on the second reopen: Built 8 Dec** |
| L10 | **Status questions** | "What happened to my complaint?" | Sahayak answers on web voice, WhatsApp or a phone call, any hour, from public facts only | Answered without an agent | Built |
| L11 | **Extra details** | The citizen adds a landmark or a count | Redacted, added for the officer, audited; needs a verified number when OTP is on | Officer sees it | Built |
| L12 | **Who is the citizen?** | Any action that changes the ticket | The number given at filing (or the first verified one) owns the complaint; OTP on WhatsApp; caller ID on calls | Only the owner can confirm or reopen | Built. **Number captured at filing (CSC/web): Built 8 Dec** |
| L13 | **Opt-out** | STOP | No more messages, audited | — | Built |
| L14 | **Same problem, many citizens** | Duplicate cluster | Cluster shown to officers; one fix should ask every member | Every member answered | Clustering: Built. Asking every member: planned |
| L15 | **Officer asks the citizen something** | Missing detail | Question sent on the citizen's channel; the answer is attached | Answer received | Planned |
| L16 | **The system learns** | Overrides, reopens, flags | Override → training example; reopen rate and flagged replies per department on dashboards | Next model version is not worse on the evaluation | Dashboards: Built. Retraining from overrides: planned |

---

## 5. Each type of citizen, start to finish

| Step | Smartphone | WhatsApp only | Basic phone (call) | No own phone (helper) |
|---|---|---|---|---|
| **Register** | Web form: text, voice or photo | Message the problem → "1 = register" | Call → press 1 → speak the problem → say the place → press 1 to confirm | CSC/Panchayat helper uses the web form and enters a family number |
| **Receipt** | Screen: ticket + phone code | Message: ticket + phone code | Heard twice; message too if the number has WhatsApp | Printed/written slip; message to the family number |
| **Track** | `/track` page, Sahayak voice | "STATUS", or ask in their own words | Call → recognised by number → ask by voice | Helper's `/track`, or a call from any phone with the phone code |
| **Updates** | WhatsApp (verified number) | Automatic messages | A call asking "fixed? 1 / 2" after the department resolves it; WhatsApp too if they have it | Receipt to the family number; updates once that number replies START or calls in |
| **Confirm or reopen** | Yes/No after a WhatsApp code | Reply 1 or 2 | Keypad 1 or 2 during a call | Any of the above from the family number |
| **If nothing happens** | Escalation and reminders reach them on WhatsApp | Same | Reminder calls (with Twilio), then a human callback | Messages to the family number, then a human callback |

---

## 6. Where SANKET stands against what exists

| | UP IGRS / 1076 | CPGRAMS + IGMS 2.0 | Samadhan Didi | Chhattisgarh 1076 on WhatsApp | **SANKET** |
|---|---|---|---|---|---|
| Channels | Call centre, portal, CSC | Portal, app | Voice chatbot | Phone, WhatsApp | **Web, WhatsApp, IVR call, CSC helper, one loop for all** |
| AI routing | Manual (reported) | AI categorisation | Classifier | — | **Two independent models must agree; abstains with reasons** |
| Works without internet/LLM | n/a | — | — | — | **Offline model, ₹0** |
| Checks the officer's reply | Reportedly flags generic replies | — | — | — | **Integrity check before the citizen sees it** |
| Who closes | Officer, then a feedback call | Officer; appeal | — | — | **Only the citizen, enforced by a test on the code** |
| Silent citizen | Feedback call | — | — | — | **Reminders, then a human callback, never auto-close** |
| Safety complaints | Call centre judgement | — | — | — | **Never auto-routed, 112 advice on every channel** |
| Honest numbers | — | — | — | — | **Calibration, hard-case set with misses, published on `/eval`** |
| Languages | Hindi call centre | 22 via Bhashini (Samadhan Didi) | 22 via Bhashini | Hindi | Hindi, Awadhi, Bhojpuri, Hinglish, English; **Bhashini is a gap** |

**Our USP in one line:** *"Every complaint, from any phone, stays open until the citizen
says it is fixed, and no single AI or officer can route or close it alone."*

### How to be clearly better than each
1. **Against IGRS:** we do not replace it. We cut 1076 agent time per call (AI triage), cut
   outbound feedback calls (WhatsApp/keypad confirmation first, humans only for the silent
   ones), and catch generic replies **before** they reach the citizen.
2. **Against CPGRAMS/IGMS:** they categorise; we close. Measured abstention plus citizen-only
   closure is what they lack. Say it with the live demo, not adjectives.
3. **Against Samadhan Didi:** they have 22 languages, we have a working loop after filing.
   Adding Bhashini behind our existing speech interface is a partnership item (see the ROADMAP).
4. **Against other hackathon teams:** most stop at "classify + dashboard". Show the whole
   loop live in 3 minutes, on three channels, including a basic-phone call.

---

## 7. How UP can adopt it (integration path)

SANKET sits **beside** IGRS, not instead of it.

| Stage | What connects | Who | Time |
|---|---|---|---|
| **1. Agent copilot** | 1076 agents paste or dictate the complaint into SANKET's triage preview; the agent still files in IGRS | UPDESCO/1076 operator | Weeks (no API needed) |
| **2. Shadow pilot** | Read-only feed of new IGRS complaints for 2 districts; SANKET suggests, officers decide; compare misroutes, reopen rate and time to close | IGRS team (NIC), 2 DMs | 2–3 months |
| **3. Write-back** | IGRS API: SANKET's routing and integrity check go into IGRS; IGRS reference number shown to the citizen | NIC + UPDESCO | 3–6 months |
| **4. Channels** | Verified WhatsApp Business number, 1076 IVR menu option "press 9 for the AI assistant", DLT SMS | UPDESCO + telecom provider | Parallel to stage 3 |
| **5. Scale** | All departments as YAML files; State Data Centre deployment; NIC SSO for officers | IT & Electronics Dept | 6–12 months |

**What the government must provide:** anonymised historical complaints with resolutions,
the department/officer matrix, an IGRS read API, State Data Centre hosting, approval for the
WhatsApp and SMS sender IDs, and a DPDP-compliant consent notice.

**KPIs to promise for the pilot:** share of complaints auto-routed correctly, transfer-return
loops avoided, share of generic replies caught, reopen rate, median days to citizen-confirmed
closure, share of feedback collected without an outbound agent call.

---

## 8. How to present it (6 minutes)

1. **The problem (30 s):** "98% disposal is reported. But who said it was fixed? The officer."
2. **Three citizens, one loop (3 min, live):**
   - **Ramdulari, basic phone.** She calls, stays silent at the menu (it just asks her to speak), describes the problem in Hindi, presses 1; the phone code is read back twice. Days later SANKET calls her: "1 = fixed, 2 = not fixed". *(Real Twilio call, or the `/demo/phone` simulator, which drives the same webhooks.)*
   - **Sunil, WhatsApp.** He sends "handpump kharab hai" and gets a ticket. The officer resolves it with a generic reply, which is flagged. The officer writes a real reply, Sunil gets "1 = yes, 2 = no", replies 2, and the complaint reopens.
   - **Priya, website.** She reports harassment on the way to school. It is held for an officer at once, and she sees "call 112".
3. **Why you can trust it (1 min):** two keys, abstention, the hard-case set with misses, citizen-only closure (show the test).
4. **Nothing is left hanging (30 s):** on `/loops`, pick "+5 days" and "Run sweep now" → overdue complaints escalate, silent citizens get reminders, then go to the human callback list; the by-channel table shows phone, WhatsApp and CSC complaints closing the same loop.
5. **How UP adopts it (30 s):** agent copilot → two-district shadow pilot → IGRS write-back.
6. **Close (15 s):** the one-line USP.

**Do not claim:** 22 languages, real-world accuracy (our data is synthetic), live 1076
integration, or that phone speech recognition handles Awadhi/Bhojpuri well (Twilio's hi-IN
recogniser is untested on real dialect calls; the read-back and keypad confirmation exist
for that reason).

---

## 9. What this round built (8 Dec): status

All six items are built and tested. 206 backend tests, 102/102 live API checks and 35/35
browser checks pass.

| # | Item | Where | Notes |
|---|---|---|---|
| 1 | **Register by phone call (IVR):** press 1 *or just stay silent*, speak the problem, say the place if missing, hear it read back, press 1; the phone code is read twice; WhatsApp receipt if possible | `backend/app/api/voice.py` (`/voice/twilio/new/*`), `services/registration.py` | No key pressed at the read-back: filed anyway and flagged `phone_registration_unconfirmed`, so nothing is lost. Twilio retries do not file twice |
| 2 | **Register on WhatsApp:** describe the problem → place asked if missing → "1 = register"; "NEW" for linked users; 112 advice first for safety cases | `services/whatsapp_bot.py` | The sender's number is verified by the message itself |
| 3 | **Number at filing** (web form or CSC helper) with consent; WhatsApp receipt with "reply START <ticket>"; the number claims the complaint until verified by OTP, a message, or a call from it | `api/intake.py`, `components/FilingContactFields.tsx`, `contact_vault.owner_contact` | Unverified numbers get only the receipt, never updates |
| 4 | **Loop watchdog:** escalation per SLA period (L2 → L3 → L4), at once on a second reopen, reminders (WhatsApp + voice call), then the callback list. Idempotent, audited as `loop_watchdog`, never closes | `services/loop_watchdog.py`, `POST /ops/loop-sweep` | `LOOP_SWEEP_INTERVAL_MINUTES` schedules it; `simulate_days` (demo mode only) shows days passing |
| 5 | **Keypad confirmation:** a caller (or a reminder call) with a resolved complaint presses 1 or 2, then a reason | `/voice/twilio/feedback` | Same `apply_citizen_feedback` as web and WhatsApp; only the owning number may answer |
| 6 | **Loop health** page: overdue, escalated by level, awaiting the citizen, callback list, by channel | `GET /ops/loop-health`, `/loops` | Screenshot: `docs/screenshots/14_loop_health.jpg` |
| + | **Phone simulator** in the browser for the demo, through the real IVR webhooks | `/demo/phone` | Screenshot: `docs/screenshots/13_phone_line_simulator.jpg` |
| + | **Helpline lookup** by ticket or phone code in the officer queue; escalation level on the citizen's track page | `GET /grievances?ticket=`, dashboard, `/track` | |
| + | **India stack:** Bhashini / Sarvam speech and translation (officer "Translate to English"), Hindi SMS from DLT templates for phone/CSC/web filers, DPDP notice at `/privacy`, "Delete my number", 90-day erasure, IST everywhere | `services/indic_stack.py`, `services/sms.py`, `api/india.py` | Set-up and what is verified: `docs/INDIA_STACK.md`. Screenshot: `docs/screenshots/15_privacy_notice.jpg` |

**Still open:** L14 (ask every member of a duplicate cluster), L15 (officer asks the citizen a
question), automatic retraining from overrides, SMS for numbers with neither WhatsApp nor a
reachable voice line, and a real 1076 telephony/IGRS integration.

---

## 10. Sources

- NFHS-5 Uttar Pradesh factsheet (women's phone ownership 46.5%): https://data.opencity.in/dataset/530ee93a-d24c-43df-b90b-272a067d5a4e/resource/f8095b22-bb15-470f-a0a8-6d21b982aa8a/download/uttar_pradesh-nhfs.pdf
- Analysis of NFHS-5 phone and internet use by area: https://www.ijfmr.com/papers/2026/6/91813.pdf
- The News Minute, women's internet use (NFHS-6 analysis): https://www.thenewsminute.com/news/womens-internet-use-nearly-doubles-but-access-gaps-remain
- UPITE, CM Helpline 1076: https://upite.gov.in/Pages/cmhelpline.aspx
- Elets eGov, 1076 call volumes: https://egov.eletsonline.com/2020/12/cm-helpline-posed-effective-grievance-redressal-amidst-covid-alok-kumar-ias/
- IGRS Government Order: https://jansunwai.up.nic.in/resources/pdf/IGRSGO/IGRSSHASANADESH.PDF
- Jansunwai process guide (feedback window, escalation; secondary): https://anantamias.com/jansunwai-up/
- PIB, CSC grievance volumes (national report): https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/oct/doc20251010662201.pdf
- The Print, Chhattisgarh CM Helpline 1076 with WhatsApp: https://theprint.in/india/cm-helpline-1076-launched-in-chhattisgarh/2955451/
- Competitor sources: [COMPETITIVE_ANALYSIS.md](COMPETITIVE_ANALYSIS.md#sources)

Figures from secondary sources (call volumes, the feedback window, the escalation rule) are
reported as found and should be checked against the official orders before being quoted.
