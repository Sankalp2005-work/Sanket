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
