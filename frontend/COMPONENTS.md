# SANKET Frontend — Design System & Component Library

All shared UI primitives live under `/frontend/src/components` and are exported from `@/components`.  
Every themeable color, radius, and font token is centralized in `/frontend/src/styles/tokens.css`. **Do not hardcode hex colors in components or pages.**

---

## 1. Design Tokens (`src/styles/tokens.css`)

| Token | Hex / Value | Semantic Meaning |
| :--- | :--- | :--- |
| `--bg-canvas` | `#0b1120` | Primary dark navy/slate app background |
| `--bg-surface` | `#111827` | Cards, sidebar, topbar, table surface |
| `--bg-elevated` | `#1e293b` | Table headers, active nav items, secondary buttons |
| `--text-primary` | `#f9fafb` | High-contrast primary text |
| `--text-secondary` | `#cbd5e1` | Secondary labels & headers |
| `--text-muted` | `#94a3b8` | Metadata, hints, captions |
| `--accent-primary` | `#f59e0b` | Saffron/amber primary action & active indicator |
| `--urgency-1` .. `--urgency-5` | `#10b981`, `#38bdf8`, `#f59e0b`, `#f97316`, `#ef4444` | Urgency 1 (Low) → 5 (Critical) |
| `--status-auto-routed` | `#10b981` | High-confidence auto-routed ticket |
| `--status-abstained` | `#a78bfa` | Distinct, non-alarming violet for **Needs Human Review / Abstained** |
| `--status-overridden` | `#38bdf8` | Officer-overridden ticket |
| `--status-closed` | `#94a3b8` | Closed ticket (human action only) |

---

## 2. Reusable Components

### `AppShell` (`src/components/AppShell.tsx`)
Persistent sidebar + topbar shell wrapping all routes in `layout.tsx`. Responsive down to tablet (`768px`) with collapsible mobile drawer below `768px`.
- **Props:** `{ children: ReactNode }`

### `Button` (`src/components/Button.tsx`)
Typed button with built-in loading spinner and disabled states.
- **Props:** `ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "destructive"; size?: "sm" | "md" | "lg"; loading?: boolean; children: ReactNode }`

### `ConfidenceBar` (`src/components/ConfidenceBar.tsx`)
0–100% progress bar whose fill color shifts at configurable thresholds (`>= highThreshold` emerald, `>= mediumThreshold` amber, `< mediumThreshold` abstained violet).
- **Props:** `{ value: number; label?: string; highThreshold?: number; mediumThreshold?: number; loading?: boolean; error?: string | null }`

### `UrgencyBadge` (`src/components/UrgencyBadge.tsx`)
Color-coded `U1`–`U5` pill badge.
- **Props:** `{ level: 1 | 2 | 3 | 4 | 5; showLabel?: boolean; loading?: boolean }`

### `StatusChip` (`src/components/StatusChip.tsx`)
Semantic status pill for grievance routing states.
- **Props:** `{ status: "auto_routed" | "abstained" | "overridden" | "closed"; loading?: boolean }`

### `LoadingSkeleton` (`src/components/LoadingSkeleton.tsx`)
Animated skeleton placeholder for cards, table rows, or text blocks.
- **Props:** `{ variant?: "card" | "row" | "block"; lines?: number; height?: number; label?: string }`

### `ErrorBanner` (`src/components/ErrorBanner.tsx`)
Accessible `role="alert"` banner with optional dismiss and retry actions.
- **Props:** `{ title?: string; message: string; dismissible?: boolean; onDismiss?: () => void; onRetry?: () => void }`

### `EmptyState` (`src/components/EmptyState.tsx`)
Centered empty state with optional icon and CTA button.
- **Props:** `{ title: string; description: string; icon?: ReactNode; actionLabel?: string; onAction?: () => void }`

### `DataTable<T>` (`src/components/DataTable.tsx`)
Generic accessible table (`role="region"`, `tabindex="0"`, sticky header) with built-in loading, error, empty, and pagination states.
- **Props:** `{ caption: string; columns: DataTableColumn<T>[]; rows: T[]; rowKey: (row: T) => string; loading?: boolean; error?: string | null; onRetry?: () => void; emptyTitle?: string; emptyDescription?: string; page?: number; pageSize?: number; totalItems?: number; onPageChange?: (nextPage: number) => void }`

### `GrievanceQueueRow` (`src/components/GrievanceQueueRow.tsx`)
Compact queue item cell displaying input mode badge, ticket ID, language tag, and redacted snippet.
- **Props:** `{ item: GrievanceListItem }`

### `OverrideModal` (`src/components/OverrideModal.tsx`)
Officer department/district override form enforcing mandatory structured reason selection and minimum length validation (no auto-close button).
- **Props:** `{ departments: DepartmentOption[]; districts: DistrictOption[]; currentDepartmentId: number | null; currentDistrictId: number | null; submitting?: boolean; onSubmit: (payload) => Promise<void> }`

### `AuditTimeline` (`src/components/AuditTimeline.tsx`)
Chronological timeline rendering immutable `audit_log` entries with actor, model version, confidence snapshot, reason, and timestamp.
- **Props:** `{ entries: AuditLogEntry[]; loading?: boolean }`

### `DistrictMap` (`src/components/DistrictMap.tsx`)
Offline Leaflet GeoJSON choropleth and centroid markers for the 5 UP demo districts shaded via CSS design tokens.
- **Props:** `{ data: HeatmapResponse; selectedDistrictName?: string | null; onSelectDistrict?: (district: DistrictHeatmapItem) => void }`

### `BacklogChart` (`src/components/BacklogChart.tsx`)
Recharts stacked bar chart showing non-closed department backlog by routing status.
- **Props:** `{ items: DepartmentBacklogItem[] }`

### `SpikeAlert` (`src/components/SpikeAlert.tsx`)
Alert banner surface for computed district/category complaint spikes.
- **Props:** `{ spikes: SpikeAlertItem[] }`

### `HindiBriefingPanel` (`src/components/HindiBriefingPanel.tsx`)
Devanagari daily briefing display with timestamp, generation mode indicator, refresh trigger, and expandable source facts verification.
- **Props:** `{ briefing: BriefingResponse | null; loading?: boolean; error?: string | null; onRefresh?: () => void }`

### `VoiceRecorder` (`src/components/VoiceRecorder.tsx`)
Browser microphone recorder with audio file-upload fallback (`.wav`, `.mp3`, `.ogg`, `.webm`, `.m4a`).
- **Props:** `{ disabled?: boolean; onSelectAudio: (file: Blob | File, filename: string) => void; selectedFilename?: string | null }`

### `PhotoUpload` (`src/components/PhotoUpload.tsx`)
Civic-issue photo uploader with local image preview and optional caption input (EXIF stripped server-side).
- **Props:** `{ disabled?: boolean; selectedFile: File | null; caption: string; onSelectFile: (file: File | null) => void; onCaptionChange: (caption: string) => void }`

### `CostMeterWidget` (`src/components/CostMeterWidget.tsx`)
Compact telemetry card showing live `₹/1,000` cost, rolling 24h spend, processed/auto-routed/abstained counts, and per-call-type p95 latencies.
- **Props:** `{ costMeter: CostMeterResponse | null; systemHealth?: SystemHealthMetricsResponse | null; loading?: boolean }`

### `LiveTriagePreview` (`src/components/LiveTriagePreview.tsx`)
Debounced, explainable triage preview from `POST /triage/preview` (offline Sentinel, nothing stored): decision banner, confidence-gate meter against the domain threshold, top-3 department probabilities, district (and how it was found), category, urgency + SLA, PII redaction counts, and word-evidence chips (share of evidence; negative = argues against). Stale results fade while a new request is in flight; requests are aborted on every keystroke.
- **Props:** `{ text: string; debounceMs?: number; minChars?: number; title?: string; subtitle?: string }`
- **Used on:** `/intake` (live, as the citizen types) and `/dashboard/:id` (second-key explanation of the stored redacted text).

### `EvalTrustPanel` (`src/components/EvalTrustPanel.tsx`)
The scorecard's trust layer, rendered from `EvalRunResponse.extra_metrics`: engine-mix bar, reliability diagram (Recharts scatter + diagonal, ECE), coverage-vs-precision curve with the configured threshold, offline Sentinel card (accuracy, coverage @ ≥95% precision, model card) and dual-key card (agreement, vetoes, LLM accuracy when vetoed).
- **Props:** `{ metrics: EvalExtraMetrics }`
