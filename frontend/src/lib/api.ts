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
  components: {
    api: ComponentHealth;
    database: ComponentHealth;
    redis: ComponentHealth;
  };
}

export type IntakeLanguage = "auto" | "hi" | "en" | "ur" | "awadhi" | "bhojpuri";

export interface TextGrievancePayload {
  text: string;
  language?: IntakeLanguage;
}

export interface GrievanceCreateResponse {
  ticket_id: string;
  domain?: string;
  grievance_id: number;
  status: "pending" | "auto_routed" | "abstained" | "overridden" | "closed";
  detected_language: string;
  redacted_text?: string | null;
  transcription_confidence?: number | null;
  evidence_tags?: string[] | null;
  tag_confidence?: number | null;
  abstention_reason?: string | null;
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
  status: "pending" | "auto_routed" | "abstained" | "overridden" | "closed";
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
  status: "pending" | "auto_routed" | "abstained" | "overridden" | "closed";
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

async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const isForm = typeof FormData !== "undefined" && init?.body instanceof FormData;
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      ...(isForm ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = (await response.json()) as { detail?: unknown };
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

export function submitVoiceGrievance(
  file: Blob | File,
  filename: string,
  languageHint = "auto"
): Promise<GrievanceCreateResponse> {
  const form = new FormData();
  form.append("audio", file, filename);
  form.append("language_hint", languageHint);
  return apiRequest<GrievanceCreateResponse>("/grievances/voice", {
    method: "POST",
    body: form,
  });
}

export function submitPhotoGrievance(
  file: File,
  caption = ""
): Promise<GrievanceCreateResponse> {
  const form = new FormData();
  form.append("photo", file, file.name);
  form.append("caption", caption);
  return apiRequest<GrievanceCreateResponse>("/grievances/photo", {
    method: "POST",
    body: form,
  });
}

export function fetchGrievanceById(id: number): Promise<GrievanceDetail> {
  return apiRequest<GrievanceDetail>(`/grievances/${id}`);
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


export function fetchGrievanceByTicketId(
  ticketId: string
): Promise<GrievanceDetail> {
  return apiRequest<GrievanceDetail>(
    `/grievances/by-ticket/${encodeURIComponent(ticketId.trim())}`
  );
}

export function verifyGrievanceResolution(
  grievanceId: number,
  choice: "yes" | "partially" | "no",
  note?: string
): Promise<GrievanceDetail> {
  return apiRequest<GrievanceDetail>(`/grievances/${grievanceId}/verify`, {
    method: "POST",
    body: JSON.stringify({ choice, note: note ?? null }),
  });
}
