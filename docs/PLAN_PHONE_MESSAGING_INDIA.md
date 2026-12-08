# SANKET — Plan: phone line, messaging, OTP, AI queue and retraining (India)

Plan only: nothing here is built yet. It covers the five roadmap items, "multiple routing"
(calls, AI providers and complaints), and what Indian numbers and Indian rules require.
Prices and timelines are indicative (December 2026) and must be confirmed with each provider.

---

## 1. The short version

| Phase | Weeks | What ships | Blocked on |
|---|---|---|---|
| **0. Paperwork** (start now, runs in parallel) | 1–3 | Legal entity chosen; DLT entity, SMS header and templates; WhatsApp Business verification; telephony KYC | Who registers (see §9) |
| **1. Foundations** | 1–2 | Citizen contact vault + consent, Redis job queue, notification service, numeric ticket numbers | Nothing |
| **2. AI queue + routing** | 1–2 | Token-budget scheduler, provider routing, priorities | Phase 1 |
| **3. OTP** | 1 | OTP on confirm/reopen/add-detail (SMS + WhatsApp), caller-ID on the phone line | DLT templates (SMS) |
| **4. Phone line** | 2–3 | Indian number → IVR → Sahayak voice agent (via Senova), voice intake of new complaints, human hand-off | Telephony number + KYC |
| **5. Status updates** | 1 | Opt-in WhatsApp/SMS on routed, overdue, resolved, closed | WhatsApp templates, DLT templates |
| **6. Retraining** | 1–2 | Weekly Sentinel retraining from officer decisions, gated by evaluation, shadow mode, rollback | Override volume |

About 8–10 weeks of engineering for a district pilot, with paperwork started on day 1. Taking over
the real **1076** short code is a separate government step (§4.6).

**For the hackathon demo (no registrations needed):** Meta's WhatsApp Cloud API **test number**
(free; messages up to 5 verified recipients), a trial number from an Indian cloud-telephony
provider or Twilio for the call, and OTP over that WhatsApp test number. The production plan
below replaces each of these.

---

## 2. Foundations (needed by items 1, 3 and 5)

### 2.1 Citizen contact vault (new; today SANKET stores no phone number)
SANKET redacts phone numbers from complaint text on purpose. OTP and updates need the number, so
it gets its own place, separate from complaints:

- Table `citizen_contacts`: `ticket_id`, mobile **encrypted** (application-level key, from a key
  vault; never in logs), a keyed hash for lookup (caller ID → tickets), masked form `98XXXXX210`
  for display, `channel_prefs` (sms / whatsapp / none), consent record (text shown, version,
  time, channel), `opted_out_at`.
- The number never enters complaint text, prompts, traces, embeddings or the audit log (the audit
  log records "contact added/consent given", not the number).
- Indian mobile validation: `+91` + 10 digits starting 6–9; normalise to E.164 (`+91XXXXXXXXXX`).
- Collected at intake as an **optional** field with a consent checkbox in Hindi and English
  ("Send OTPs and status updates about this complaint to this number"), and automatically on the
  phone line from caller ID (with a spoken consent prompt for updates).
- Retention: delete or anonymise the number N days after the ticket closes (policy decided with
  the department; DPDP, §8).

### 2.2 Job queue
Redis (already in `docker-compose.yml`) + a worker process (RQ or arq). It moves intake AI work,
notifications and retraining out of FastAPI background tasks. It also carries the AI scheduler (§3).

### 2.3 Notification service
One module with pluggable channels (`sms`, `whatsapp`, later `voice`). It renders a **registered
template** with variables, sends it, stores the delivery receipt, retries with backoff, and
honours opt-out. No AI-written text goes to citizens: only fixed templates (this keeps our
responsible-AI rule).

### 2.4 Numeric ticket numbers (needed for the phone keypad)
New tickets look like `SANKET-2026-4CA820`: the letters cannot be typed on a phone keypad, and
spoken letters are recognised badly. Add a **numeric alias** (e.g. 8 digits, with a check digit
so typos are caught) shown on the receipt and read out on calls. Keep the current ID as the
primary key.

---

## 3. Item 2: AI scheduler and multi-provider routing

**Problem seen live:** Groq's free tier allows ~8,000 tokens/minute per model; intake, Sahayak and
briefings compete for it, and under bursts most decisions fall back to the offline engine.

**Design:**
- **Token bucket per (provider, model)**, refilled from the provider's own headers
  (`x-ratelimit-remaining-tokens`, `x-ratelimit-reset-tokens`), not guesses.
- **Priorities:** P0 live calls (Sahayak web and phone) get a reserved share (e.g. 30%) and never
  queue; P1 urgent complaints (urgency 4–5); P2 other complaints; P3 batch (briefing, evaluation,
  retraining labels). P3 runs only in spare capacity.
- **Routing chain per task, with circuit breakers:** primary model → fallback model (separate
  budget) → second provider → offline Sentinel/templates. A provider with repeated errors is
  skipped for a cool-down period.
- **Deadline per task:** a complaint waits at most N seconds for the LLM, then the offline
  engine decides (already the behaviour, now centralised). A live call turn has a ~2 s budget.
- **Visibility:** queue depth, wait time, fallback rate and tokens per minute on the cost meter;
  alert when the fallback rate passes a threshold.
- **Production hosting:** `gpt-oss-120b` is open-weight, so the same model can run on GPUs in
  India (state data centre, MeitY-empanelled cloud, or IndiaAI compute) and become one more
  provider in the chain, with no prompt changes. Indian LLM providers can be added the same way.

---

## 4. Item 1: Sahayak on the phone line (and multiple call routing)

### 4.1 Architecture
```
Caller (any phone)
  → Indian number (toll-free 1800 / 10-digit virtual / later 1076)
  → Indian telephony provider (cloud telephony with audio streaming, or SIP trunk)
  → Senova voice gateway (FusionPBX + media stream, Deepgram STT, Hindi TTS, barge-in)
  → SANKET APIs:  /sahayak/{ticket}/start | /turn      (status, next steps, add detail)
                  /grievances/voice-transcript          (new complaint by phone)
                  phone-lookup by caller ID (hashed)    (find the caller's open tickets)
```
Senova already does the hard real-time parts (streaming, turn-taking, interruptions). The change on
the Senova side is small: an adapter that sends each user turn to SANKET instead of to Senova's own
prompt, and speaks SANKET's reply. SANKET keeps grounding, redaction, the injection guard and the
audit log, so web and phone behave the same.

### 4.2 Call flow ("multiple routing")
1. **Greeting + language:** "हिंदी के लिए 1, English के लिए 2" (or detect from the first words).
   Disclosure: "यह कॉल AI सहायक से है और रिकॉर्ड हो सकती है।"
2. **Identify the caller:** caller ID matches the stored hash → "आपकी शिकायत … के बारे में बात
   करें?" If there are several open tickets, list the last 2 by department. No match → ask for the
   numeric ticket number on the keypad.
3. **Route by intent:**
   - status / by when / what next / add detail → **Sahayak**;
   - new complaint → **voice intake**: the caller speaks, Sahayak reads back a short summary for
     confirmation, the transcript goes through the normal SANKET pipeline, and the ticket number is
     read out twice and sent by SMS/WhatsApp (if they consent);
   - confirm or reopen → allowed on the call when caller ID matches the ticket's number,
     otherwise OTP (§5);
   - "अधिकारी से बात" / emergency words → **human hand-off** (step 4).
4. **Human hand-off (skill-based routing):** transfer over SIP to the right queue by language and
   department (1076 agents, or a department helpline), with a screen-pop of the ticket (no
   complaint text spoken aloud). If no agent is free: offer a callback slot, and tell the caller
   the ticket is flagged for a callback. Emergencies: "तुरंत खतरा हो तो 112 पर कॉल करें" and an
   immediate transfer where the provider allows it.
5. **Multiple numbers:** one statewide number first. Optional district numbers (one DID per
   district) give district context automatically. Overflow from busy human queues can go to
   Sahayak instead of a busy tone.
6. **Limits:** maximum concurrent AI calls (Senova `MAX_CONCURRENT_CALLS`) sized to the P0 token
   reserve; beyond that, a queue message or a human queue.

### 4.3 Voice quality for Hindi
- **STT:** Deepgram's Hindi models (already in Senova), or an Indian provider / self-hosted
  IndicConformer for data-in-India.
- **TTS:** a natural Hindi voice: Indian providers (e.g. Sarvam), Azure `hi-IN` neural voices, or
  Google `hi-IN`. Pick by latency, voice quality on 8 kHz phone audio, and where data is processed.
- **Latency target:** ≤ 2 s from end of speech to start of reply: streaming STT, streaming LLM,
  speak the first sentence while generating the rest.

### 4.4 What Indian numbers and rules require (voice)
- **Use an Indian licensed telephony provider** for Indian numbers and PSTN calls: cloud telephony
  with real-time audio streaming (for example Exotel, Ozonetel or Knowlarity; check each one's
  current bidirectional streaming support), or an enterprise **SIP trunk** from Tata Tele
  Business, Airtel or Jio into FusionPBX. Twilio is fine for the demo, but Indian numbers there come
  with KYC and calling restrictions, so it is not the production route.
- **KYC:** company documents (GST, PAN, certificate of incorporation, authorised signatory) or a
  government department's authorisation letter. SIP trunks usually also need a registered premise
  / static IP in India.
- **Do not mix internet calling with the PSTN illegally:** route PSTN calls through the licensed
  provider; do not bridge internet VoIP to Indian PSTN yourself (toll-bypass rules).
- **OSP registration** for contact centres was removed by DoT's 2020–21 guidelines; confirm that
  nothing else applies to the hosting setup.
- **Number types:** toll-free `1800-…` (free for callers; the owner pays per minute: best for
  citizens), or a 10-digit virtual number (cheapest for a pilot). **Outbound** service calls by
  government and regulated entities are moving to the **160-series** numbers. Only relevant if
  SANKET ever calls citizens; this plan stays inbound.
- **Recording:** announce it at the start of the call. Store recordings in India, encrypted, with a
  retention period. Do not record by default if it is not needed (Sahayak needs only transcripts).

### 4.5 Rough pilot cost (one district, ~10,000 calls/month, ~2 min each)
Toll-free number rental + ~20,000 minutes, STT + TTS, LLM turns. Expect **tens of thousands of
rupees a month** in total. Get quotes from two telephony providers; per-minute rates vary by
volume and number type.

### 4.6 Moving to the real 1076
1076 is a government short code run by the UP CM Helpline's contact centre. SANKET does not take
it over: the department adds an IVR option ("शिकायत की स्थिति जानने के लिए 2 दबाएँ") that
transfers over SIP to Sahayak, and adds SANKET to the agents' screens. This needs the CM Office / IT
department's approval, the contact-centre vendor's cooperation, and a security audit (CERT-In
empanelled auditor).

---

## 5. Item 3: OTP before citizen actions

| Action | Web (`/track`, `/sahayak`) | Phone line |
|---|---|---|
| View status, ask questions | No OTP (public, PII-free, as today) | No OTP |
| Add a detail for the officer | OTP | Caller ID matches the ticket's number → allowed; else OTP |
| Confirm (close) / reopen | OTP | Caller ID match + spoken confirmation; else OTP |

- 6-digit OTP, valid 5 minutes, stored only as a hash, 3 attempts, 30 s resend cooldown,
  at most ~5 OTPs per number per day; every OTP sent/verified/failed goes to the audit log
  (without the number).
- **Channels:** SMS (DLT-registered OTP template) and WhatsApp authentication template; the
  citizen picks. Fall back to the other channel if delivery fails.
- Tickets without a stored number keep today's behaviour, marked "unverified" in the audit log
  and on the officer's screen, so officers can weigh them.
- Indian SMS requirements: §7.

---

## 6. Item 5: opt-in status updates (WhatsApp / SMS)

- **Opt-in** at intake (checkbox), on the call (spoken yes), or by the citizen messaging the
  WhatsApp number first. Every message carries "STOP to unsubscribe" (SMS) or an opt-out button
  (WhatsApp).
- **Events and templates** (Hindi first, English second; fixed text with variables):
  1. *Routed:* "आपकी शिकायत (…{ticket}) {department} को भेजी गई है। समय-सीमा: {due date}।
     स्थिति: {link}"
  2. *Overdue:* "समय-सीमा पार हो गई है; शिकायत आगे बढ़ाई गई है।" (only once escalation exists)
  3. *Resolved:* "विभाग ने समाधान की सूचना दी है। क्या समस्या हल हुई? {link}" (with WhatsApp
     quick-reply buttons हाँ / नहीं → OTP-free when sent to the verified number on file)
  4. *Closed:* thank-you message.
- **No AI text** in these messages. Sahayak stays available through the link and the phone number.
- **Quiet hours:** no non-urgent messages 9 pm–8 am.
- **WhatsApp requirements:** WhatsApp Business Platform (Meta Cloud API directly, or a Business
  Solution Provider such as Gupshup or Karix); Meta Business verification of the entity; a phone
  number not used on the WhatsApp app; display-name approval; templates approved per category:
  **utility** for status updates, **authentication** for OTP. India pricing is per delivered
  template message and is low for utility/authentication (currently around ₹0.12 each; check
  Meta's rate card). Replies the citizen starts open a free 24-hour service window.
- **Two-way WhatsApp later:** the same pipeline can take complaints on WhatsApp (text, voice notes,
  photos), which suits UC-3's "every channel" goal.

---

## 7. What Indian SMS requires (for OTP and updates)

Under TRAI's commercial communication rules (TCCCPR 2018) every business/government SMS goes
through **DLT**:

1. **Entity registration** (Principal Entity ID) on one operator's DLT portal (Jio, Airtel, Vi or
   BSNL; valid across all). Government departments register in the government category. One-time
   fee of a few thousand rupees; a few working days.
2. **Header (sender ID)** registration, e.g. `UPSNKT` (6 characters), transactional/service type.
3. **Content templates** with variables, each approved: OTP (service-implicit), status updates
   (service-implicit), with the exact Hindi and English text.
4. **URL whitelisting:** since late 2024, links inside SMS must be whitelisted, or the SMS is
   blocked. Whitelist the `/track` domain and keep links short and fixed.
5. **An SMS gateway/aggregator** that maps your header and templates (most cloud-telephony
   providers also offer this). Transactional/service SMS is allowed even to DND numbers.

Typical cost: a few paise to ~₹0.25 per SMS at pilot volumes.

---

## 8. Data protection and government hosting

- **DPDP Act 2023 and DPDP Rules 2025:** a clear consent notice for the phone number, recordings
  and updates (Hindi and English), purpose limitation, retention and deletion, a way to withdraw
  consent and to ask for data, and breach reporting. The Rules phase in, so check which
  obligations apply on the pilot's date.
- **CERT-In directions (2022):** keep system logs for 180 days in India; report incidents within
  6 hours.
- **Hosting:** government data in the UP State Data Centre or a MeitY-empanelled cloud. Voice and
  LLM processing in India for production (see §3 on hosting `gpt-oss` in India).
- **Security audit** by a CERT-In empanelled auditor before go-live; VAPT on the phone and
  messaging endpoints (OTP brute force, caller-ID spoofing, webhook signature checks).
- **Caller ID is not proof.** It can be spoofed, so caller-ID trust is limited to low-risk actions
  (adding a detail, confirm/reopen with an audit trail), never to anything that reveals personal
  data. SANKET does not reveal personal data on calls anyway.

---

## 9. Item 4: weekly retraining from officer decisions (gated)

- **Training signals:** (a) officer overrides (department/district, with their mandatory reason);
  (b) routes the citizen confirmed by closing the complaint; (c) not: abstained tickets without a
  human decision, injection-flagged texts, tickets reopened as "wrong department" until re-routed.
- **Weekly job:** build a candidate dataset = YAML examples + new labelled complaints (redacted
  text only). Retrain the Sentinel (seconds). Evaluate on the **frozen** gold set, the stress set
  and every language and district slice.
- **Promotion gate:** promote only if no slice drops more than a set tolerance (e.g. 1 point),
  stress-set safety stays at 100% (out-of-scope and injections held), and precision on
  auto-routed stays ≥ the current model. Otherwise the candidate is rejected and the report says why.
- **Shadow week:** the candidate runs alongside the live model without deciding; compare
  agreement, then promote.
- **Approval and rollback:** a supervisor approves promotion (two-person rule); models are
  versioned in the database with their evaluation; one-click rollback; audit entries
  `model_promoted` / `model_rejected` / `model_rolled_back`.
- **Poisoning guard:** only authenticated officers' decisions count; cap each officer's share of
  new examples; supervisors review a random sample; the stress set is never used for training.
- **Requires** NIC SSO / officer login (already on the roadmap) so every label has an accountable
  author.

---

## 10. Multiple routing of complaints (UC-3 "route")

Besides call routing (§4.2) and AI-provider routing (§3):
- **Multi-department complaints:** "road broken and water pipe leaking" today goes to one
  department. Plan: the LLM may return up to 2 departments; each needs its own dual-key check; the
  ticket becomes a parent with linked child tickets per department, each with its own SLA,
  officer reply and citizen confirmation. The parent closes when all children close.
- **Routing to the office, not only the department:** department + district → the responsible
  office (block/tehsil/division) from a directory in the domain YAML, so the right officer's queue
  receives it.
- **Rules before AI:** urgent safety words (live wire, gas, collapse) always route with urgency 5
  and an emergency-number message, whatever the model says.

---

## 11. Decisions needed from you

1. **Which legal entity registers** for DLT, WhatsApp and telephony KYC: your team's company or a
   sponsor (pilot), or the UP government department (production)? Individuals generally cannot
   register a business sender.
2. **Number type for the pilot:** 10-digit virtual (cheapest), toll-free 1800 (best for citizens),
   or go straight to talks for a 1076 IVR option.
3. **Telephony route:** Indian cloud telephony with audio streaming, or a SIP trunk into Senova's
   FusionPBX.
4. **WhatsApp:** Meta Cloud API directly, or a BSP (faster onboarding, adds a fee).
5. **Production AI hosting:** Groq (outside India) for the pilot only, or `gpt-oss` hosted in
   India from the start.
6. **Pilot district** (Lucknow has the richest demo data).

## 12. Acceptance tests for the pilot

- A call from a registered number reaches Sahayak, hears the right ticket, and adds a detail that
  appears on the officer's screen redacted, within 2 s per reply on average.
- A new complaint by phone gets a numeric ticket read back and by SMS/WhatsApp, and is routed by
  the same pipeline as web complaints.
- Confirm/reopen on the web needs a valid OTP; 3 wrong OTPs lock the action; all attempts are audited.
- Opted-in citizens get each status template once per event; STOP stops them; nothing is sent to
  numbers without consent.
- Under 3× normal load, P0 calls keep their latency, complaints are still decided (LLM or
  offline), and the fallback rate shows on the cost meter.
- A retraining candidate that hurts any slice is rejected automatically, with the reason in the report.
