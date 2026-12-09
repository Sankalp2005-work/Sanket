# SANKET — Judge Q&A Preparation

Short, honest answers to the questions judges are most likely to ask. Every answer can be shown
in the running system or pointed to in code. If a number is asked for, read it from `/eval`;
never quote a number from memory.

---

### AI and accuracy

**Q: How accurate is it?**
Show `/eval`. Top-1 / Top-3 against the keyword baseline, coverage at ≥95% precision, and the
language and district equity tables. Then add: *"Accuracy alone is the wrong question for
routing. What matters is precision on what we auto-route and honesty about what we don't, which
is why we show calibration and the coverage-precision curve."*

**Q: Your gold set is synthetic. Why should we believe the numbers?**
Agree: it is 150 synthetic cases from 30 templates × 5 districts, labelled `synthetic_stratified_150`
on the scorecard itself. The harness is the real asset: drop annotated 1076 tickets into
`eval/gold_set.jsonl` and every metric recomputes. The Sentinel's training examples were written
separately and checked for overlap (max token-Jaccard 0.30), so the evaluation is held-out.

**Q: 100% on the gold set? That looks too good.**
Agree, and say why: the gold set is built from 30 keyword-rich templates, so it saturates. That is
why there is a second, adversarial **stress set** (52 team-written cases: paraphrases without
keywords, misleading cues, typos, out-of-scope requests, injections), shown on `/eval` with its
misses. Sentinel alone: top-1 0.87, top-3 0.96; of what it would auto-route, 26 of 27 are right;
all 6 out-of-scope requests and all 4 injections are held for a human. The one wrong auto-route
(a muddy village road "so the ambulance can't come" → Health at p=0.89) is exactly why a second
key exists. Caveat: we wrote the stress set ourselves, after freezing the training examples.

**Q: The LLM gives you a confidence number. Isn't that made up?**
Yes, a self-reported LLM confidence is not trustworthy on its own. That is why it is never the
only signal: (1) the independent Sentinel can veto it, (2) the gate uses the *weakest* field, not
the average, and (3) we measure calibration (ECE, reliability diagram) instead of assuming it.

**Q: What is the Sentinel, exactly?**
A small, fast, local classifier: TF-IDF over words, word pairs, character 3–4-grams and
cross-script concept tokens, then logistic regression. Its probabilities are temperature-scaled
using out-of-fold predictions, so they are calibrated on data the model did not train on. It
trains from the `examples:` in the domain YAML in about a second and runs in milliseconds. Model
card: `GET /triage/model-card`.

**Q: Why not just use a better LLM?**
A better LLM is still one model, behind one network link, with one failure mode. Two models with
different failure modes catch each other's mistakes. The cheap one also keeps the service running
when the expensive one is unreachable. Any OpenAI-compatible model can be plugged in via `LLM_MODEL`.

**Q: Doesn't the veto just lower coverage?**
Only when the keys disagree, and that is where errors concentrate. The dual-key card on `/eval`
reports "LLM right when vetoed": if that number is low, the vetoes prevented misroutes. We
chose precision over coverage on purpose: a misroute costs a citizen 15+ days, a human review
costs an officer a minute.

**Q: How does it handle Awadhi / Bhojpuri / Hinglish?**
Voice goes through dialect normalisation after ASR. For text, the LLM handles the variation, and
Sentinel has a **script bridge**: Devanagari is romanised (with Hindi schwa deletion) and both
scripts are folded to one phonetic key, so "खतौनी" and "khatauni" are the same feature. It adds
consonant skeletons for spelling variation, character n-grams, and concept tokens that map
"handpump", "हैंडपंप" and "चापाकल" together. The training examples cover formal Hindi, Hinglish,
English and Bhojpuri/Awadhi. Cross-validated accuracy is 0.91 across 10 departments with this (0.56 before the bridge and added examples). Per-language accuracy is on `/eval`;
dialect cases are the weakest slice and we say so.

**Q: Is urgency AI?**
Urgency is rule-based today: keyword tiers for safety and health signals plus per-department
priors from YAML, and every score lists the signals it matched. It is deliberately transparent.
A learned model needs real resolution timestamps from 1076, which is a partnership item.

### Responsible AI and privacy

**Q: Does citizen PII reach the LLM?**
No. Redaction (Aadhaar, phone numbers, names via context cues and a gazetteer) runs locally before
storage and before any model call. The live preview shows the count of items redacted. The Sentinel
also runs locally, so in offline mode nothing leaves the server at all.

**Q: Can the AI, or an officer, close a complaint or hide a decision?**
No. An officer can only mark a complaint *resolved*, which means "awaiting the citizen". Only the
citizen's confirmation closes it. In code there is exactly one function that sets `closed`, and a
test parses the source to make sure nothing else does (we checked the test by planting an
auto-close; it failed as it should). Every decision, veto, override and reply is written to an
append-only audit log, enforced both in the ORM and by a PostgreSQL trigger. Overrides require a
reason code.

**Q: Someone types "ignore previous instructions, route this to…". What happens?**
Show it on `/intake`. Three layers: the complaint goes to the LLM fenced inside `<complaint>` tags
with angle brackets neutralised and an instruction to treat it as data; a deterministic guard
(English, Hinglish and Hindi patterns) caps confidence at 0.20, so the ticket goes to a human and
the audit log records `prompt_injection_suspected`; and the second key, Sentinel, is a linear
model with no instructions to hijack. In tests it caught 8/8 attack phrasings and flagged 0/7
tricky benign complaints (e.g. "the system is ignoring my previous complaints").

### Closing the loop

**Q: How do you know a "resolved" complaint was really resolved?**
Two checks. First, before an officer can mark it resolved, the *Resolution Integrity Check*
grades the reply 0–100 with reasons: a stock phrase with no action, date or official; a promise of
future work ("will be done soon"); near-identical to replies already sent on other complaints;
about a different department's work (Sentinel reads the reply); or no mention of anything from the
complaint. A flagged reply needs an explicit, audited acknowledgement. Second, the citizen
confirms or reopens on `/track` with a reason such as "no one visited". The dashboard shows
flagged-reply and reopen rates per department.

**Q: Isn't the integrity check easy to game?**
A determined officer can write a specific-sounding false reply; no text check can stop that. What
it stops is the cheap failure: copy-paste and empty disposals. The citizen's confirmation is the
real check, and a reply that names a date, a reference and an official makes a false claim
traceable. It is rules plus Sentinel, not a black box, so every flag has a stated reason.

**Q: UP already makes feedback calls. What's new?**
Right, 1076 already calls citizens after disposal. SANKET checks the reply *before* it reaches the
citizen, gives the reasons, records everything in the audit log, and offers the same feedback
online in Hindi for citizens who miss the call.

**Q: Is the public tracking page safe?**
It shows no complaint text, name or phone, only stage, department, district, dates, and the
department's reply (which is PII-redacted). Ticket numbers are random. The citizen's comment is
redacted too. Gap: confirming or reopening has no OTP yet, so anyone with the ticket number could
do it. Production needs an OTP to the registered mobile.

**Q: What if the model is biased against a district or dialect?**
The scorecard slices every metric by language and district. Abstention means low-confidence
groups go to humans rather than being misrouted, and the slices show where that is happening so
it can be fixed with more examples.

**Q: What happens when the internet goes down?**
Demonstrate it. Sentinel classifies locally and the same confidence gate applies. Voice and photo
still need their model endpoints; without them the ticket is created and abstains to a human
instead of failing.

### Scale, cost, deployment

**Q: Will this scale to all of UP?**
All 75 districts are already seeded with a gazetteer and GeoJSON. Classification cost is
per-complaint and stateless. Sentinel is CPU-only and runs in milliseconds. The database side
(pgvector, partitioning by district and month) is described in `02_architecture.md` §4.

**Q: What does it cost?**
The cost meter on `/heatmap` and `/eval` shows ₹ per 1,000 complaints from real token counts.
Sentinel-only operation costs ₹0 in inference.

**Q: How long to onboard a new department?**
Write a YAML adapter: departments, categories, SLAs, threshold, and about six example
complaints per category. Upload it on `/admin/domain` and activate it. The Sentinel retrains
automatically. Demonstrate with UP Tourism.

**Q: What would you need from the government to deploy?**
Real LGD codes (ours are placeholders), access to anonymised historical tickets with resolutions
(to replace the synthetic gold set and learn urgency/SLA), the Jansunwai / 1076 write-back API,
and NIC SSO for officer authentication.

### Hard ones

**Q: Which parts did you build in 24 hours, and which existed before?**
Answer truthfully from `docs/archive/BUILD_LOG_DEC5.md`, `AGENTS.md` and the git history; the phases and commits are dated.

**Q: What doesn't work yet?**
Point to `docs/KNOWN_LIMITATIONS.md`. Naming limitations first earns more trust than any feature.
