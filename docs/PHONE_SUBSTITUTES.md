# Real phones on a small budget: substitutes for a 1076-style line

How SANKET works on ordinary Indian phones (SMS, missed call, keypad "press 1 / press 2",
WhatsApp) without a company KYC, DLT registration or a government short code, and what it
costs. Researched 9 Dec 2026; prices and free tiers change, so check them on the day.

## 1. Summary

| # | Substitute | What citizens can do | Cost | Status |
|---|---|---|---|---|
| A | **Linked phone**: an Android phone with a normal Indian SIM running the open-source **httpSMS** app | SMS the number (file a complaint, `STATUS`, `1`/`2`, `CODE`, `STOP`, questions); give it a **missed call** | ₹0 + the SIM's plan (≈₹200–350/month with 100 SMS/day) | **Built** (`linked_phone.py`) |
| B | **Missed call → call-back with the keypad menu** (Twilio) | Missed call; SANKET rings back: "1 = solved, 2 = not solved", phone code, speak a complaint | Trial: free (75 minutes, 5 verified numbers, 30 days); then pay as you go | **Built** (the existing IVR + `place_call`) |
| C | **WhatsApp Cloud API test number** (Meta) | Same commands as SMS, codes, updates | Free (5 recipient numbers; 1,000 free service messages a month per number) | **Built** |
| D | **Browser phone and chat simulators** | Everything above, on a laptop | Free | **Built** (`/demo/phone`, `/demo/whatsapp`) |
| E | **Indian cloud telephony number** (Exotel, Ozonetel, Knowlarity…) | Dial a real Indian number and use the keypad menu directly | e.g. Exotel "Dabbler" ₹9,999 for 5 months incl. ₹5,000 call credit (third-party figure) | Pilot route; adapter not built (~2–3 days) |
| F | Asterisk + `chan_mobile` (laptop drives a phone over Bluetooth) | Keypad menu on the phone's own number | ₹0 + Linux machine | Not recommended (see §4) |
| G | An Android app answering calls and reading keypresses | — | — | **Not possible** on stock Android (see §4) |
| H | Microsoft Phone Link | Read SMS / take calls on the PC by hand | Free | Testing aid only, no API |

**Demo recommendation:** A + B + C together, about ₹0–₹350 for the demo month. A spare
Android phone with a prepaid SIM becomes "the SANKET number": judges SMS it or give it a missed
call from their own phones and get a call back with the keypad menu.

## 2. How the linked phone works (A + B)

```
Citizen's phone ──SMS / missed call──▶ Linked Android phone (httpSMS app, normal SIM)
                                            │ webhook (signed JWT)
                                            ▼
                                  SANKET API  POST /sms/httpsms/webhook
             ┌──────────────────────────────┼──────────────────────────────┐
     SMS received                     missed call                     missed call
  same conversation as WhatsApp   Twilio can reach the number       otherwise
  (file, STATUS, 1/2, CODE…)      → call back: keypad menu          → SMS: status + "reply 1/2"
             │                          (press 1 / press 2)                │
             └──────────── reply SMS sent from the linked phone's SIM ─────┘
```

- **Why a call-back and not an IVR on the phone itself:** Android does not let apps hear or
  play audio inside a mobile call, so a phone cannot run a keypad menu. A missed call costs the
  citizen nothing, is familiar in India, and gives consent for the call-back.
- **Safety:** webhooks need an HS256 JWT signed with your key; one answer per number every 10
  minutes (`MISSED_CALL_COOLDOWN_MINUTES`); at most 20 SMS per number per day
  (`SMS_DAILY_CAP_PER_NUMBER`) to protect the SIM's allowance; replies are cut to 480
  characters; only the first verified number owns a complaint (as on WhatsApp).
- **Same rules as every channel:** a complaint closes only on the citizen's own "1"; numbers
  are stored encrypted; `STOP` and `DELETE` work by SMS.

## 3. Set it up (about 30 minutes)

### 3.1 Linked phone (httpSMS)
1. Use a spare Android phone with a prepaid SIM that has SMS in its plan. Install the httpSMS
   app from <https://github.com/NdoleStudio/httpsms/releases> (`HttpSms.apk`).
2. Sign in at <https://httpsms.com>, copy the **API key** from Settings, and enter it in the
   app. Allow SMS and phone/call-log permissions. Turn off battery optimisation for the app so
   Android does not stop it.
3. In httpsms.com → Settings → **Webhooks → Add**:
   - URL: `https://<your-api>.onrender.com/sms/httpsms/webhook`
   - Signing key: a random string, e.g. `python -c "import secrets; print(secrets.token_urlsafe(32))"`
   - Events: `message.phone.received`, `message.call.missed`, `message.send.failed`,
     `phone.heartbeat.offline`
4. On Render (or in `backend/.env` with a tunnel), set:
   ```
   SMS_PROVIDER=httpsms
   HTTPSMS_API_KEY=<API key>
   HTTPSMS_FROM=+91XXXXXXXXXX          # the linked phone's number
   HTTPSMS_WEBHOOK_SIGNING_KEY=<the signing key>
   HELPLINE_NUMBER=+91XXXXXXXXXX       # quoted in SMS: "missed call / SMS this number"
   ```
5. Test from another phone: SMS `hi` (help text comes back), then
   `Chinhat Lucknow mein handpump 3 din se kharab hai` → reply `1` → you get the ticket and
   phone code by SMS. Then give the number a missed call.

Check httpSMS's current free-plan message limit on its site before a big demo. The server
is open source (AGPL-3.0) and can be self-hosted if the hosted plan is not enough.

### 3.2 Call-back with the keypad menu (Twilio trial)
1. Sign up at <https://www.twilio.com/try-twilio> **with your Indian mobile number**: trial
   calls are limited to the sign-up country, so an Indian sign-up can call Indian numbers.
2. Verify the phones that will try the demo (up to 5, including yours) under *Verified Caller
   IDs*. Get the free trial number (a US number is fine: Twilio sends calls to India from
   international numbers).
3. Set the number's *A call comes in* webhook to `https://<your-api>.onrender.com/voice/twilio/incoming`.
4. On Render set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`,
   `TWILIO_VALIDATE_SIGNATURE=true`, `PUBLIC_BASE_URL=https://<your-api>.onrender.com`, and
   `INTAKE_CALLBACK_ALLOWED_NUMBERS=<the verified numbers, comma-separated>`.
5. A missed call from a verified number now rings back within seconds. Trial calls start with
   Twilio's short notice; each call can last 10 minutes and the trial has 75 minutes in all
   (about 40 demo calls). Other numbers still get the SMS answer.

### 3.3 WhatsApp test number
See [DEMO_SETUP_WHATSAPP_PHONE.md](DEMO_SETUP_WHATSAPP_PHONE.md) §2. On a server, use a
**system-user token** (Business settings → System users → Generate token with
`whatsapp_business_messaging` and `whatsapp_business_management`) instead of the 24-hour token.
The webhook URL is `https://<your-api>.onrender.com/whatsapp/webhook`.

### 3.4 Microsoft Phone Link (optional)
Linking the same Android phone to Windows Phone Link lets you watch the SIM's SMS and calls on
the laptop during a demo. It has no API, so it cannot replace httpSMS.

## 4. Options rejected, and why

- **IVR on the Android phone (G):** apps cannot capture or inject audio in a cellular call on
  stock Android (only system apps can), so keypresses cannot be read. Root-only hacks are not
  reliable for a demo.
- **Asterisk + Bluetooth (`chan_mobile`, F):** community-supported with no active maintainer,
  needs a Linux machine, and keypad tones over a mobile call to a Bluetooth headset are not
  reliable. Too fragile for the effort.
- **USB GSM modems with Asterisk:** most 3G-voice dongles stopped working as Indian operators
  shut down 3G; VoLTE modules need extra work. Hardware GSM gateways (₹8,000–15,000) work, but
  connecting a SIM gateway to internet calling can breach DoT rules. Not worth it for a pilot.
- **Twilio Indian numbers:** need Indian business documents. The trial's US number + call-back
  avoids this.

## 5. Rules to respect

- **Consent:** the citizen starts every conversation (an SMS or a missed call), so replies and
  call-backs answer the citizen. SANKET never cold-calls. Twilio's India guidelines treat
  calls without consent as unsolicited commercial communication. The one call SANKET starts
  itself, the **verification call** after an officer marks a complaint resolved, goes only to
  the number that asked for updates on that complaint, once per resolution, with fixed words
  (`RESOLUTION_CALL_ENABLED`, `app/services/resolution_call.py`).
- **No voice OTP to India:** Twilio does not allow voice OTP/2FA to India. SANKET sends codes by
  WhatsApp or SMS only.
- **Person-to-person SMS is for pilots:** SMS from a personal SIM is fine for a demo or a small
  pilot. A statewide service must send through a DLT-registered header and templates
  (`SMS_PROVIDER=msg91`, already built; see [PLAN_PHONE_MESSAGING_INDIA.md](PLAN_PHONE_MESSAGING_INDIA.md) §7).
- **Data:** demo servers carry synthetic data only. Real citizens' numbers need
  `APP_ENV=production`, Indian hosting and the DPDP steps in the plan.

## 6. From demo to pilot

| Step | Replace | With | Code change |
|---|---|---|---|
| 1 | Linked phone SMS | DLT header + templates through MSG91 | Settings only (`SMS_PROVIDER=msg91`) |
| 2 | Twilio trial call-back | Indian virtual or toll-free number on Exotel/Ozonetel, citizens dial it directly | New adapter mapping the existing call steps to the provider's flow API (2–3 days) |
| 3 | WhatsApp test number | Verified WhatsApp Business number, approved utility/authentication templates | Settings only (`WHATSAPP_*_TEMPLATE`) |
| 4 | 1076 | An IVR option on the CM Helpline that transfers to SANKET | Government approval |

## Sources

- httpSMS docs: [webhooks and events](https://docs.httpsms.com/webhooks/introduction), [README](https://github.com/NdoleStudio/httpsms)
- Twilio: [trial limits](https://www.twilio.com/docs/usage/trials), [voice trial](https://www.twilio.com/docs/usage/trials/try-out-voice), [India voice guidelines](https://www.twilio.com/en-us/guidelines/in/voice)
- Meta: [Cloud API get started](https://developers.facebook.com/docs/whatsapp/cloud-api/get-started), [access tokens](https://developers.facebook.com/docs/whatsapp/access-tokens), [pricing](https://developers.facebook.com/docs/whatsapp/pricing)
- Exotel plans (third-party summary): [CloudTalk](https://www.cloudtalk.io/blog/exotel-pricing/); Indian virtual-number prices: [GrowEasy comparison](https://talk.groweasy.ai/feed/best/best-virtual-business-number-providers-in-india)
- Asterisk `chan_mobile`: [docs](https://docs.asterisk.org/Configuration/Channel-Drivers/Mobile-Channel/Configuring-chan_mobile/), [maintenance thread](https://community.asterisk.org/t/chan-mobile-module/113211)
