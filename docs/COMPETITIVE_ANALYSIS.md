# SANKET — Competitive Analysis

**For:** Adarsh & Sankalp, before judging (8–9 Dec 2026). Researched 7 Dec 2026.
**Purpose:** what the systems judges already know do, where SANKET is ahead, where it was behind,
and what was built to close the gap.

Claims about other products come from public sources listed at the end. Where a source is
secondary or self-reported, the table says so. Don't present those as facts in the pitch.

---

## 1. Who we are compared with

| System | Who / where | What it is | Source quality |
|---|---|---|---|
| **CPGRAMS + IGMS 2.0** | DARPG (central), AI by IIT Kanpur, launched 2023 | National grievance portal, ~20 lakh grievances/year. AI categorisation, state/district/ministry dashboards, root-cause analysis, draft letters to ministries | Official (PIB, IIT Kanpur) |
| **Samadhan Didi** | DARPG, launched 30 May 2026 | Voice chatbot for filing CPGRAMS grievances, multilingual through Bhashini, classifier trained on CPGRAMS data | Official (AIR, DST) |
| **UP IGRS / Jansunwai + 1076** | Govt of UP, the system SANKET plugs into | Portal plus call centre (capacity 80k inbound / 55k outbound calls a day). After disposal, a feedback call: dissatisfied → escalated per the departmental matrix. Citizens can also rate online with reasons such as "officer did not inspect the site" | Official (UPITE, IGRS GO) + guides |
| ↳ IGRS 2.0 "generic response" detection | UP | Reportedly flags copy-paste officer replies; show-cause notices issued in 2024 | **Unverified** (exam-prep blog only) |
| ↳ Disposal quality debate | UP Assembly, 2025 budget session | Government cited 98% disposal; opposition questioned the *quality* of disposal | Secondary (study material) |
| **Defence grievance AI** | MoD + DARPG + IIT Kanpur | Content understanding, automatic repeat/spam detection | Official (IndiaAI) |
| **JanSaathi / "SunwAI"** | GDG Lucknow hackathon, May 2026 (a direct local peer) | Multi-agent: prompt-security agent, sentiment/distress agent, least-loaded-officer routing, nearby-complaint clustering, Hindi SMS | **Self-reported** listing |
| **SeeClickFix (CivicPlus)** | US 311 CRM | AI category suggestion on the form, photo-based category suggestion, public request map and status | Vendor release notes |
| **World Bank CIVIC prototype** | Design sprint, 2025 | System-wide trends, bottleneck alerts, AI case routing | Blog (prototype) |
| **KPMG India builds** | Consulting deployments | LLM intent understanding, explainable AI, integration with existing grievance systems | Vendor case study |

---

## 2. Feature comparison

✅ = has it · ◐ = partial · — = not found in public sources

| Capability | CPGRAMS / IGMS | UP IGRS | JanSaathi | SeeClickFix | **SANKET (now)** |
|---|---|---|---|---|---|
| AI department routing | ✅ | — (manual) | ✅ (LLM) | ◐ (suggests category) | ✅ LLM + offline Sentinel |
| Independent second model checks the AI | — | — | — | — | ✅ **dual-key veto** |
| Works with no network / no LLM | — | n/a | — | — | ✅ offline Sentinel, ₹0 |
| Explains each decision (word-level) | — | — | — | — | ✅ live evidence chips |
| Measured calibration / abstention | — | — | — | — | ✅ ECE, reliability, coverage-precision |
| Honest hard-test numbers | — | — | — | — | ✅ adversarial stress set |
| Hindi / dialect / Hinglish input | ✅ (Bhashini, 22 languages) | ◐ (call centre) | ✅ | — | ◐ 5 varieties + cross-script bridge |
| Voice intake | ✅ (Samadhan Didi) | ✅ (1076 calls) | — | — | ✅ (ASR endpoint) |
| Photo intake | — | — | — | ✅ | ✅ (vision tags) |
| PII redaction before any model | — | — | — | — | ✅ |
| Prompt-injection defence | — | — | ✅ (agent) | — | ✅ **deterministic guard + fenced prompt + dual-key** |
| Duplicate / repeat detection | ✅ | — | ✅ (nearby) | — | ✅ pgvector clusters |
| Dashboards, spikes, root cause | ✅ | ✅ (CM dashboard) | — | ◐ | ✅ heatmap, spikes, Hindi briefing |
| Drafted text for officials | ✅ (letters) | — | ✅ (SMS) | — | ◐ (Hindi daily briefing) |
| **Grades the officer's "resolved" reply** | — | ◐ (reported, unverified) | — | — | ✅ **Resolution Integrity Check** |
| **Citizen confirms or reopens** | ◐ (appeal) | ✅ (feedback call) | — | ◐ | ✅ **online, with reasons** |
| **Public status tracking** | ✅ | ✅ | — | ✅ | ✅ **`/track`, PII-free, Hindi-first** |
| Officer workload balancing | — | ◐ (escalation matrix) | ✅ | — | — (roadmap) |
| Zero-code new department/domain | — | — | — | ◐ (config) | ✅ YAML adapters that retrain the model |
| Append-only audit, mandatory override reasons | ◐ | ◐ | — | — | ✅ ORM + DB trigger |

---

## 3. Where SANKET was behind (before this round), and what was done

| Gap | Who has it | Why it matters to UP judges | Status |
|---|---|---|---|
| **Nothing after routing.** No resolution, no citizen confirmation, no tracking | IGRS, CPGRAMS, SeeClickFix | UP's open political question is the *quality* of disposal, not routing speed. Ending the story at "routed" leaves out the part judges care about | **Built:** Resolution Integrity Check, citizen confirm/reopen, `/track`, disposal-quality panel |
| **Untrusted text went to the LLM unfenced** | JanSaathi's security agent | A judge can type "ignore previous instructions" live. Without a defence that is a public failure | **Built:** fenced prompt, deterministic guard (Hindi, Hinglish, English), forced human review, `prompt_injection_suspected` audit |
| **100% on an easy test set** | n/a | An expert judge distrusts 100% on synthetic templates | **Built:** 56-case adversarial stress set, reported on `/eval` with its misses |
| **Offline model was weak** (56% cross-validated) | n/a | A weak second key can't credibly veto | **Fixed:** cross-script phonetic bridge + stop-list + 257 examples across 10 departments → **91% CV** (Tourism 45% → 71%) |
| **Devanagari block names unrecognised** | n/a | "चिनहट" didn't resolve to Lucknow | **Fixed:** phonetic matching against Latin block names |
| **Old district names on screen** (Allahabad, Faizabad) | n/a | These are the UP government's own 2018 renames | **Fixed:** current names everywhere a person reads them |
| 22-language voice via Bhashini | Samadhan Didi | Breadth of languages | **Not built.** Partnership item; say so (see §5) |
| Least-loaded officer assignment | JanSaathi, IGRS matrix | Operations | **Not built.** Roadmap |
| Drafted citizen SMS | JanSaathi | Citizen communication | **Partly:** `/track` gives the citizen a Hindi-first status. SMS needs a gateway |

---

## 4. Where SANKET leads, and how to say it in one line each

1. **Two keys, not one.** "No single model can misroute a citizen. An independent offline model must not confidently disagree."
2. **It keeps working offline.** "No Wi-Fi, no API quota? Triage continues locally in milliseconds at ₹0, behind the same gate."
3. **It measures its own honesty.** "We show calibration and a hard stress test, with the misses listed."
4. **It checks the closure, not just the routing.** "Our checker graded the seeded demo replies: copy-paste stock phrases, promises of future work and replies about a different problem are flagged before the citizen sees them, and only the citizen can close a ticket." The seeded replies are synthetic, so read the live counts from the dashboard and don't quote a share as a real-world finding.
5. **Safe against the obvious attack.** "Type 'ignore previous instructions' and watch it go to an officer, while the second model still reads the real complaint."
6. **A new department is a YAML file.** "The offline model retrains itself from the file's examples in about a second."

---

## 5. What not to claim

- Don't say SANKET supports 22 languages. It handles Hindi, Awadhi, Bhojpuri, Urdu-script text, Hinglish and English. Bhashini integration is a deployment item.
- Don't say IGRS has no quality checks. Say "UP already makes feedback calls and reportedly flags generic replies. SANKET does this before the reply reaches the citizen, with stated reasons, and records it in an append-only audit."
- Don't quote the seeded disposal-quality numbers as findings. They come from synthetic demo data generated with illustrative per-department rates.
- Don't call the integrity check "AI". It is deterministic rules plus Sentinel's topic check, and that is a strength: every flag has a stated reason.

---

## 6. Next, ranked by judge impact ÷ effort

| Rank | Feature | Why | Effort |
|---|---|---|---|
| 1 | Learn from officer overrides (each override becomes a Sentinel example, capped and reviewable) | Humans teach the second key; closes the human-in-the-loop story | ~0.5 day |
| 2 | SLA early-warning list (urgency × time-to-breach × cluster heat) per district | Moves from triage to operations | ~0.5 day |
| 3 | Reopen-driven escalation (second reopen escalates per the departmental matrix, as IGRS does) | Matches how UP already works | ~0.5 day |
| 4 | Bhashini ASR/translation adapter | Language breadth matching Samadhan Didi | Partnership + ~1 day |
| 5 | OTP-verified feedback (registered mobile) | Production-grade citizen confirmation | Needs SMS gateway |
| 6 | Split-conformal routing guarantee | A statistical guarantee on misroutes among auto-routed | ~1 day |

---

## Sources

- IIT Kanpur, Intelligent Grievance Monitoring System: https://iitk.ac.in/intelligent-grievance-monitoring-system-igms
- PIB note on IGMS 2.0 (via IIT Kanpur): https://home.iitk.ac.in/~shalab/PressInformationBureau-DARPGIGMS2.pdf
- The Statesman, IGMS 2.0 launch: https://www.thestatesman.com/india/jitendra-singh-launches-intelligent-grievance-monitoring-system-igms-2-0-1503227856.html
- IndiaAI, IIT Kanpur + MoD grievance AI: https://indiaai.gov.in/news/iit-kanpur-defence-ministry-develop-ai-tool-for-grievance-management
- All India Radio, Samadhan Didi launch (30 May 2026): https://newsonair.gov.in/union-minister-jitendra-singh-launches-ai-enabled-cpgrams-voice-chatbot-samadhan-didi/
- DST, Samadhan Didi: https://www.indiascienceandtechnology.gov.in/node/224491
- UPITE, CM Helpline: https://upite.gov.in/Pages/cmhelpline.aspx
- IGRS Government Order: https://jansunwai.up.nic.in/resources/pdf/IGRSGO/IGRSSHASANADESH.PDF
- Business Standard, 1076 launch and call capacity: https://business-standard.com/article/pti-stories/cm-helpline-1076-launched-for-complaint-registration-in-up-119070400935_1.html
- ForumIAS, UP governance and redressal (IGRS 2.0 generic-response claim; secondary): https://forumias.com/blog/governance-redressal-mechanisms-in-up/
- Commudle, JanSaathi AI build listing (self-reported): https://www.commudle.com/builds/jansaathi-ai-autonomous-multilingual-grievance-resolution-agent
- CivicPlus, SeeClickFix release notes (Jan 2026): https://www.civicplus.help/seeclickfix/docs/january-13-2026-seeclickfix-311-crm-release-notes
- World Bank, CIVIC AI-powered grievance redress: https://blogs.worldbank.org/en/governance/civic--amplifying-citizens--voice-through-ai-powered-grievance-r
- KPMG India, intelligent grievance resolution case study: https://kpmg.com/in/en/services/kpmg-case-studies/case-study-transforming-citizen-engagement-through-intelligent-grievance-resolution.html
- DARPG Hackathon 2024 winners: https://event.data.gov.in/darpg-hackathon-2024-winners/
