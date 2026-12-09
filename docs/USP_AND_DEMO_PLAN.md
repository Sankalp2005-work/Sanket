# USPs, demo script, low-cost phones and what is still open (10 Dec 2026)

For the team preparing the final demo. Read with [PHONE_SUBSTITUTES.md](PHONE_SUBSTITUTES.md)
(the low-cost phone options) and [DEMO_RUN_SHEET.md](DEMO_RUN_SHEET.md).

## 1. The idea in one line

Most grievance systems stop when an officer writes "disposed". In SANKET, the citizen decides
when a complaint is finished: by voice, on any phone, a few seconds after the officer clicks
**Resolved**.

## 2. Seven USPs (and three combined features)

Checked against CPGRAMS/IGMS, UP IGRS + 1076, Samadhan Didi, JanSaathi and SeeClickFix
([COMPETITIVE_ANALYSIS.md](COMPETITIVE_ANALYSIS.md)).

| # | USP | What others do | What SANKET does |
|---|---|---|---|
| 1 | **AI verification call at the moment of "Resolved"** (new) | IGRS: a call-centre agent calls days later; CPGRAMS: an online rating | The officer clicks Resolved and SANKET rings the citizen at once. A fixed Hindi script tells them which department did the work and how many days it took. The citizen says "हाँ, ठीक हो गया" or "नहीं, अभी भी खराब है", or presses 1 or 2. Yes closes the complaint and asks for a 1–5 rating. No reopens it, using the citizen's own words as the reason. |
| 2 | **Only the citizen can close a complaint** | Disposal by the officer | There is no "close" button for officers. Closing happens only through the citizen's yes, on the web, WhatsApp, SMS, IVR or the verification call. |
| 3 | **Resolution Integrity Check** | Unverified reports that IGRS flags copy-paste replies | Every "resolved" reply is graded before it reaches the citizen: does it name a concrete action, a date and an official? Is it copy-paste? Does it match this complaint? |
| 4 | **Dual-key AI triage that works offline** | One model, or manual routing | An LLM proposal is checked by an independent offline model (Sentinel), which can veto it. The system abstains honestly when unsure and keeps working at ₹0 when the LLM is down. |
| 5 | **One complaint, every phone** | A separate app or portal per channel | Web, WhatsApp, SMS to a normal SIM, missed call → call-back, and an IVR where you speak the complaint. All share one conversation engine and the same commands (`STATUS`, `1`/`2`, `CODE`, `STOP`). |
| 6 | **Numeric phone code on every receipt** | Alphanumeric ticket IDs | Keypad-phone users track and confirm a complaint by dialling digits. Nobody has to read or type letters. |
| 7 | **Automatic escalation on a second "no"** | A manual escalation matrix | Reopened twice → a senior officer automatically. Reminder calls on day 2 and day 4. Every step goes into an append-only audit trail. |
| + | Privacy built in (DPDP) | — | Numbers are encrypted and masked; PII is redacted before any model sees the text; `STOP`/`DELETE` work by SMS. |

### Combined features (two features → one stronger one)

1. **Verification call + Sahayak** (built): press 3 or ask anything during the call ("कल कौन
   आएगा?"). Sahayak answers from the complaint's own facts on the same call, then keeps
   listening. One call gives both closure and help.
2. **Verification call + escalation** (built): a spoken "no" is mapped to a reason. "कोई
   देखने नहीं आया" becomes *no site visit* and "थोड़ा हुआ" becomes *partially resolved*. The
   complaint is reopened with that reason, and a second "no" goes to a senior officer, all
   without the citizen touching a screen.
3. **Integrity Check + verification call** (next, small): when the officer's reply scores low
   (vague, copy-paste), the call asks one extra fixed question ("क्या कोई अधिकारी मौके पर
   आया था?"). The answer goes onto the officer dashboard next to the integrity score, so
   department heads see "reply says done; citizen says nobody came".

More combinations for later:
- **Duplicate clusters + verification call**: when one fix covers a cluster (the same
  handpump, ten complaints), every linked citizen gets the call.
- **Spike detector + missed call**: a missed-call surge from one ward becomes an early-warning
  spike before any written complaint arrives.

## 3. People who do not use websites

| Situation | What they do | Status |
|---|---|---|
| Keypad phone, can speak | Call, stay silent or say the problem; SANKET reads it back, "press 1 to confirm", and gives the phone code twice | Built (IVR) |
| No calling credit | Missed call to the linked SIM → SANKET calls back with the keypad menu, or replies by SMS | Built (needs the linked phone + Twilio trial) |
| Problem fixed? | **SANKET calls them** and they answer by voice or keypad | **Built today** |
| Prefers WhatsApp/SMS | Same commands on both; `STATUS`, `1`/`2`, `STOP` | Built |
| Cannot read or type at all | CSC operator or panchayat helper files for them (`csc` channel; QR posters with the place pre-filled) | Built (`/poster`, `/intake?district=…`) |
| Sends a WhatsApp **voice note** | Transcribed (Whisper + Awadhi/Bhojpuri normaliser), read back ("🎙️ आपने कहा: …"), then handled like typed text; a spoken "हाँ"/"नहीं" counts as 1/2 where a yes/no is expected; complaints filed this way are stored as voice complaints | **Built** (`voice_note.py`; demo: 🎙️ on `/demo/whatsapp`) |

## 4. Low-cost real phones

Everything here is from [PHONE_SUBSTITUTES.md](PHONE_SUBSTITUTES.md). Recommended for the demo
month: about ₹0–350.

1. **Browser phone** (`/demo/phone`, ₹0). It runs the real IVR webhooks and speaks in a Hindi
   voice; there is now a 🎙️ button to answer by voice and an incoming-call screen. This is the
   fallback if anything external fails on stage.
2. **Twilio trial** (free: 75 minutes, 5 verified numbers). Set `TWILIO_*`, `PUBLIC_BASE_URL`
   (https) and `INTAKE_CALLBACK_ALLOWED_NUMBERS=<judge's number>`. The verification call then
   rings that real phone. Sign up with an Indian number so the trial can call India.
3. **Linked Android phone** (httpSMS, the SIM's plan). Gives SMS plus missed call to a real
   Indian number.
4. **WhatsApp Cloud API test number** (free, 5 recipients).

Rules: the verification call goes only to a number that asked for updates on that complaint.
It is a service call about the citizen's own complaint, never marketing. It happens once per
resolution, and the spoken words are fixed templates (no AI-written text is read out).

## 5. Demo script (6 minutes, no external accounts needed)

Run `npm start -- --seed` first. Open three tabs: `/demo/phone`, the officer queue, and
`/demo/whatsapp` (the outbox).

1. **Basic phone filing** (`/demo/phone`, number `9000012345`): Call helpline → stay silent →
   say "चिनहट लखनऊ में हैंडपंप पाँच दिन से खराब है" → press 1. Point out that the phone code
   is read twice.
2. **Officer** (Sign in → `sanket.officer.demo@gmail.com` / `Sanket@1076`): open the ticket and
   show the dual-key evidence. Override to Jal Nigam if it abstained.
3. Type a vague reply ("work done"). The **Integrity Check** objects. Type a specific one
   (what was done, date, JE's name) → **Send and ask the citizen to confirm**. The panel says
   "📞 SANKET is calling the citizen now".
4. Switch to `/demo/phone`: it is **ringing**. Answer, then say "नहीं, कोई देखने नहीं आया". The
   ticket reopens with reason *no site visit*; ask "कब तक होगा?" and Sahayak answers.
5. Resolve again → it rings again → "हाँ जी, ठीक हो गया" → press 5. The ticket is **closed by
   the citizen**. Show the audit trail: call placed, answered, reopened, closed, rating 5/5.
6. If a Twilio trial is set up, repeat step 5 with a judge's verified phone: their real phone
   rings.

Tricks that keep it safe on stage:
- `DEMO_OUTBOX=true`: every SMS and WhatsApp message lands in the outbox, not on real phones.
- The browser phone needs no network beyond the API.
- `?nosplash` skips the start-up animation for quick reloads.
- The demo officer account exists only on demo/dev servers.

## 6. What is incomplete, and what would make it better

| Item | Why it matters | Effort |
|---|---|---|
| **Cloud deployment**: waiting on the owner's token files in `~/.sanket-deploy` | Judges need a URL | 20 min once tokens exist |
| Real calls need Twilio trial credentials + an https `PUBLIC_BASE_URL` | The verification call rings the browser phone until then | 30 min setup |
| Integrity × verification-call follow-up question (combination 3) | Shows reply vs. reality on the dashboard | ½ day |
| Ratings from the call are only in the audit trail | Should appear on department scorecards | ½ day |
| Status-update threads drop the simulator's "demo" flag (`messaging.notify_status` starts a thread without copying the context) | With real WhatsApp keys set, a simulator session could send a real message | 15 min (`contextvars.copy_context().run`), in a file Codex is editing now |
| Officer accounts live in an env setting (no roles, no reset) | A real rollout needs district/department roles | 1–2 days |
| Photos are stored on Render's disk (wiped on restart) | Evidence photos get lost | ½ day (Cloudflare R2) |
| Indian telephony adapter (Exotel/Ozonetel) | Citizens could dial an Indian number directly | 2–3 days |
| Hindi/English pass on `/heatmap`, `/eval`, `/about`, `/admin` | Consistency | ½ day |

Fixed in this round:
- **Late AI triage could overwrite an officer's action.** If an officer acted while the LLM
  was still thinking about a new complaint, the AI's late answer reset the status and
  department. Triage now backs off and records `triage_superseded`.
