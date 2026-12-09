# WhatsApp, phone line and OTP: free setup for the demo

SANKET talks to citizens on three channels besides the web page:

| Channel | What the citizen does | Free option used here |
|---|---|---|
| **WhatsApp** | `START <ticket>` to link a complaint, gets every status change, replies `1`/`2` to confirm or reopen a fix, asks questions (answered by Sahayak), `STOP` to opt out | Meta's WhatsApp **test number** (no business verification, no DLT) |
| **One-time code (OTP)** | Gets a 6-digit code on WhatsApp before confirming, reopening or adding details | Sent over the same WhatsApp test number (no SMS, so no DLT registration) |
| **Phone line** | Speaks to Sahayak in Hindi; recognised by caller ID, or types the complaint's *phone code* | Twilio **trial** account (free credit); "call me" so nobody dials abroad |

**Nothing below is needed to demo it.** With no credentials SANKET runs the full flow in
*demo mode*: every message it would send lands in the developer outbox, and the page
**WhatsApp** in the top menu (`http://localhost:3100/demo/whatsapp`) lets you chat as a
citizen. The real setup only swaps the delivery: the code paths are the same.

---

## 0. Demo mode (no account, 1 minute)

`backend/.env` already contains:

```
CITIZEN_OTP_REQUIRED=true
DEMO_OUTBOX=true
```

1. `npm start` and file a complaint, or use a seeded ticket.
2. On **Track**, enter any 10-digit mobile number (e.g. `9000012345`), tick the consent box and click **Send code**.
3. Open **WhatsApp** in the menu, type the same number. The code is there. Enter it on the track page: the number is verified and the Yes/No buttons unlock.
4. In the WhatsApp page send `START <ticket>`, then `STATUS`, `kab tak theek hoga?`.
5. As an officer, resolve the complaint in the dashboard. The WhatsApp page shows "is it fixed? 1 = Yes, 2 = No". Reply `1`: the complaint closes. The audit says *closed by the citizen via WhatsApp*.

---

## 1. Public URL for webhooks (free, no account)

Meta and Twilio must reach your laptop over HTTPS. Cloudflare's quick tunnel does that free and without signing up:

```powershell
winget install --id Cloudflare.cloudflared
cloudflared tunnel --url http://localhost:8001
```

It prints a URL like `https://random-words.trycloudflare.com`. Put it in `backend/.env`:

```
PUBLIC_BASE_URL=https://random-words.trycloudflare.com
```

The URL changes every time the tunnel restarts. Paste the new one in `.env`, Meta and Twilio. Restart the API after editing `.env`.

---

## 2. WhatsApp: Meta's free test number (about 10 minutes)

1. Go to <https://developers.facebook.com> and log in with a Facebook account. Click **My Apps → Create App**, choose the WhatsApp / "Connect with customers through WhatsApp" use case, then create the app. Meta creates a test business account and a **test phone number** for you.
2. Open **WhatsApp → API Setup** and copy two values:
   - **Temporary access token**, which lasts 24 hours → `WHATSAPP_TOKEN`
   - **Phone number ID** (not the phone number itself) → `WHATSAPP_PHONE_NUMBER_ID`
   - Also note the test number shown in **From** → `WHATSAPP_DISPLAY_NUMBER` (e.g. `+1 555 xxx xxxx`)
3. Under **To**, click *Manage phone number list* and add the Indian WhatsApp numbers that will try the demo. WhatsApp sends each of them a confirmation code. The test number can only message these numbers (up to 5).
4. Choose any secret string as the verify token, for example `sanket-demo-2026` → `WHATSAPP_VERIFY_TOKEN`.
5. Open **WhatsApp → Configuration → Webhook → Edit** and enter:
   - Callback URL: `https://<your tunnel>/whatsapp/webhook`
   - Verify token: the same string as in step 4

   Click **Verify and save**. SANKET answers Meta's handshake. Then, under **Webhook fields**, subscribe to **messages**.
6. Optional but recommended: copy **App settings → Basic → App secret** → `WHATSAPP_APP_SECRET`. SANKET then rejects any webhook call not signed by Meta.

`backend/.env`:

```
WHATSAPP_TOKEN=<temporary access token>
WHATSAPP_PHONE_NUMBER_ID=<phone number ID>
WHATSAPP_DISPLAY_NUMBER=+1 555 ...
WHATSAPP_VERIFY_TOKEN=sanket-demo-2026
WHATSAPP_APP_SECRET=<app secret>
PUBLIC_BASE_URL=https://<your tunnel>
```

Restart the API. The track page now shows an **Open WhatsApp** link (`START <ticket>` pre-filled), and the WhatsApp page reports *Meta test number configured*.

### WhatsApp's 24-hour rule

WhatsApp lets a business send free-form messages only within 24 hours of the person's last message. In practice:

- **Before asking for a code on the web page**, the citizen sends `START <ticket>` (or just `hi`) to the test number once. After that, codes and status updates arrive for 24 hours.
- If the window has closed, the citizen sends `CODE` on WhatsApp and gets a fresh code as the reply.
- For production, create an **Authentication** message template in WhatsApp Manager and set `WHATSAPP_OTP_TEMPLATE`. SANKET switches to it automatically when Meta reports error 131047. Templates need Meta approval, so the demo does not rely on one.

### When something fails

The WhatsApp page shows each message's delivery status and Meta's error in plain words:

| Meta error | Meaning | Fix |
|---|---|---|
| 131030 | Recipient not in the allowed list | Add the number under **API Setup → To** |
| 131047 | Outside the 24-hour window | The citizen sends any message first |
| 190 | Token expired | Generate a new temporary token (it lasts 24 h), update `.env` |

---

## 3. Phone line and automatic filing call

1. Use the owner's existing Twilio account and verify the demo recipient in the Console. Confirm that the account's current trial or credit permits outbound calls to that recipient and supports your own TwiML webhook. Some trials restrict Voice API calls to Twilio's sample URLs or the account's sign-up country. [Twilio Voice trials](https://www.twilio.com/docs/usage/trials/try-out-voice)
2. Use a Voice-enabled non-Indian Twilio number for calls to Indian mobiles. Confirm that India is enabled under Voice Geographic Permissions. [Twilio India voice guidelines](https://static1.twilio.com/en-us/guidelines/in/voice)
3. Save the **Account SID** and **Auth Token** in the private environment settings. Run `python -m alembic upgrade head` to apply migration `0010_intake_callback`.
4. Use the API's public HTTPS base, including any `/api` prefix. Under **Phone Numbers → Active numbers → Voice Configuration**, set *A call comes in* to `<PUBLIC_BASE_URL>/voice/twilio/incoming` as an HTTP POST. Outbound filing calls set their own webhook and status URLs.

`backend/.env`:

```
TWILIO_ACCOUNT_SID=AC...
TWILIO_AUTH_TOKEN=<auth token>
TWILIO_FROM_NUMBER=+1...        # the trial number
TWILIO_VALIDATE_SIGNATURE=true  # reject calls to the webhook that are not from Twilio
PUBLIC_BASE_URL=https://<your tunnel>
INTAKE_CALLBACK_ENABLED=true
INTAKE_CALLBACK_ALLOWED_NUMBERS=<one verified pilot recipient, in E.164 format>
```

**Demo from the citizen form.** Enter the pilot mobile number in `/intake` and select the receipt and one-call consent boxes. Submit one synthetic complaint. The receipt shows the call state as soon as the service starts dialing. On the handset, dismiss any trial notice, answer the SANKET prompt, and press **1** to confirm. The app updates the receipt to **Verified**, the call reads the keypad ticket code, and the citizen can ask a spoken question. An unanswered call or a carrier's `completed` event alone leaves the number unverified.

Run the pilot with just the approved recipient in `INTAKE_CALLBACK_ALLOWED_NUMBERS`. The worker makes one dispatch per ticket and allows one request per number every 15 minutes. The officer-only **Call me** button remains a separate demo path. If the provider cannot confirm that the request was accepted, keep the ticket and use its tracking page. The worker waits for a signed status event without retrying the outgoing call.

- If that number is linked to a complaint (via WhatsApp `START` or the web code), Sahayak knows it from caller ID.
- Otherwise it asks for the **phone code**: the ticket number as digits only. It is shown on the receipt and the track page.

Then ask by voice, e.g. "मेरी शिकायत कब तक ठीक होगी?". Say "धन्यवाद" to end. Speech recognition and the Hindi voice (Amazon Polly *Aditi*) come from Twilio; the answers come from SANKET Sahayak.

The owner's carrier may charge for dialing an international number. For basic phones with an Indian SIM, the separate linked-phone channel receives SMS and missed calls through httpSMS. [Linked-phone setup](PHONE_SUBSTITUTES.md)

Optional: `HANDOFF_NUMBER=+91...` transfers the caller when they ask for an officer.

### WhatsApp receipts and updates outside an active chat

Configure `WHATSAPP_RECEIPT_TEMPLATE` and `WHATSAPP_STATUS_TEMPLATE` with approved utility templates. Set `WHATSAPP_UTILITY_TEMPLATE_LANG` to the approved language (default `hi`). The receipt template takes three body parameters in order: ticket number, keypad code, and the tracking link. The status template takes ticket number, status phrase, and tracking link. Use the existing authentication template settings for OTP. Confirm delivery through Meta's signed webhook. [Meta template API](https://developers.facebook.com/docs/graph-api/reference/whats-app-business-account/message_templates/)

---

## 4. What is protected, and how

- **Phone numbers are never stored in clear.** Each number gets a keyed hash (for lookup), a Fernet-encrypted copy (only decrypted to send a message) and a masked form `+91 ******3210` for display. The key comes from `CONTACT_ENCRYPTION_KEY`, or a development key in `.sanket/contact.key` (git-ignored). Audit entries record *that* a number was linked or verified, never the number.
- **Codes:** 6 digits, valid 5 minutes, 3 tries, one per 30 seconds and 5 per number per day. Only a keyed hash is stored.
- **Ownership:** the first verified number owns a complaint. Another number cannot request codes for it or link it on WhatsApp.
- **Consent:** the web flow requires ticking consent. A WhatsApp `START` is consent given by the citizen's own message. `STOP` ends updates and is audited.
- **Closing still needs the citizen's own yes**, whether a click on the web or `1` on WhatsApp. Both go through one function, and a test fails if anything else can close a complaint.
- **Simulator replies never reach a real phone**, even when WhatsApp credentials are set. Turn the outbox and simulator off in production with `DEMO_OUTBOX=false`.

## 5. Going to production in India

The free setup above is for demos. A real deployment needs the steps in
[PLAN_PHONE_MESSAGING_INDIA.md](PLAN_PHONE_MESSAGING_INDIA.md):

- a verified WhatsApp Business Account with an approved display name, templates and a permanent system-user token;
- DLT registration for any SMS fallback;
- an Indian virtual number or the 1076 line through a licensed telecom provider;
- DPDP-compliant notices and retention.
