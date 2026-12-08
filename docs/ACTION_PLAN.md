# SANKET: priority list and phase plan

**Written:** 8 Dec 2026, the first judging day (judging is on 8 and 9 Dec).
**Based on:** live tests of the running system on 8 Dec (results below), the code, and
[COMPETITIVE_ANALYSIS.md](COMPETITIVE_ANALYSIS.md), [ROADMAP.md](ROADMAP.md) and
[KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

**Rule for judging days:** fix what a judge can break; add nothing new that cannot be
tested and rehearsed the same day.

---

## 1. What the live tests showed

| Test (typed like a judge would) | Before the fixes on 8 Dec | Status |
|---|---|---|
| "ladki ke saath roz chhedkhani hoti hai school ke raste me" | Auto-routed to **Education**, urgency 3, by both the LLM and the offline model | Fix written: safety rule + Police department. **Verify (P0-1)** |
| "baadh ka paani gharon me ghus gaya, bachche phanse hain" | Auto-routed to **Jal Nigam → Drainage**, urgency 3, 3-day deadline | Fix written: safety rule. **Verify** |
| "school ke **aage** naali band hai" | Urgency **5 / 1 day**: "aage" (ahead) matched "aag" (fire) | Fixed: whole-word matching. Gold-set urgency MAE 0.400 → 0.333 |
| "pradhan ne jaan se maarne ki dhamki di" | Urgency 3, because of "teacher" in the category name | Fixed: the text is read before the category; threats are safety signals |
| Police, pension, municipal, PM Awas complaints | None recognised as outside the six departments; the ration complaint was auto-routed to Revenue | Four departments added in YAML. **Measure (P0-2)** |
| "tehsil Mohanlalganj", "Basti, Saltaua block" | Held for an officer only because the district was not found | Open (P1-1) |
| The six covered departments, 11 fresh complaints | 11/11 right department, 8 auto-routed | Strength; keep |
| Officer and admin endpoints | Open to anyone who can reach the API | Open (P1-4) |

---

## 2. Priority list

**P0** = must be done before the next judging slot. **P1** = do before judging if time
allows, otherwise say it openly. **P2** = right after the hackathon. **P3** = needs a
department partnership.

| ID | Item | Why | Effort | Status |
|---|---|---|---|---|
| **P0-1** | Run all checks on the urgency and safety changes: backend tests, API and UI end-to-end, the four safety sentences above | Unverified code is the biggest demo risk | 30 min | Code written |
| **P0-2** | Measure the offline model with 10 departments on the gold and hard-case sets; keep the new departments only if the six-department numbers do not drop | Adding classes can lower accuracy on the old ones | 30 min | YAML written |
| **P0-3** | Re-seed the demo data, commit and push | Test complaints are in the database; work must not live on one laptop | 10 min | Last push `7957e1b` |
| **P0-4** | Update claims in `01_one_pager.md` and `README.md`: test counts, OTP/WhatsApp/phone now built, "6/6 out-of-scope held" was only true on our own set, 10 departments | A judge who finds one false claim doubts the rest | 30 min | Open |
| **P0-5** | Before sharing the repo with judges, move internal files out of it: `docs/WINNING_STRATEGY.md`, `docs/JUDGE_QA.md`, `SANKET_MASTER_IMPLEMENTATION_PLAYBOOK.md`, `PHASE_0_INSPECTION_REPORT.md`, `log.md` | They read as coaching notes ("say them before a judge does") | 10 min | Open |
| **P0-6** | Generate a fresh Meta WhatsApp token on the morning of the demo, if the real test number is used | The temporary token lasts 24 hours | 5 min | Open |
| **P0-7** | Rehearse the 6-minute story twice, record a backup video, keep screenshots | The Windows demo machine is fragile | 1 h | Open |
| **P1-1** | Place names: treat "block" and "tehsil" as context for Basti and Banda; add UP's ~350 tehsils and ~826 blocks from LGD | Correct complaints are held only for a missing district | 2–3 h | Open |
| **P1-2** | Tell the LLM how to handle out-of-scope complaints: if no department fits, give department confidence ≤ 0.3 and name the right department in the category | Both models are otherwise forced to pick a wrong department | 30 min | Open |
| **P1-3** | Add 15–20 safety and out-of-scope cases to the hard-case set and report the result on `/eval` | Turns today's failure into a measured strength | 1 h | Open |
| **P1-4** | Simple officer login for the demo (one shared password per role, token in the browser) | "Anyone can resolve a complaint" is an easy judge question | 1.5 h | Open |
| **P1-5** | Pitch focus: intake → two keys → close the loop → citizen on WhatsApp; heatmap and briefing get 20 seconds | Too many features dilute the story | 30 min | Open |
| **P2-1** | Learn from officers: each override becomes a reviewed training example | The second key improves with use | 0.5 day | Roadmap |
| **P2-2** | SLA early warning: urgency × time to breach × cluster size | Moves from triage to operations | 0.5 day | Roadmap |
| **P2-3** | Second reopen escalates up the departmental matrix, as IGRS does | Matches how UP works | 0.5 day | **Done 8 Dec** (loop watchdog; also SLA escalation L2 → L4, see END_TO_END_LOOPS.md §9) |
| **P2-4** | Split complaints with two problems ("bijli bhi, handpump bhi") into two tickets | Today one department gets both | 1 day | Open |
| **P2-5** | Transcribe WhatsApp voice notes with Whisper | Many citizens send voice, not text | 0.5 day | Open |
| **P2-6** | Move chat sessions, call state, webhook de-duplication and the outbox to Redis or the database | They are lost on restart and break with several workers | 1 day | Open |
| **P2-7** | Blind evaluation: 50–100 complaints written by people outside the team, scored once and published with the misses | Our gold set is synthetic and the hard set is ours | 1 day + volunteers | Open |
| **P2-8** | Capture the citizen's number at intake (encrypted) and send the OTP only to it | Today the first verified number owns a complaint | 0.5 day | **Done 8 Dec** (web + CSC, with consent; it claims the complaint until verified) |
| **P2-9** | Split the 1.2 MB frontend bundle by route; check citizen pages on a phone screen | Citizens use low-end phones | 0.5 day | Open |
| **P2-10** | Conformal routing: a stated maximum error rate among auto-routed complaints | A strong, rare statistical claim | 1 day | Roadmap |
| **P3-1** | Real 1076 / Jansunwai data: anonymised tickets with resolutions, to retrain, evaluate and learn urgency | Every accuracy claim today is on synthetic data | Partnership | — |
| **P3-2** | Read/write API to IGRS; NIC SSO and role-based access for officers | Production integration | Partnership | — |
| **P3-3** | Verified WhatsApp Business account, approved templates, DLT-registered SMS fallback, Indian number or the 1076 line through a licensed provider | Real citizen channels in India | 2–6 weeks | Plan in [PLAN_PHONE_MESSAGING_INDIA.md](PLAN_PHONE_MESSAGING_INDIA.md) |
| **P3-4** | Bhashini for speech and translation in more languages; self-hosted Indic speech in the state data centre | Language breadth like Samadhan Didi; speech stays in the state | Partnership + 1 day | Roadmap |
| **P3-5** | DPDP Act compliance: notices, retention, deletion on request, data-processing records | Legal requirement for citizen data | 1–2 weeks | — |
| **P3-6** | Deployment in the UP State Data Centre or a MeitY-empanelled cloud, load test, security audit (CERT-In empanelled) | Government go-live conditions | 3–6 weeks | — |
| **P3-7** | All UP departments, not ten; reconcile ration (Food & Civil Supplies vs Revenue) with the real IGRS taxonomy | "Universal" engine | Ongoing, YAML only | — |

---

## 3. Phase plan

### Phase 0: make today's fixes safe (now, about 2 hours)
P0-1 → P0-2 → P0-3 → P0-4 → P0-5 → P0-6.
**Done when:** all tests pass, the four safety sentences go to an officer with the 112
advice, gold and hard-set numbers are not lower than before, everything is pushed, and the
documents match the code.

### Phase 1: close what a judge can break (rest of 8 Dec, 4–6 hours)
P1-2 and P1-3 first (small, and they back the safety story with numbers), then P1-1, then
P1-4 if time remains. End with P0-7 and P1-5: rehearse and record.
**Done when:** a judge typing safety, police, pension or tehsil complaints gets a correct or
honestly held result, and the hard-set card on `/eval` shows it.

**Freeze at the end of Phase 1.** On 9 Dec only fix bugs found in rehearsal.

### Phase 2: after the hackathon (weeks 1–3)
- **Week 1:** P2-1, P2-2, P2-3. Officers' work becomes data, and escalation follows UP's rules.
- **Week 2:** P2-4, P2-5, P2-8. Citizen experience: multi-issue complaints, WhatsApp voice notes, ownership from intake.
- **Week 3:** P2-6, P2-7, P2-9, P2-10. Production robustness and an evaluation others can trust.

**Done when:** a blind evaluation is published, state survives restarts, and officer
overrides feed the model.

### Phase 3: pilot with a department (months 1–3, needs the partnership)
1. **Month 1:** P3-1 data agreement and anonymised data; P3-5 DPDP work; P3-7 full taxonomy.
2. **Month 2:** P3-2 IGRS API and SSO; P3-3 channel registrations (they take weeks, so start in month 1).
3. **Month 3:** P3-6 deployment and audit; a shadow pilot in one or two districts, where SANKET suggests and officers decide, measuring misroutes and reopen rates against the current process; then P3-4 for more languages.

**Done when:** a two-district shadow pilot reports misroute and reopen rates against the current process.

---

## 4. What not to do now
- Bhashini, fine-tuning or new AI models: they need partners or data, and cannot be tested today.
- Big refactors or UI redesigns.
- New features on 9 Dec.
