# SANKET — Roadmap

What to build after the hackathon, in order. Each item names the UC-3 goal it serves (intake from
every channel, triage, routing, roll-up of patterns, one reusable pipeline) and what we learned
while running SANKET end to end with a real provider on 8 Dec 2026.

Effort: **S** = days, **M** = 1–3 weeks, **L** = a quarter, with a department partner.

## Next (highest value for the effort)

| # | Enhancement | Why | Effort | Needs |
|---|---|---|---|---|
| 1 | **Sahayak on the 1076 phone line.** Connect the existing Senova telephony stack (FusionPBX/Twilio + Deepgram streaming) to Sahayak's `/sahayak/{ticket}/turn` API. The caller keys in or says the ticket number; the same grounding, redaction, injection guard and audit apply. | Most 1076 callers use feature phones; today Sahayak is web-only. Status calls are a large share of helpline load. | M | Telephony number, DTMF ticket entry, Hindi TTS voice |
| 2 | **Rate-aware LLM scheduler.** One queue in front of the provider with a token budget per minute, priority for urgent complaints and live calls, and batch work (evaluation, briefings) only in spare capacity. Replaces the per-call retry rules. | On the free tier the 8,000 tokens/minute budget is shared by intake, Sahayak and briefings; under bursts most decisions fall back to the offline engine. | M | Redis (already in `docker-compose.yml`) + a worker |
| 3 | **OTP for citizen actions.** OTP to the registered mobile before confirm/reopen on `/track` and before Sahayak adds a detail. | Anyone with a ticket number can act today. | S–M | SMS gateway (NIC/DLT-registered templates) |
| 4 | **Learning from officers.** Weekly retraining of the offline Sentinel on officer overrides and confirmed routes, gated by the evaluation: no release if the stress set or any language slice gets worse. | Turns every override into better routing, with the eval as a guard. Awadhi auto-routes only 53% today. | M | Override volume; review of training data |
| 5 | **Opt-in status updates on WhatsApp/SMS.** When the stage changes (routed, resolved, overdue), with a link to `/track` and to Sahayak. Only for citizens who opt in at filing. | Citizens should not have to call to learn the status. Keeps our rule of no unprompted AI messages: the text is a fixed template, not AI-written. | S–M | WhatsApp Business API or SMS, consent record |

## Then

| # | Enhancement | Why | Effort |
|---|---|---|---|
| 6 | **Department knowledge base for Sahayak.** Replace `config/sahayak/guidance.yaml` with department-approved SOPs and government orders, retrieved per question (pgvector is already in place), with the source shown to the citizen. | Fuller "what next" answers that are still grounded and attributable. | M |
| 7 | **Officer reply copilot.** Draft the resolution reply from the complaint, the citizen's added details and the SOP, then run it through the Resolution Integrity Check before the officer edits and sends it. | Faster specific replies; fewer stock replies. | M |
| 8 | **Escalation matrix in YAML.** Overdue or twice-reopened complaints move to the next officer level automatically, with an audit entry; per department, no code. | Closes the loop on stuck complaints; same zero-code adapter idea. | S–M |
| 9 | **Self-hosted Indian-language speech.** IndicConformer ASR and an Indic TTS voice in the state data centre, plus Bhashini for the 22 scheduled languages. | Speech no longer leaves the state for redaction; consistent Hindi voice; more languages. | L |
| 10 | **Field proof of work.** Junior engineers attach geotagged before/after photos; the vision tagger checks the place and the change and feeds the integrity check. | Stronger evidence than a written reply. | M |
| 11 | **Learned urgency and SLA.** Train on anonymised 1076 resolution timestamps instead of rules. | Better due dates and prioritisation. | M (needs data) |
| 12 | **Pattern roll-up for the CM Office.** Weekly cross-district themes (cluster growth, repeated reopen causes, departments with rising stock replies) as a Hindi brief with every number checked against SQL, like the daily briefing. | The "roll up patterns" part of UC-3 at state level. | S–M |

## Platform and compliance

- **Production deployment:** worker queue instead of FastAPI background tasks, NIC SSO and role-based access for officers, separate database role without UPDATE/DELETE on the audit log, backups as in `docs/BACKUP_RESTORE.md`.
- **DPDP Act 2023:** retention periods per field, consent capture for voice and for status updates, a data-principal request process, and a published privacy notice in Hindi.
- **Observability:** Langfuse dashboards (the hooks exist), alerts on fallback rate, cost per 1,000 complaints and Sahayak latency, and a red-team set that grows from real injection attempts.
- **Reuse beyond 1076:** onboarding kit for other departments and states (domain YAML, guidance YAML, gold and stress sets), so each new domain arrives with its own evaluation.

## What we would measure

Share of complaints auto-routed correctly (by language and district), time to first department
action, reopen rate, share of stock replies, status calls to 1076 avoided by Sahayak, fallback
rate under load, and cost per 1,000 complaints. All of these are already computed or traceable in
SANKET's audit log, traces and scorecard.
