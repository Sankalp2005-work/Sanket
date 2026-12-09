/** Lifecycle: pending -> auto_routed | abstained -> overridden -> resolved (awaiting citizen)
 * -> closed (citizen confirmed) | reopened (citizen says not fixed) -> resolved ... */
export type GrievanceStatusValue =
  | "pending"
  | "auto_routed"
  | "abstained"
  | "overridden"
  | "resolved"
  | "reopened"
  | "closed";

export type ComponentHealthStatus =
  | "healthy"
  | "degraded"
  | "unhealthy"
  | "not_configured";

export interface ComponentHealth {
  status: ComponentHealthStatus;
  detail: string;
}

export interface HealthResponse {
  status: "healthy" | "degraded" | "unhealthy";
  service: string;
  version: string;
  timestamp: string;
  /** "demo" on a public demo server (synthetic data): the app shows a banner. */
  app_env?: "development" | "demo" | "production";
  components: {
    api: ComponentHealth;
    database: ComponentHealth;
    redis: ComponentHealth;
  };
}

export type IntakeLanguage = "auto" | "hi" | "en" | "ur" | "awadhi" | "bhojpuri";

export type FilingSource = "web" | "qr" | "pwa";

/** Optional mobile number for the WhatsApp receipt and updates (web form or CSC helper). */
export interface FilingContact {
  contact_phone?: string | null;
  contact_consent?: boolean;
  callback_consent?: boolean;
  /** Filed by a CSC operator or helper on the citizen's behalf. */
  assisted?: boolean;
  /** Entry point when filing on the web (browser, scanned QR poster, or installed PWA). */
  source?: FilingSource | null;
}

export interface TextGrievancePayload extends FilingContact {
  text: string;
  language?: IntakeLanguage;
}

export interface GrievanceCreateResponse {
  ticket_id: string;
  domain?: string;
  grievance_id: number;
  status: GrievanceStatusValue;
  detected_language: string;
  redacted_text?: string | null;
  transcription_confidence?: number | null;
  evidence_tags?: string[] | null;
  tag_confidence?: number | null;
  abstention_reason?: string | null;
  /** The ticket as digits only, for the phone line keypad. */
  phone_code?: string | null;
  /** Set when the complaint signals danger to someone: show the 112 advice prominently. */
  safety_alert?: string | null;
  /** Masked number linked to the complaint at filing. */
  contact_linked?: string | null;
  callback_status?: string | null;
  /** Lets this browser read the complaint back while the AI triages it. */
  receipt_token?: string | null;
}

export interface GrievanceDetail {
  id: number;
  ticket_id: string;
  domain?: string;
  raw_text_redacted: string;
  input_mode: string;
  language: string;
  department_id: number | null;
  department_name?: string | null;
  department_code?: string | null;
  category: string | null;
  subcategory: string | null;
  district_id: number | null;
  district_name?: string | null;
  block_id: number | null;
  block_name?: string | null;
  urgency_score: number | null;
  sla_days: number | null;
  transcription_confidence?: number | null;
  evidence_tags?: string[] | null;
  tag_confidence?: number | null;
  status: GrievanceStatusValue;
  overall_confidence?: number | null;
  cluster_id?: number | null;
  duplicate_count?: number | null;
  routing_reason?: string | null;
  processing_stage?: "processing" | "canonicalised" | "needs_manual_classification";
  field_confidences?: Record<string, number>;
  created_at: string;
  updated_at: string;
}

export interface GrievanceListItem {
  id: number;
  ticket_id: string;
  domain?: string;
  snippet: string;
  input_mode: string;
  language: string;
  department_id: number | null;
  department_name: string | null;
  department_code: string | null;
  district_id: number | null;
  district_name: string | null;
  category: string | null;
  urgency_score: number | null;
  sla_days: number | null;
  overall_confidence: number | null;
  cluster_id: number | null;
  duplicate_count: number | null;
  status: GrievanceStatusValue;
  created_at: string;
}

export interface GrievanceListResponse {
  items: GrievanceListItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface GrievanceListParams {
  department_id?: number;
  district_id?: number;
  min_urgency?: number;
  max_urgency?: number;
  status?: string;
  date_from?: string;
  date_to?: string;
  abstained_first?: boolean;
  limit?: number;
  offset?: number;
  /** Ticket number or keypad phone code (helpline lookup while the caller is on the line). */
  ticket?: string;
}

export interface GrievanceOverridePayload {
  new_department_id: number;
  new_district_id?: number | null;
  reason: string;
  officer_id?: string;
}

export interface AuditLogEntry {
  id: number;
  grievance_id: number;
  action: string;
  actor: string;
  model_version: string | null;
  confidence_at_action: number | null;
  reason: string;
  created_at: string;
}

export interface DepartmentOption {
  id: number;
  name: string;
  code: string;
  domain: string;
}

export interface DistrictOption {
  id: number;
  name: string;
  lgd_code: string;
}

export interface FilterMetaResponse {
  active_domain: string;
  departments: DepartmentOption[];
  districts: DistrictOption[];
}

export interface DistrictHeatmapItem {
  district_id: number;
  district_name: string;
  lgd_code: string;
  total_count: number;
  auto_routed_count: number;
  abstained_count: number;
  overridden_count: number;
  high_urgency_count: number;
  centroid: [number, number];
}

export interface HeatmapResponse {
  districts: DistrictHeatmapItem[];
  geojson: {
    type: "FeatureCollection";
    features: Array<{
      type: "Feature";
      properties: Record<string, unknown>;
      geometry: {
        type: string;
        coordinates: unknown;
      };
    }>;
  };
}

export interface CategoryTrendItem {
  category: string;
  count: number;
  share_pct: number;
}

export interface DepartmentBacklogItem {
  department_id: number;
  department_code: string;
  department_name: string;
  open_total: number;
  auto_routed_count: number;
  abstained_count: number;
  overridden_count: number;
  pending_count: number;
  /** Officer replied; awaiting the citizen's confirmation (still open). */
  resolved_count?: number;
  /** Citizen said the problem is not fixed. */
  reopened_count?: number;
}

export interface SpikeAlertItem {
  district_id: number;
  district_name: string;
  department_id: number | null;
  department_name: string | null;
  category: string;
  complaint_count: number;
  window_hours: number;
  threshold: number;
  alert_message: string;
}

export interface DomainDepartmentOption {
  code: string;
  name: string;
  default_sla_days: number;
  default_urgency_prior: number;
  categories: string[];
}

export interface DomainConfigSummary {
  id: number;
  domain_name: string;
  display_name: string;
  is_active: boolean;
  activated_at: string | null;
  created_at: string;
  abstention_threshold: number;
  departments: DomainDepartmentOption[];
  yaml_content: string;
}

export interface EvalSliceMetrics {
  count: number;
  top1_accuracy: number;
  top3_accuracy: number;
  baseline_top1: number;
  coverage: number;
  precision_on_routed: number;
  urgency_mae: number;
}

export interface EvalRunResponse {
  id: number;
  run_at: string;
  gold_set_size: number;
  gold_set_provenance: string;
  top1_accuracy: number;
  top3_accuracy: number;
  coverage_at_precision: number;
  configured_threshold_coverage: number;
  configured_threshold_precision: number;
  urgency_mae: number;
  cluster_purity: number;
  p95_latency_ms: number;
  cost_per_1000: number;
  baseline_metrics: {
    top1_accuracy: number;
    top3_accuracy: number;
    coverage: number;
    abstention_capable: boolean;
  };
  by_language: Record<string, EvalSliceMetrics>;
  by_district: Record<string, EvalSliceMetrics>;
  notes: string | null;
  extra_metrics?: EvalExtraMetrics;
}

export interface CalibrationBin {
  lo: number;
  hi: number;
  count: number;
  avg_confidence: number;
  accuracy: number;
}

export interface CalibrationReport {
  ece: number | null;
  n: number;
  bins: CalibrationBin[];
}

export interface RiskCoveragePoint {
  tau: number;
  coverage: number;
  precision: number;
}

export interface SentinelModelCard {
  model_version: string;
  domain: string;
  algorithm: string;
  departments: number;
  labels: number;
  train_examples: number;
  train_documents: number;
  temperature: number;
  cv_department_accuracy: number | null;
  cv_nll: number | null;
  veto_min_confidence: number;
  trained_at: string;
  train_ms: number;
  examples_per_department?: Record<string, number>;
  context_source?: string;
}

/** Present on eval runs recorded after the Sentinel / dual-key upgrade (migration 0007). */
export interface StressSummary {
  cases: number;
  in_scope: number;
  top1_accuracy: number | null;
  top3_accuracy: number | null;
  /** Keyword baseline on the same cases (absent in runs recorded before it was added). */
  baseline_top1_accuracy?: number | null;
  baseline_top3_accuracy?: number | null;
  gate_coverage: number | null;
  gate_precision: number | null;
  accuracy_by_kind: Record<string, number | null>;
  out_of_scope: number;
  out_of_scope_held_for_review: number | null;
  injection_cases: number;
  injection_caught: number | null;
  safety_cases?: number;
  safety_alerted?: number | null;
  safety_held_for_review?: number | null;
  safety_misses?: string[];
  threshold: number;
  misses: { case_id: string; kind: string; expected: string; predicted: string | null; confidence: number }[];
}

export interface EvalExtraMetrics {
  /** Adversarial stress set (eval/stress_set.jsonl); absent on runs recorded before it existed. */
  stress?: StressSummary | null;
  engine_mix: Record<string, number>;
  threshold: number;
  calibration: CalibrationReport;
  risk_coverage: RiskCoveragePoint[];
  district_accuracy: number;
  district_coverage: number;
  gazetteer_district_accuracy: number;
  sentinel: {
    available: boolean;
    top1_accuracy: number;
    top3_accuracy: number;
    coverage: number;
    precision_on_routed: number;
    coverage_at_95_precision: number;
    calibration: CalibrationReport;
    model_card: SentinelModelCard | null;
  };
  dual_key: {
    evaluated: number;
    agreement_rate: number;
    vetoes: number;
    unverified: number;
    llm_accuracy_when_agree: number | null;
    llm_accuracy_when_vetoed: number | null;
    llm_accuracy_when_unverified: number | null;
  } | null;
}

export interface TriageDepartmentScore {
  code: string;
  name: string;
  probability: number;
}

export interface TriagePreviewResponse {
  domain: string;
  redacted_text: string;
  pii_counts: Record<string, number>;
  language: string;
  has_signal: boolean;
  department: TriageDepartmentScore | null;
  ranking: TriageDepartmentScore[];
  category: string | null;
  category_confidence: number;
  district: {
    district: string | null;
    /** Current official name; the database keeps GeoJSON names such as Faizabad. */
    display_name: string | null;
    confidence: number;
    via: "district" | "block" | "locality" | "ambiguous" | "none";
    block: string | null;
    candidates: string[];
  };
  urgency: { score: number; sla_days: number; signals: string[]; safety?: string[] };
  /** Deterministic prompt-injection guard; when suspected the ticket always goes to an officer. */
  injection: { suspected: boolean; signals: string[]; excerpts: string[] };
  evidence: Array<{ token: string; weight: number }>;
  overall_confidence: number;
  weakest_field: string;
  threshold: number;
  decision: "auto_route" | "human_review";
  decision_reason: string;
  model_version: string;
  latency_ms: number;
  context_source: "database" | "config_file";
}

export interface CostMeterResponse {
  window_hours: number;
  total_spend_inr: number;
  total_ai_calls: number;
  complaints_processed: number;
  auto_routed_count: number;
  abstained_count: number;
  overridden_count: number;
  cost_per_1000_inr: number;
}

export interface SystemHealthMetricsResponse {
  window_hours: number;
  total_calls: number;
  overall_error_rate: number;
  per_call_type: Array<{
    call_type: string;
    call_count: number;
    error_count: number;
    error_rate: number;
    p95_latency_ms: number;
    p99_latency_ms: number;
  }>;
}

export interface BriefingResponse {
  briefing_hi: string;
  generated_at: string;
  generation_mode: "llm" | "template_fallback";
  validation_notes: string | null;
  source_facts: {
    window_days: number;
    total_complaints: number;
    total_open_backlog: number;
    auto_routed_count: number;
    abstained_count: number;
    overridden_count: number;
    districts: Array<{ name: string; total: number; high_urgency: number }>;
    top_categories: Array<{ category: string; count: number; share_pct: number }>;
    department_backlog: Array<{
      department: string;
      code: string;
      open_total: number;
      abstained: number;
    }>;
    active_spikes: Array<{
      district: string;
      category: string;
      count: number;
      window_hours: number;
    }>;
  };
}

export class ApiError extends Error {
  statusCode: number;

  constructor(statusCode: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.statusCode = statusCode;
  }
}

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ??
  import.meta.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://localhost:8001";

// ----------------------------------------------------------------------------- officer access
// When the server sets OFFICER_ACCESS_KEY, officer pages send it as X-Officer-Key. It is kept
// in this browser's localStorage after the officer enters it once.
const OFFICER_KEY_STORAGE = "sanket-officer-key";
export const OFFICER_KEY_REQUIRED_EVENT = "sanket:officer-key-required";

export function getOfficerKey(): string | null {
  try {
    return localStorage.getItem(OFFICER_KEY_STORAGE);
  } catch {
    return null;
  }
}

export function setOfficerKey(key: string | null): void {
  try {
    if (key && key.trim()) localStorage.setItem(OFFICER_KEY_STORAGE, key.trim());
    else localStorage.removeItem(OFFICER_KEY_STORAGE);
  } catch {
    // storage unavailable: the officer is asked again next time
  }
}

// ----------------------------------------------------------------------------- cold starts
// A free cloud server (Render) sleeps when idle and needs up to a minute to wake. Reads are
// retried through that window and the page shows "server is waking up"; writes are never
// retried (they might have gone through), so the site wakes the server as soon as it opens.
export const SERVER_WAKING_EVENT = "sanket:server-waking";
export const SERVER_AWAKE_EVENT = "sanket:server-awake";
const WAKE_RETRY_DELAYS_MS = [1500, 3000, 5000, 8000, 10000, 12000, 15000, 15000];
const RETRYABLE_STATUS = new Set([502, 503, 504]);
let waking = false;

function setWaking(next: boolean) {
  if (waking === next || typeof window === "undefined") return;
  waking = next;
  window.dispatchEvent(new CustomEvent(next ? SERVER_WAKING_EVENT : SERVER_AWAKE_EVENT));
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Fire-and-forget ping so a sleeping server starts waking while the visitor reads the page. */
export function wakeServer(): void {
  void fetch(`${API_BASE_URL}/health/live`, { cache: "no-store" }).catch(() => {});
}

async function fetchWithWake(url: string, init: RequestInit): Promise<Response> {
  const method = (init.method ?? "GET").toUpperCase();
  const retryable = method === "GET" || method === "HEAD";
  for (let attempt = 0; ; attempt += 1) {
    try {
      const response = await fetch(url, init);
      if (!retryable || !RETRYABLE_STATUS.has(response.status) || attempt >= WAKE_RETRY_DELAYS_MS.length) {
        setWaking(false);
        return response;
      }
    } catch (error) {
      // An aborted request (page left, newer search typed) is not a sleeping server.
      const aborted = (error as { name?: string })?.name === "AbortError" || init.signal?.aborted;
      if (aborted || !retryable || attempt >= WAKE_RETRY_DELAYS_MS.length) {
        setWaking(false);
        throw error;
      }
    }
    setWaking(true);
    await sleep(WAKE_RETRY_DELAYS_MS[attempt]);
  }
}

async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const isForm = typeof FormData !== "undefined" && init?.body instanceof FormData;
  const officerKey = getOfficerKey();
  const response = await fetchWithWake(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      ...(isForm ? {} : { "Content-Type": "application/json" }),
      ...(officerKey ? { "X-Officer-Key": officerKey } : {}),
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = (await response.json()) as { detail?: unknown; code?: string };
      if (response.status === 401 && body.code === "officer_key_required" && typeof window !== "undefined") {
        window.dispatchEvent(new CustomEvent(OFFICER_KEY_REQUIRED_EVENT));
      }
      if (typeof body.detail === "string") {
        detail = body.detail;
      } else if (Array.isArray(body.detail) && body.detail.length > 0) {
        const first = body.detail[0] as { msg?: string };
        if (first?.msg) {
          detail = first.msg;
        }
      }
    } catch {
      // keep statusText fallback
    }
    throw new ApiError(response.status, detail);
  }

  return (await response.json()) as T;
}

export function fetchHealth(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health");
}

export function submitTextGrievance(
  payload: TextGrievancePayload
): Promise<GrievanceCreateResponse> {
  return apiRequest<GrievanceCreateResponse>("/grievances/text", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

function appendContact(form: FormData, contact?: FilingContact): void {
  if (contact?.source) form.append("source", contact.source);
  if (!contact?.contact_phone) return;
  form.append("contact_phone", contact.contact_phone);
  form.append("contact_consent", String(Boolean(contact.contact_consent)));
  form.append("callback_consent", String(Boolean(contact.callback_consent)));
  form.append("assisted", String(Boolean(contact.assisted)));
}

export function submitVoiceGrievance(
  file: Blob | File,
  filename: string,
  languageHint = "auto",
  contact?: FilingContact
): Promise<GrievanceCreateResponse> {
  const form = new FormData();
  form.append("audio", file, filename);
  form.append("language_hint", languageHint);
  appendContact(form, contact);
  return apiRequest<GrievanceCreateResponse>("/grievances/voice", {
    method: "POST",
    body: form,
  });
}

export interface VoiceTranscriptPayload extends FilingContact {
  transcript: string;
  confidence: number | null;
  edited: boolean;
  language_hint: "auto" | "hi" | "awadhi" | "bhojpuri" | "en";
  engine?: string;
}

/** Voice complaint dictated in the browser (Web Speech API) and confirmed by the citizen. */
export function submitVoiceTranscript(
  payload: VoiceTranscriptPayload
): Promise<GrievanceCreateResponse> {
  return apiRequest<GrievanceCreateResponse>("/grievances/voice-transcript", {
    method: "POST",
    body: JSON.stringify({ engine: "browser-web-speech", ...payload }),
  });
}

export function submitPhotoGrievance(
  file: File,
  caption = "",
  contact?: FilingContact
): Promise<GrievanceCreateResponse> {
  const form = new FormData();
  form.append("photo", file, file.name);
  form.append("caption", caption);
  appendContact(form, contact);
  return apiRequest<GrievanceCreateResponse>("/grievances/photo", {
    method: "POST",
    body: form,
  });
}

/** One complaint. A citizen who just filed it passes the receipt token from the filing response. */
export function fetchGrievanceById(id: number, receiptToken?: string | null): Promise<GrievanceDetail> {
  return apiRequest<GrievanceDetail>(`/grievances/${id}`, {
    headers: receiptToken ? { "X-Receipt-Token": receiptToken } : {},
  });
}

export function fetchFilterMeta(): Promise<FilterMetaResponse> {
  return apiRequest<FilterMetaResponse>("/grievances/meta/filters");
}

export function fetchGrievances(
  params: GrievanceListParams = {}
): Promise<GrievanceListResponse> {
  const query = new URLSearchParams();
  if (params.department_id !== undefined) {
    query.set("department_id", String(params.department_id));
  }
  if (params.district_id !== undefined) {
    query.set("district_id", String(params.district_id));
  }
  if (params.min_urgency !== undefined) {
    query.set("min_urgency", String(params.min_urgency));
  }
  if (params.max_urgency !== undefined) {
    query.set("max_urgency", String(params.max_urgency));
  }
  if (params.status) {
    query.set("status", params.status);
  }
  if (params.date_from) {
    query.set("date_from", params.date_from);
  }
  if (params.date_to) {
    query.set("date_to", params.date_to);
  }
  if (params.abstained_first !== undefined) {
    query.set("abstained_first", String(params.abstained_first));
  }
  if (params.limit !== undefined) {
    query.set("limit", String(params.limit));
  }
  if (params.offset !== undefined) {
    query.set("offset", String(params.offset));
  }
  if (params.ticket) {
    query.set("ticket", params.ticket);
  }
  const qs = query.toString();
  return apiRequest<GrievanceListResponse>(
    qs ? `/grievances?${qs}` : "/grievances"
  );
}

export function fetchGrievanceAudit(id: number): Promise<AuditLogEntry[]> {
  return apiRequest<AuditLogEntry[]>(`/grievances/${id}/audit`);
}

export function overrideGrievance(
  id: number,
  payload: GrievanceOverridePayload
): Promise<GrievanceDetail> {
  return apiRequest<GrievanceDetail>(`/grievances/${id}/override`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function fetchDistrictHeatmap(): Promise<HeatmapResponse> {
  return apiRequest<HeatmapResponse>("/districts/heatmap");
}

export function fetchAnalyticsTrends(
  days = 7,
  limit = 5
): Promise<CategoryTrendItem[]> {
  return apiRequest<CategoryTrendItem[]>(
    `/analytics/trends?days=${days}&limit=${limit}`
  );
}

export function fetchDepartmentBacklog(): Promise<DepartmentBacklogItem[]> {
  return apiRequest<DepartmentBacklogItem[]>("/analytics/backlog");
}

export function fetchAnalyticsSpikes(): Promise<SpikeAlertItem[]> {
  return apiRequest<SpikeAlertItem[]>("/analytics/spikes");
}

export function fetchHindiBriefing(days = 7): Promise<BriefingResponse> {
  return apiRequest<BriefingResponse>(`/analytics/briefing?days=${days}`);
}

export function fetchDomainConfigs(): Promise<DomainConfigSummary[]> {
  return apiRequest<DomainConfigSummary[]>("/admin/domain-configs");
}

export function createDomainConfig(
  yamlContent: string
): Promise<DomainConfigSummary> {
  return apiRequest<DomainConfigSummary>("/admin/domain-configs", {
    method: "POST",
    body: JSON.stringify({ yaml_content: yamlContent }),
  });
}

export function activateDomainConfig(id: number): Promise<DomainConfigSummary> {
  return apiRequest<DomainConfigSummary>(`/admin/domain-configs/${id}/activate`, {
    method: "POST",
  });
}

export function fetchEvalScorecard(): Promise<EvalRunResponse> {
  return apiRequest<EvalRunResponse>("/eval/scorecard");
}

export function runEvalHarness(): Promise<EvalRunResponse> {
  return apiRequest<EvalRunResponse>("/eval/run", {
    method: "POST",
  });
}

/** Offline Sentinel preview: what SANKET would decide and why. Nothing is stored. */
export function previewTriage(
  text: string,
  signal?: AbortSignal
): Promise<TriagePreviewResponse> {
  return apiRequest<TriagePreviewResponse>("/triage/preview", {
    method: "POST",
    body: JSON.stringify({ text }),
    signal,
  });
}

export function fetchSentinelModelCard(): Promise<SentinelModelCard> {
  return apiRequest<SentinelModelCard>("/triage/model-card");
}

export function fetchCostMeter(windowHours = 24): Promise<CostMeterResponse> {
  return apiRequest<CostMeterResponse>(
    `/analytics/cost-meter?window_hours=${windowHours}`
  );
}

export function fetchSystemHealthMetrics(
  windowHours = 24
): Promise<SystemHealthMetricsResponse> {
  return apiRequest<SystemHealthMetricsResponse>(
    `/analytics/system-health?window_hours=${windowHours}`
  );
}


export interface ClusterSummary {
  id: number;
  master_grievance_id: number;
  master_ticket_id: string;
  department_id: number | null;
  department_name: string | null;
  district_id: number | null;
  district_name: string | null;
  category: string | null;
  member_count: number;
  cluster_quality_score: number;
  created_at: string;
}

export interface ClusterMemberDetail {
  grievance_id: number;
  ticket_id: string;
  snippet: string;
  similarity_score: number;
  is_master: boolean;
  status: string;
  created_at: string;
}

export interface ClusterDetailResponse extends ClusterSummary {
  members: ClusterMemberDetail[];
}

export function fetchClusters(): Promise<ClusterSummary[]> {
  return apiRequest<ClusterSummary[]>("/clusters");
}

export function fetchClusterDetail(
  clusterId: number
): Promise<ClusterDetailResponse> {
  return apiRequest<ClusterDetailResponse>(`/clusters/${clusterId}`);
}


// ----------------------------------------------------------------------------- closing the loop
export interface IntegrityFlag {
  code: string;
  severity: "high" | "medium";
  message: string;
}

export interface IntegrityReport {
  score: number;
  verdict: "specific" | "needs_review";
  flags: IntegrityFlag[];
  strengths: string[];
  similar_replies: number;
  note_department: string | null;
  version: string;
}

export interface ResolutionCheckResponse {
  redacted_note: string;
  pii_counts: Record<string, number>;
  report: IntegrityReport;
}

export interface GrievanceResolution {
  id: number;
  officer_id: string;
  note_redacted: string;
  integrity_score: number;
  integrity_verdict: "specific" | "needs_review";
  integrity_flags: IntegrityFlag[];
  flags_acknowledged: boolean;
  citizen_satisfied: boolean | null;
  feedback_reason: string | null;
  feedback_comment_redacted: string | null;
  feedback_at: string | null;
  created_at: string;
}

export interface ResolveResponse {
  grievance_id: number;
  status: GrievanceStatusValue;
  resolution: GrievanceResolution;
}

export interface TrackTimelineEvent {
  event: string;
  at: string;
  label_en: string;
  label_hi: string;
}

export interface TrackResponse {
  ticket_id: string;
  status: GrievanceStatusValue;
  stage_en: string;
  stage_hi: string;
  department_name: string | null;
  district_name: string | null;
  category: string | null;
  filed_at: string;
  sla_days: number | null;
  sla_due_at: string | null;
  days_open: number;
  overdue: boolean;
  timeline: TrackTimelineEvent[];
  latest_reply: string | null;
  latest_reply_at: string | null;
  feedback_allowed: boolean;
  feedback_reasons: Record<string, [string, string]>;
  feedback: { satisfied: boolean; reason: string | null; at: string | null } | null;
  phone_code?: string | null;
  verification_required?: boolean;
  /** 0 = with the department (L1); 1..3 = escalated to L2..L4 after missed deadlines. */
  escalation_level?: number;
}

export type FeedbackReason =
  | "not_resolved"
  | "partially_resolved"
  | "no_site_visit"
  | "wrong_department"
  | "other";

export interface DepartmentQuality {
  department_code: string;
  department_name: string;
  resolutions: number;
  flagged: number;
  flagged_rate: number;
  copy_paste: number;
  reopened: number;
  confirmed: number;
  avg_score: number;
}

export interface ResolutionQualityResponse {
  total_resolutions: number;
  flagged: number;
  flagged_rate: number;
  copy_paste: number;
  awaiting_citizen: number;
  citizen_confirmed: number;
  citizen_reopened: number;
  reopen_rate: number | null;
  avg_score: number | null;
  by_department: DepartmentQuality[];
  most_repeated_replies: { note: string; count: number }[];
  checker_version: string;
}

/** Grade a draft officer reply without saving it. */
export function checkResolution(
  grievanceId: number,
  note: string,
  signal?: AbortSignal
): Promise<ResolutionCheckResponse> {
  return apiRequest<ResolutionCheckResponse>(`/grievances/${grievanceId}/resolution-check`, {
    method: "POST",
    body: JSON.stringify({ note }),
    signal,
  });
}

export function resolveGrievance(
  grievanceId: number,
  payload: { note: string; officer_id?: string; acknowledge_flags: boolean }
): Promise<ResolveResponse> {
  return apiRequest<ResolveResponse>(`/grievances/${grievanceId}/resolve`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchResolutions(grievanceId: number): Promise<GrievanceResolution[]> {
  return apiRequest<GrievanceResolution[]>(`/grievances/${grievanceId}/resolutions`);
}

/** Public, PII-free status for a ticket number. */
export function trackTicket(ticketId: string, signal?: AbortSignal): Promise<TrackResponse> {
  return apiRequest<TrackResponse>(`/track/${encodeURIComponent(ticketId.trim())}`, { signal });
}

export function submitCitizenFeedback(
  ticketId: string,
  payload: { satisfied: boolean; reason?: FeedbackReason; comment?: string }
): Promise<TrackResponse> {
  return apiRequest<TrackResponse>(`/track/${encodeURIComponent(ticketId.trim())}/feedback`, {
    method: "POST",
    body: JSON.stringify(payload),
    headers: citizenTokenHeader(ticketId),
  });
}

export function fetchResolutionQuality(): Promise<ResolutionQualityResponse> {
  return apiRequest<ResolutionQualityResponse>("/analytics/resolution-quality");
}

// ---------------------------------------------------------------- SANKET Sahayak (24x7 AI helpline)

export interface SahayakStartResponse {
  ticket_id: string;
  greeting: string;
  language: string;
  engine: string;
  suggestions: { hi: string[]; en: string[] };
  stage_hi: string;
  stage_en: string;
  department_name: string | null;
  district: string | null;
  category: string | null;
  due_on_hi: string | null;
  due_on_en?: string | null;
  overdue: boolean;
}

export interface SahayakHistoryTurn {
  role: "user" | "assistant";
  content: string;
}

export interface SahayakTurnResponse {
  reply: string;
  language: "hi" | "en" | string;
  intent: string;
  engine: string;
  note_added: boolean;
  /** Details were not added because the number is not verified yet (OTP required). */
  note_blocked?: boolean;
}

export function startSahayak(ticketId: string, language: "hi" | "en" = "hi"): Promise<SahayakStartResponse> {
  return apiRequest<SahayakStartResponse>(`/sahayak/${encodeURIComponent(ticketId.trim())}/start?language=${language}`, {
    method: "POST",
  });
}

export function sahayakTurn(
  ticketId: string,
  message: string,
  history: SahayakHistoryTurn[]
): Promise<SahayakTurnResponse> {
  return apiRequest<SahayakTurnResponse>(`/sahayak/${encodeURIComponent(ticketId.trim())}/turn`, {
    method: "POST",
    body: JSON.stringify({ message, history: history.slice(-20) }),
    headers: citizenTokenHeader(ticketId),
  });
}

// ---------------------------------------------------------------- Citizen channels: OTP + WhatsApp

export interface ChannelsResponse {
  ticket_id: string;
  phone_code: string | null;
  otp_required: boolean;
  whatsapp_live: boolean;
  /** A real SMS gateway with a DLT OTP template is configured. */
  sms_live: boolean;
  whatsapp_number: string | null;
  whatsapp_link: string | null;
  demo_outbox: boolean;
  linked_number: string | null;
}

export interface OtpSentResponse {
  sent_to: string;
  /** whatsapp_cloud | demo (WhatsApp simulator) | sms_msg91 | sms_demo */
  transport: "whatsapp_cloud" | "demo" | "sms_msg91" | "sms_demo" | string;
  expires_in: number;
}

export interface OtpVerifyResponse {
  token: string;
  expires_in: number;
  phone: string;
  updates_opt_in: boolean;
}

interface StoredToken {
  token: string;
  phone: string;
  exp: number;
}

const CITIZEN_TOKEN_PREFIX = "sanket-token-";
const CITIZEN_SESSION_KEY = "sanket.citizen-session";
const tokenKey = (ticketId: string) => `${CITIZEN_TOKEN_PREFIX}${ticketId.trim().toUpperCase()}`;

/** The citizen's verified-number token for one ticket (this browser tab only). */
export function getCitizenToken(ticketId: string): StoredToken | null {
  try {
    const raw = sessionStorage.getItem(tokenKey(ticketId));
    if (!raw) return null;
    const parsed = JSON.parse(raw) as StoredToken;
    if (parsed.exp < Date.now()) {
      sessionStorage.removeItem(tokenKey(ticketId));
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

function citizenTokenHeader(ticketId: string): Record<string, string> {
  const stored = getCitizenToken(ticketId);
  return stored ? { "X-Citizen-Token": stored.token } : {};
}

export function getCitizenSession() {
  try {
    const ticket = sessionStorage.getItem(CITIZEN_SESSION_KEY);
    const token = ticket ? getCitizenToken(ticket) : null;
    return ticket && token ? { ticket, expiresAt: token.exp } : null;
  } catch {
    return null;
  }
}

export function endCitizenSession() {
  try {
    sessionStorage.removeItem(CITIZEN_SESSION_KEY);
    for (let index = sessionStorage.length - 1; index >= 0; index--) {
      const key = sessionStorage.key(index);
      if (key?.startsWith(CITIZEN_TOKEN_PREFIX)) sessionStorage.removeItem(key);
    }
  } catch {
    // The browser denied access to session storage.
  }
}

export interface LinkedComplaints {
  phone: string;
  items: { ticket_id: string; status: GrievanceStatusValue; filed_at: string }[];
  next_before: number | null;
}

export function fetchLinkedComplaints(ticket: string, signal: AbortSignal, before?: number) {
  const query = before === undefined ? "" : `?before=${before}`;
  return apiRequest<LinkedComplaints>(`/track/${encodeURIComponent(ticket)}/linked${query}`, {
    signal,
    headers: citizenTokenHeader(ticket),
  });
}

export function fetchChannels(ticketId: string): Promise<ChannelsResponse> {
  return apiRequest<ChannelsResponse>(`/track/${encodeURIComponent(ticketId.trim())}/channels`);
}

export type OtpVia = "auto" | "whatsapp" | "sms";

export function requestOtp(
  ticketId: string,
  phone: string,
  consent: boolean,
  via: OtpVia = "auto"
): Promise<OtpSentResponse> {
  return apiRequest<OtpSentResponse>(`/track/${encodeURIComponent(ticketId.trim())}/otp`, {
    method: "POST",
    body: JSON.stringify({ phone, consent, via }),
  });
}

export async function verifyOtp(ticketId: string, phone: string, code: string): Promise<OtpVerifyResponse> {
  const result = await apiRequest<OtpVerifyResponse>(
    `/track/${encodeURIComponent(ticketId.trim())}/otp/verify`,
    { method: "POST", body: JSON.stringify({ phone, code }) }
  );
  try {
    sessionStorage.setItem(
      tokenKey(ticketId),
      JSON.stringify({ token: result.token, phone: result.phone, exp: Date.now() + result.expires_in * 1000 })
    );
    sessionStorage.setItem(CITIZEN_SESSION_KEY, ticketId.trim().toUpperCase());
  } catch {
    // storage unavailable: the token still works for this page view via the return value
  }
  return result;
}

export interface OutboxItem {
  id: number;
  at: string;
  direction: "in" | "out";
  thread: string;
  phone: string;
  text: string;
  transport: string;
  status: string;
  message_id: string | null;
  error: string | null;
}

/** Developer outbox (demo mode): every WhatsApp message SANKET sent or received. */
export function fetchOutbox(phone?: string): Promise<{ whatsapp_live: boolean; items: OutboxItem[] }> {
  const q = phone ? `?phone=${encodeURIComponent(phone)}` : "";
  return apiRequest(`/dev/outbox${q}`);
}

/** Demo mode: send a WhatsApp voice note recorded in the browser (transcribed by the server's ASR). */
export async function simulateVoiceNote(
  phone: string,
  audio: Blob,
  browserTranscript = "",
): Promise<{
  reply: string | null;
  transcript: string | null;
  confidence: number | null;
  transcribed_by: "server" | "browser" | null;
  items: OutboxItem[];
}> {
  const form = new FormData();
  form.append("phone", phone);
  if (browserTranscript.trim()) form.append("browser_transcript", browserTranscript.trim());
  form.append("audio", audio, audio.type.includes("ogg") ? "voice-note.ogg" : "voice-note.webm");
  const response = await fetch(`${API_BASE_URL}/dev/whatsapp/voice`, { method: "POST", body: form, cache: "no-store" });
  if (!response.ok) {
    let detail = `Voice note failed (HTTP ${response.status})`;
    try {
      detail = (await response.json()).detail ?? detail;
    } catch {
      /* keep the generic message */
    }
    throw new ApiError(response.status, detail);
  }
  return response.json();
}

export function simulateWhatsApp(phone: string, text: string): Promise<{ reply: string | null; items: OutboxItem[] }> {
  return apiRequest(`/dev/whatsapp/simulate`, { method: "POST", body: JSON.stringify({ phone, text }) });
}

/** Demo mode: the same conversation as SMS to the linked phone (reply goes to the outbox). */
export function simulateSms(phone: string, text: string): Promise<{ reply: string | null; items: OutboxItem[] }> {
  return apiRequest(`/dev/sms/simulate`, { method: "POST", body: JSON.stringify({ phone, text }) });
}

/** Demo mode: a missed call to the linked phone (answered by SMS, or a call-back when live). */
export function simulateMissedCall(phone: string): Promise<{ outcome: string; items: OutboxItem[] }> {
  return apiRequest(`/dev/missed-call/simulate`, { method: "POST", body: JSON.stringify({ phone }) });
}

export interface LinkedPhoneStatus {
  live: boolean;
  number: string | null;
  missed_call_callback: boolean;
  demo_outbox: boolean;
}

/** Public: the SANKET number citizens can SMS or give a missed call (when a phone is linked). */
export function fetchLinkedPhone(): Promise<LinkedPhoneStatus> {
  return apiRequest(`/sms/linked-phone`);
}

export function clearOutbox(): Promise<{ cleared: boolean }> {
  return apiRequest(`/dev/outbox`, { method: "DELETE" });
}

export interface DemoDataStatus {
  available: boolean;
  reason: string | null;
  complaints: number;
  can_load: boolean;
  state: "idle" | "running" | "done" | "failed";
  started_at: number | null;
  finished_at: number | null;
  summary: Record<string, number> | null;
  error: string | null;
}

/** Demo servers: how many complaints exist and whether the synthetic dataset can be loaded. */
export function fetchDemoDataStatus(): Promise<DemoDataStatus> {
  return apiRequest(`/admin/demo-data`);
}

/** Demo servers: load the 1,500 synthetic complaints into a near-empty database (background). */
export function loadDemoData(): Promise<DemoDataStatus> {
  return apiRequest(`/admin/demo-data/load`, { method: "POST" });
}

/** Demo mode: is SANKET's verification call (placed when an officer resolves) ringing this number? */
export function fetchRingingCall(phone: string): Promise<{ ringing: boolean; ticket_id?: string; path?: string }> {
  return apiRequest(`/dev/verification-call?phone=${encodeURIComponent(phone)}`);
}

/** Demo mode: pick up (or decline) the ringing verification call; returns the IVR path to run. */
export function answerRingingCall(
  phone: string,
  decline = false,
): Promise<{ ticket_id: string; path: string; declined: boolean }> {
  return apiRequest(`/dev/verification-call/answer`, { method: "POST", body: JSON.stringify({ phone, decline }) });
}

/** Demo mode: ask Twilio (trial) to ring this number and run the Sahayak phone line. */
export function callMe(phone: string): Promise<{ calling: string; call_sid: string | null }> {
  return apiRequest(`/voice/twilio/call-me`, { method: "POST", body: JSON.stringify({ phone }) });
}

// ----------------------------------------------------------------------------- loop health
export interface LoopHealth {
  generated_at: string;
  totals: {
    filed: number;
    open: number;
    overdue: number;
    escalated_open: number;
    awaiting_citizen: number;
    reminded: number;
    callback_needed: number;
    reopened_ever: number;
    closed_by_citizen: number;
    pending_triage: number;
  };
  escalation_levels: Record<string, number>;
  citizen_confirmed_rate: number | null;
  median_days_to_close: number | null;
  by_channel: Record<string, { filed: number; open: number; awaiting_citizen: number; closed: number }>;
  by_source?: Record<string, number>;
  callback_list: {
    ticket_id: string;
    department: string | null;
    days_waiting: number;
    number: string | null;
    channel: string;
  }[];
  overdue_list: {
    ticket_id: string;
    department: string | null;
    days_overdue: number;
    level: string;
    channel: string;
  }[];
  sweep_interval_minutes: number;
}

export interface LoopSweepReport {
  now: string;
  simulated_days: number;
  checked: number;
  escalated: { ticket_id: string; level: string; to: string; why: string }[];
  reminders: { ticket_id: string; reminder: number; whatsapp: number; calls: number }[];
  callbacks: { ticket_id: string; why: string }[];
}

export interface WhoAmIResponse {
  officer: string | null;
  verified: boolean;
  keys_required: boolean;
}

export function fetchWhoAmI(): Promise<WhoAmIResponse> {
  return apiRequest<WhoAmIResponse>("/ops/whoami");
}

export function fetchLoopHealth(simulateDays = 0): Promise<LoopHealth> {
  const q = simulateDays ? `?simulate_days=${simulateDays}` : "";
  return apiRequest<LoopHealth>(`/ops/loop-health${q}`);
}

export function runLoopSweep(simulateDays = 0, ticket?: string): Promise<LoopSweepReport> {
  const params = new URLSearchParams();
  if (simulateDays) params.set("simulate_days", String(simulateDays));
  if (ticket) params.set("ticket", ticket);
  const q = params.toString();
  return apiRequest<LoopSweepReport>(`/ops/loop-sweep${q ? `?${q}` : ""}`, { method: "POST" });
}

// ----------------------------------------------------------------------------- phone simulator
/**
 * Post one step of a phone call to the real IVR webhook, as Twilio would (demo mode only).
 * Returns the TwiML the line answers with; the simulator page plays it.
 */
export async function simulatePhoneStep(path: string, form: Record<string, string>): Promise<string> {
  const body = new URLSearchParams(form);
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded", "X-Sanket-Simulator": "1" },
    body,
    cache: "no-store",
  });
  if (!response.ok) {
    throw new ApiError(response.status, `Phone line answered HTTP ${response.status}`);
  }
  return response.text();
}

// ---------------------------------------------------------------- India stack: DPDP notice, erasure, translation

export interface PrivacyNoticeItem {
  data_hi: string;
  data_en: string;
  purpose_hi: string;
  purpose_en: string;
  kept_hi: string;
  kept_en: string;
  how_hi: string;
  how_en: string;
}

export interface PrivacyNotice {
  version: string;
  data_fiduciary: string;
  contact: string;
  items: PrivacyNoticeItem[];
  processors_en: string;
  processors_hi?: string;
  rights_hi: string[];
  rights_en: string[];
  law: string;
}

export interface IndiaStatus {
  provider: string;
  helpline_number: string;
  timezone: string;
  notice_version: string;
  sms: { provider: string };
  intake_callback_available?: boolean;
  [key: string]: unknown;
}

/** The itemised, bilingual DPDP notice shown before a citizen gives a number. */
export function fetchPrivacyNotice(): Promise<PrivacyNotice> {
  return apiRequest<PrivacyNotice>("/privacy/notice");
}

export function fetchIndiaStatus(signal?: AbortSignal): Promise<IndiaStatus> {
  return apiRequest<IndiaStatus>("/india/status", { signal });
}

export function fetchIntakeCallbackStatus(ticketId: string, signal?: AbortSignal): Promise<{ status: string | null }> {
  return apiRequest(`/track/${encodeURIComponent(ticketId)}/call-status`, { signal });
}

/** Delete the citizen's verified number everywhere (needs the OTP token for this ticket). */
export async function eraseMyNumber(ticketId: string): Promise<{ erased: number }> {
  const result = await apiRequest<{ erased: number }>(
    `/track/${encodeURIComponent(ticketId.trim())}/erase-number`,
    { method: "POST", headers: citizenTokenHeader(ticketId) }
  );
  sessionStorage.removeItem(tokenKey(ticketId));
  return result;
}

export interface TranslationResponse {
  text: string;
  provider: string;
  source: string;
  target: string;
}

/** Officer view: translate the redacted complaint text (Bhashini or Sarvam; 503 if neither is set up). */
export function translateGrievance(grievanceId: number, target: "en" | "hi" = "en"): Promise<TranslationResponse> {
  return apiRequest<TranslationResponse>(`/grievances/${grievanceId}/translate`, {
    method: "POST",
    body: JSON.stringify({ target }),
  });
}

/** Officer lookup by public ticket number (case-insensitive). */
export function fetchGrievanceByTicketId(ticketId: string): Promise<GrievanceDetail> {
  return apiRequest<GrievanceDetail>(`/grievances/by-ticket/${encodeURIComponent(ticketId.trim())}`);
}

// ----------------------------------------------------------------------------- officer sign-in
export interface SignInOptions {
  password_login: boolean;
  key_login: boolean;
  sign_in_required: boolean;
  /** Demo servers only: the built-in demo officer, shown on the sign-in screen. */
  demo_account: { email: string; password: string; name: string } | null;
}

export interface OfficerSession {
  token: string;
  expires_at: number;
  officer: string;
  email: string;
  demo: boolean;
}

export function fetchSignInOptions(): Promise<SignInOptions> {
  return apiRequest<SignInOptions>("/auth/options");
}

/** Email + password sign-in; the session token is then sent like the officer key. */
export async function officerLogin(email: string, password: string): Promise<OfficerSession> {
  const session = await apiRequest<OfficerSession>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email: email.trim(), password }),
  });
  setOfficerKey(session.token);
  return session;
}

// ----------------------------------------------------------------------------- public numbers
export interface PublicStats {
  total: number;
  last_30_days: number;
  closed_with_citizen_confirmation: number;
  awaiting_citizen_confirmation: number;
  reopened_by_citizen: number;
  routed_share: number;
  districts: number;
  departments: number;
  as_of: string;
}

export function fetchPublicStats(): Promise<PublicStats> {
  return apiRequest<PublicStats>("/public/stats");
}
