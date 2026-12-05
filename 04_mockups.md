# SANKET — UI Screen Specifications & Mockups

**Visual Design System:** Dark Government Operations Portal (*NIC / UP Control Room aesthetic*).  
- **Palette:** Deep Slate Background (`#0B1120`), Elevated Card Surface (`#111827`), Subtle Border (`#1F2937`), Primary Saffron/Amber Accent (`#F59E0B`), Verification Emerald (`#10B981`), Abstention/Warning Gold (`#FBBF24`), Critical Urgency Crimson (`#EF4444`), Crisp Off-White Text (`#F9FAFB`), Muted Metadata (`#9CA3AF`).  
- **Typography:** `Inter` for English/UI metrics, `Noto Sans Devanagari` for Hindi/Awadhi/Bhojpuri text and daily briefings, `JetBrains Mono` for Ticket IDs, LGD codes, and confidence percentages.

---

## Screen 1: Citizen & Operator Intake Interface

### Purpose
Allows citizens or 1076 call-center operators to submit a grievance via **text, voice note, or civic photo** and immediately observe SANKET’s transparent, step-by-step triage pipeline.

### Layout Structure
- **Top Bar:** SANKET logo + tagline (*"Har complaint ek signal hai — SANKET usse samajhta hai"*), active **Domain Adapter Pill** (live toggle dropdown: `CM Helpline 1076` ↔ `UP Tourism`), and **Language Selector** (`Hindi | Awadhi | Bhojpuri | English`).
- **Center Split (2-Column, 55% / 45%):**
  - **Left Column — Multimodal Input Card:**
    - **Text Area:** Placeholder *"Apni shikayat yahan likhein (Hindi, Awadhi, Bhojpuri, ya English mein)..."* with live script badge (`Devanagari` / `Latin`).
    - **Voice Record Bar:** Large tactile microphone button (`Record Voice Note`) with live waveform visualizer, timer (`00:18 / 00:30`), and sample pre-loaded Awadhi audio clips for 1-click demo testing.
    - **Photo Dropzone:** Drag-and-drop civic photo uploader with thumbnail preview (e.g., unfinished Anganwadi building or waterlogged road).
    - **Primary CTA:** Full-width amber button **`Submit & Triage with SANKET`**.
  - **Right Column — Live Pipeline Stepper & Result Card:**
    - **4-Step Animated Progress Tracker:**  
      1. `ASR & Dialect Normalizer` (shows raw vs. normalized transcript if voice)  
      2. `PII Redactor` (displays green shield: *"1 phone number masked before AI"*)  
      3. `Canonicaliser & Dedup` (extracts `GrievanceObject` + checks `pgvector` clusters)  
      4. `Confidence Gate & Router` (`AUTO_ROUTED` or `ABSTAINED_HUMAN_REVIEW`)
    - **Result Card:**
      - **Ticket ID:** `TKT-LKO-0041` (monospace) + **District/Block LGD:** `Lucknow (157) • Ward 12`
      - **Routed Department:** `UP Jal Nigam` with **Confidence Pill (`94%`)**
      - **Urgency Badge:** `Urgency 4/5 — High` (orange/crimson badge) + **Estimated SLA:** `48 Hours`
      - **Duplicate Heat Banner (if matched):** *"Merged into Master Ticket #TKT-LKO-0041 (47 similar complaints)"*
      - **Routing Reason:** Clear 1-sentence explanation citing text/visual evidence.

---

## Screen 2: Officer Dashboard — Queue View

### Purpose
Primary workspace for Block/District Nodal Officers and 1076 Supervisors to review **abstained tickets**, inspect **auto-routed decisions**, merge/monitor **duplicate clusters**, and execute **human overrides**.

### Layout Structure
- **Top Filter Toolbar:**
  - Dropdown filters: **Department** (`All | Jal Nigam | PWD | UPPCL | WCD | Health | Nagar Nigam`), **District** (`All 5 MVP Districts`), **Urgency** (`5 - Critical` down to `1`), **Status** (`Needs Human Review (Abstained) | Auto-Routed | Overridden`), and **Date Range**.
  - Quick toggle pill: **`Show Abstained First`** (default ON).
- **Main Split Workspace (40% Left Queue List / 60% Right Detail Inspector):**
  - **Left Panel — Incoming Grievance Queue:**
    - Compact scrollable cards sorted by Urgency × Cluster Heat Score.
    - Each card displays:
      - **Input Mode Icon:** Microphone (Voice), Document (Text), or Camera (Photo).
      - **Urgency Badge:** Color-coded `U5` to `U1` pill.
      - **2-Line Snippet:** Redacted Hindi summary (e.g., *"Ward 12 ka handpump 3 mahine se kharab hai..."*).
      - **Confidence Progress Bar:** Thin horizontal bar (`94%` green vs. `61%` amber `ABSTAINED`).
      - **Master Ticket Indicator:** Glowing amber badge **`47 similar complaints merged`** on clustered items.
      - **Suggested Department:** e.g., `→ UP Jal Nigam`.
  - **Right Panel — Ticket Inspector & Override Controls:**
    - **Evidence Section:** Displays redacted text, dialect-normalized transcript (if voice), and visual evidence tags (`["unfinished_construction", "no_roof"]`) beside the uploaded photo.
    - **AI Reasoning Box:** Explicit `routing_reason` or `abstention_reason` (e.g., *"Abstained: Department WCD (91%), but District LGD missing (42%)"*).
    - **Confidence Breakdown:** Mini horizontal bars for `Department`, `Category`, `District`, `Block`, `Urgency`.
    - **Human Override Bar (Sticky Footer):**
      - Department selector dropdown + District/Block selector.
      - **Mandatory Override Reason Dropdown:** `Wrong Department | Multi-Department Split | Wrong District/Block | Insufficient Info | Other`.
      - Green **`Confirm & Route`** button and Amber **`Save Override (Logs to Audit Trail)`** button. *(No "Auto-Close" button exists, enforcing the No Auto-Closure policy.)*

---

## Screen 3: District Heatmap, Insights & Eval Scorecard

### Purpose
Executive command view for Department Heads, District Magistrates, and CM Office leadership to spot geographic spikes, read the **Hindi Daily Briefing**, track department backlogs, and monitor live AI quality and cost.

### Layout Structure (2×2 Responsive Grid + Top KPI Strip)
- **Top KPI Strip (4 Cards):**
  1. `Total Complaints Processed` (`1,542`)
  2. `Auto-Routed @ ≥95% Precision` (`62.4%`)
  3. `Active Spike Clusters` (`7 Hotspots`)
  4. **Live Cost Meter:** **`₹42.80 / 1,000 complaints`** *(₹66.00 spent today • 1,542 processed • 962 auto-routed)*
- **Top-Left Quadrant — UP District Heatmap (Leaflet):**
  - Interactive GeoJSON map of Uttar Pradesh highlighting the 5 active districts (`Lucknow`, `Varanasi`, `Sultanpur`, `Gorakhpur`, `Chitrakoot`) with choropleth density shading (dark teal → amber → crimson).
  - Clicking any district filters the adjacent charts and displays ward/block hotspot pins.
- **Top-Right Quadrant — Spike Alert & Top 5 Categories:**
  - **Pulsing Alert Banner:** *"SPIKE ALERT: Ward 12 Waterlogging & Handpump — 34 complaints in 48 hours (Heat Score: 47). Escalate to Jal Nigam EE?"* with one-click **`Escalate Master Ticket`** button.
  - **Top 5 Complaint Categories This Week:** Horizontal bar chart showing volume + week-over-week `%` change.
- **Bottom-Left Quadrant — Auto-Generated Hindi Daily Briefing (*Dainik Samiksha*):**
  - Clean Devanagari card with speaker/copy icon, displaying a concise 5-line morning summary for department heads:
    > *"आज की मुख्य समीक्षा: लखनऊ के वार्ड 12 में पेयजल व जलभराव की 34 नई शिकायतें दर्ज हुई हैं। सुल्तानपुर के कुड़ेभार ब्लॉक में सड़क क्षति के मामलों में 22% की वृद्धि देखी गई। कुल 62.4% शिकायतें स्वतः सही विभाग को भेजी गईं, जबकि 37.6% अस्पष्ट मामलों को मानव समीक्षा हेतु रोका गया।"*
- **Bottom-Right Quadrant — Department Backlog & Live Eval Scorecard Tab:**
  - **Department Backlog Bar Chart:** Stacked bars comparing `Auto-Routed`, `Human Review`, and `Cluster Merged` across the 6 departments.
  - **Eval Scorecard Toggle:** Switches to live `pytest` results from the 150-case gold set (Top-1 `86.7%` vs. Baseline `42.0%`, Urgency MAE `0.54`, Cluster Purity `0.92`, p95 Latency `1.9s`, and Language Equity breakdown for Hindi / Awadhi / Bhojpuri).
