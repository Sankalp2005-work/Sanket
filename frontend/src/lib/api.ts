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

export type IntakeLanguage = "auto" | "hi" | "en" | "ur";

export interface TextGrievancePayload {
  text: string;
  language?: IntakeLanguage;
}

export interface GrievanceCreateResponse {
  ticket_id: string;
  grievance_id: number;
  status: "pending" | "auto_routed" | "abstained" | "overridden" | "closed";
  detected_language: string;
}

export interface GrievanceDetail {
  id: number;
  ticket_id: string;
  raw_text_redacted: string;
  input_mode: string;
  language: string;
  department_id: number | null;
  category: string | null;
  subcategory: string | null;
  district_id: number | null;
  block_id: number | null;
  urgency_score: number | null;
  sla_days: number | null;
  status: "pending" | "auto_routed" | "abstained" | "overridden" | "closed";
  routing_reason?: string | null;
  processing_stage?: "processing" | "canonicalised" | "needs_manual_classification";
  field_confidences?: Record<string, number>;
  created_at: string;
  updated_at: string;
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
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8001";

async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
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

export function fetchGrievanceById(id: number): Promise<GrievanceDetail> {
  return apiRequest<GrievanceDetail>(`/grievances/${id}`);
}
