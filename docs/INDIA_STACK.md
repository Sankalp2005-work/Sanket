# SANKET India stack

How SANKET is set up for India: Indian-language AI, SMS under TRAI's DLT rules, the DPDP
Act, Indian time and number formats, and the phone line. Every switch is in
`backend/.env` (see `backend/.env.example`). Without any of the keys below, everything
still runs in demo mode: SMS go to the developer outbox, and speech uses Whisper.

Checked on 8 Dec 2026.

## 1. What is India-specific

| Area | What SANKET does | Where |
| --- | --- | --- |
| Indian languages | Speech-to-text and translation through **Bhashini** (MeitY) or **Sarvam AI**, with Whisper as the fallback. Script detection for Devanagari, Urdu, Bengali, Gurmukhi, Gujarati, Odia, Tamil, Telugu, Kannada and Malayalam. Awadhi and Bhojpuri go to Hindi models. | `app/services/indic_stack.py`, `asr.py`, `ticket_id.py` |
| Officer translation | "Translate to English" on the officer's complaint page. Only the redacted text is sent, the result is shown and not stored, and each use is audited. | `POST /grievances/{id}/translate`, `TranslateComplaint.tsx` |
| SMS for basic phones | Receipt, status changes and the "is it fixed?" reminder in Hindi, from fixed **DLT templates**, sent through MSG91. Sent automatically to anyone who filed by phone, CSC or the web form with a number. | `app/services/sms.py` |
| Helpline | Every message quotes **1076** (UP Jansunwai / CM Helpline). The IVR takes complaints, gives status and records keypad confirmation. | `HELPLINE_NUMBER`, `app/api/voice.py` |
| DPDP Act 2023 / Rules 2025 | Itemised bilingual notice, recorded consent version, withdrawal (STOP), erasure (DELETE on WhatsApp or "Delete my number" on the tracking page) and automatic erasure after 90 days. | `app/api/india.py`, `contact_vault.py`, `/privacy` |
| Time and numbers | All dates are shown in IST (`Asia/Kolkata`), Indian date order, lakh/crore grouping. | `frontend/src/lib/india.ts` |
| Government structure | Districts and blocks follow LGD. Escalation runs district nodal officer → DM's office → state monitoring cell. | seed data, `loop_watchdog.py` |

## 2. Indian-language speech and translation

Order tried for a voice complaint (`asr.transcribe`):

1. The Indian provider set by `INDIC_PROVIDER`:
   - `auto` (default) uses Bhashini if its keys are set, otherwise Sarvam.
   - `bhashini`, `sarvam` or `off` force a choice.
2. Whisper (`ASR_*`, Groq by default).
3. If neither is available, the voice tab falls back to the browser's own dictation.

### Bhashini (Government of India)

1. Register at bhashini.gov.in. Under **My Profile**, copy your **userID** and generate a **ULCA API key**.
2. In `backend/.env`, set:
   - `BHASHINI_USER_ID=...`
   - `BHASHINI_ULCA_API_KEY=...`
3. Leave `BHASHINI_PIPELINE_ID` at MeitY's public pipeline unless the portal shows a different ID.
4. Restart the API. `GET /india/status` should show `"provider": "bhashini"`.

SANKET asks the pipeline config endpoint for the ASR/translation service of each
language, caches the answer for an hour, and then calls the inference endpoint that the
config returns.

### Sarvam AI

1. Sign up at dashboard.sarvam.ai (free credits on sign-up) and create an API key.
2. Set `SARVAM_API_KEY=...`.

The services used are:

- Speech-to-text with `saaras:v4` in transcribe mode.
- Translation with `mayura:v1`.

### What is verified

Both integrations are covered by unit tests with mocked HTTP in
`tests/test_india_stack.py`. The tests check request shape, caching, fallback, and that
no phone number or name reaches the provider. They have **not** been run against live
Bhashini or Sarvam accounts: no keys were available. Before a demo, run one voice
complaint and one translation with real keys.

## 3. SMS under TRAI's DLT rules

TRAI requires every business SMS in India to come from a registered sender (a "header")
using a pre-approved template. Unregistered messages are blocked by the operator.

1. **Register the entity** on a DLT portal (Jio, Airtel, Vodafone Idea or BSNL). A
   government department registers as a government entity.
2. **Register a header**: six letters, for example `UPSNKT`. Choose type "Service Implicit"
   (status messages to people who asked for them).
3. **Register the three templates**. Copy the text exactly from `app/services/sms.py`:

| Kind | Template text (`{#var#}` = variable) |
| --- | --- |
| receipt | SANKET: आपकी शिकायत {#var#} दर्ज हुई। फ़ोन कोड {#var#}। स्थिति जानने के लिए {#var#} पर कॉल करें। समस्या हल होने पर आपकी पुष्टि के बिना शिकायत बंद नहीं होगी। |
| status | SANKET: शिकायत {#var#}: {#var#}। जानकारी के लिए {#var#} पर कॉल करें। |
| reminder | SANKET: विभाग के अनुसार शिकायत {#var#} हल हो गई है। क्या यह सच है? {#var#} पर कॉल करें, 1 = हाँ, 2 = नहीं। आपके जवाब तक शिकायत खुली रहेगी। |

4. **Set up MSG91.**
   - Create one Flow per template.
   - Link each Flow to its DLT template ID.
   - Use `var1`, `var2`, `var3` in order.
5. **Fill `backend/.env`**:
   - `SMS_PROVIDER=msg91`
   - `MSG91_AUTH_KEY`
   - `SMS_SENDER_ID`
   - `SMS_TEMPLATE_RECEIPT`, `SMS_TEMPLATE_STATUS`, `SMS_TEMPLATE_REMINDER` (the MSG91 template IDs)

If any template text changes, register the change on the DLT portal first, or the
operator will block the messages.

## 4. DPDP Act 2023 and DPDP Rules 2025

| Requirement | How SANKET meets it |
| --- | --- |
| Notice before consent, itemised, in plain language and in a scheduled language | `GET /privacy/notice` and the `/privacy` page, in Hindi and English, item by item: what data, why, how long and how it is protected. The consent box on the intake form links to it. |
| Consent recorded and tied to the notice | Each stored number records `dpdp-notice-v1` as the consent version. |
| Purpose limitation and data minimisation | The number is optional and is used only for receipts, updates and the confirmation call. It never enters the complaint text. Names, numbers and Aadhaar are redacted before storage and before any AI model. |
| Security safeguards | Numbers are encrypted (Fernet) and looked up by HMAC hash. Officers see only the last 4 digits. Numbers are never logged. |
| Withdraw consent as easily as given | STOP on WhatsApp. |
| Right to erasure | DELETE on WhatsApp, or "Delete my number" on the tracking page (after verifying with the one-time code). The number is erased on every complaint and the erasure is audited. |
| Retention limit | Numbers are erased automatically `CONTACT_RETENTION_DAYS` (default 90) after closure by the loop watchdog. |
| Grievance redressal for data | The contact in `GRIEVANCE_OFFICER_CONTACT`, then the Data Protection Board of India. |
| Processors | Listed in the notice. AI providers get only redacted text, and speech-to-text gets the audio. |

Not done: a formal Data Protection Impact Assessment, a signed processor agreement with
each provider, and a breach-notification runbook. These come before any real deployment.

## 5. Phone line

- **Demo:** a Twilio trial number with webhooks under `/voice/*`, plus the in-browser
  simulator at `/demo/phone`.
- **Production:** an Indian provider with Indian numbers and TRAI compliance:
  - Exotel, Knowlarity or Ozonetel; or
  - the state's existing 1076 contact centre.
- **Migration:** the call flow uses only simple steps: speak, collect keypad or speech
  input, and move to the next step. Indian providers offer the same building blocks, so
  moving means rewriting the request and response format, not the flow.
- **Basic phones:** these get SMS (section 3) and a keypad call for the "is it fixed?"
  question. WhatsApp is never required.

## 6. Where the AI runs (data residency)

| Option | Where | Notes |
| --- | --- | --- |
| Groq (current default for chat, speech, vision) | United States | Fast and cheap; receives redacted text only. |
| Sarvam AI | India | Offers an OpenAI-compatible chat API. Set `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY` to switch. |
| Bhashini | India (MeitY) | Speech-to-text and translation. |
| Self-hosted (`Google Colab/` notebook, or a GPU on NIC MeghRaj / a state data centre) | Your choice | Same OpenAI-style API, so only `.env` changes. |
| Offline Sentinel model | On the SANKET server | Always available; verifies every AI routing decision and takes over when the AI is down. |

### Colab AI server: status on 8 Dec 2026

Tested against a CPU-only Colab session through a trycloudflare tunnel.

- **Embeddings (BGE-M3, 1024-d): working and in use.** Duplicate matching uses them;
  each call takes about 7 s on CPU, and filing is not slowed because triage runs in the
  background.
  - The same handpump complaint in Hinglish, Devanagari and English scored 0.71–0.81.
  - Unrelated complaints scored 0.41–0.54.
  - A live Devanagari duplicate joined the seeded Ward 12 cluster.
- **Chat (Qwen2.5-0.5B on CPU): not usable as returned.** The answers were unrelated to
  the prompt. The notebook quantized `lm_head` to int8, which is the likely cause; it is
  now left in full precision. Re-run the notebook and test before switching
  `LLM_BASE_URL` to it. Even then, a 0.5B model is far weaker than the default for
  routing.
- **Speech-to-text and TTS: HTTP 500** from inside the notebook. It now returns the error
  type and message in the 500 response, so the cause shows up after the next run.
- **The tunnel URL changes** every time the notebook restarts. Update `EMBEDDING_API_URL`
  each time. If the server is down, SANKET falls back to its offline embedder; vectors
  from the two models are never compared with each other.
