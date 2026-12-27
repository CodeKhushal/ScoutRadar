export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: Array<{ field?: string; message?: string; type?: string }> | null;
  };
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface User {
  id: string;
  name: string;
  email: string;
  auth_provider?: string;
  email_verified?: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface OAuthProvidersStatus {
  google: boolean;
  github: boolean;
}

export type WorkspaceRole = "OWNER" | "ADMIN" | "MEMBER";

export interface Workspace {
  id: string;
  name: string;
  slug: string;
  owner_id: string;
  role: WorkspaceRole | null;
  created_at: string;
  updated_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface RegisterResponse extends AuthTokenResponse {
  verification_required?: boolean;
  workspace: Workspace;
}

export type CheckStatus =
  | "HEALTHY"
  | "UNHEALTHY"
  | "TIMEOUT"
  | "CONNECTION_ERROR"
  | "DNS_ERROR";

export interface Monitor {
  id: string;
  workspace_id: string;
  name: string;
  description: string | null;
  target_url: string;
  http_method: "GET";
  check_interval_seconds: number;
  timeout_seconds: number;
  expected_status_codes: number[];
  failure_threshold: number;
  recovery_threshold: number;
  consecutive_failures: number;
  consecutive_successes: number;
  is_active: boolean;
  last_status: CheckStatus | null;
  last_checked_at: string | null;
  next_check_at: string;
  created_at: string;
  updated_at: string;
}

export interface MonitorCreatePayload {
  name: string;
  description?: string | null;
  target_url: string;
  http_method?: "GET";
  check_interval_seconds?: number;
  timeout_seconds?: number;
  expected_status_codes?: number[];
  failure_threshold?: number;
  recovery_threshold?: number;
}

export interface MonitorUpdatePayload {
  name?: string;
  description?: string | null;
  target_url?: string;
  check_interval_seconds?: number;
  timeout_seconds?: number;
  expected_status_codes?: number[];
  failure_threshold?: number;
  recovery_threshold?: number;
}

export interface CheckResult {
  id: string;
  monitor_id: string;
  status: CheckStatus;
  http_status_code: number | null;
  response_time_ms: number | null;
  error_type: string | null;
  error_message: string | null;
  checked_at: string;
  created_at: string;
}

export interface MonitorStatus {
  monitor_id: string;
  name: string;
  is_active: boolean;
  last_status: CheckStatus | null;
  last_checked_at: string | null;
  next_check_at: string;
  consecutive_failures: number;
  consecutive_successes: number;
  latest_http_status_code: number | null;
  latest_response_time_ms: number | null;
  active_incident_id: string | null;
}

export interface MonitorMetrics {
  monitor_id: string;
  range: string;
  from_at: string;
  to_at: string;
  total_checks: number;
  healthy_checks: number;
  failed_checks: number;
  uptime_percentage: number | null;
  error_rate_percentage: number | null;
  avg_response_time_ms: number | null;
  min_response_time_ms: number | null;
  max_response_time_ms: number | null;
  p95_response_time_ms: number | null;
  status_breakdown: Record<string, number>;
}

export type IncidentStatus = "OPEN" | "ACKNOWLEDGED" | "RESOLVED";
export type IncidentSeverity = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";

export interface IncidentEvent {
  id: string;
  incident_id: string;
  event_type: string;
  description: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface Incident {
  id: string;
  workspace_id: string;
  monitor_id: string;
  title: string;
  description: string | null;
  severity: IncidentSeverity;
  status: IncidentStatus;
  started_at: string;
  acknowledged_at: string | null;
  acknowledged_by: string | null;
  resolved_at: string | null;
  resolved_by: string | null;
  last_error_type: string | null;
  last_error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface IncidentDetail extends Incident {
  events: IncidentEvent[];
}

export interface NotificationItem {
  id: string;
  workspace_id: string;
  user_id: string;
  incident_id: string | null;
  channel: "IN_APP" | "EMAIL";
  event_type: "INCIDENT_OPENED" | "INCIDENT_RESOLVED";
  status: "PENDING" | "SENT" | "FAILED";
  message: string;
  read_at: string | null;
  sent_at: string | null;
  created_at: string;
}

export type TimeRange = "1h" | "6h" | "24h" | "7d" | "30d";

export interface DashboardSummary {
  range: string;
  from_at: string;
  to_at: string;
  total_monitors: number;
  active_monitors: number;
  paused_monitors: number;
  healthy_monitors: number;
  unhealthy_monitors: number;
  pending_monitors: number;
  open_incidents: number;
  acknowledged_incidents: number;
  active_incidents: number;
  total_checks: number;
  overall_uptime_percentage: number | null;
}

export interface UptimeTrendPoint {
  timestamp: string;
  total_checks: number;
  healthy_checks: number;
  failed_checks: number;
  uptime_percentage: number | null;
}

export interface UptimeTrend {
  monitor_id: string | null;
  range: string;
  bucket: "minute" | "hour" | "day";
  from_at: string;
  to_at: string;
  points: UptimeTrendPoint[];
}

export interface PerformanceTrendPoint {
  timestamp: string;
  total_checks: number;
  failed_checks: number;
  error_rate_percentage: number | null;
  avg_response_time_ms: number | null;
  p95_response_time_ms: number | null;
}

export interface PerformanceTrend {
  monitor_id: string | null;
  range: string;
  bucket: "minute" | "hour" | "day";
  from_at: string;
  to_at: string;
  points: PerformanceTrendPoint[];
}

export interface AIProviderInfo {
  name: string;
  label: string;
  default_model: string;
  configured: boolean;
  supports_embeddings: boolean;
  is_default: boolean;
}

export interface AIProvidersResponse {
  default_provider: string;
  embedding_provider: string;
  providers: AIProviderInfo[];
}

export interface Runbook {
  id: string;
  workspace_id: string;
  title: string;
  content: string;
  tags: string[];
  chunk_count: number;
  created_by: string | null;
  created_at: string;
  updated_at: string;
}

export interface RunbookCreatePayload {
  title: string;
  content: string;
  tags: string[];
}

export interface InvestigationEvidence {
  id: string;
  ref_id: string;
  evidence_type: "CHECK_RESULT" | "INCIDENT_EVENT" | "RUNBOOK_CHUNK" | "METRIC_SUMMARY";
  source_id: string | null;
  title: string;
  excerpt: string;
  relevance_score: number | null;
}

export interface AIInvestigation {
  id: string;
  workspace_id: string;
  incident_id: string;
  provider: string;
  model: string;
  prompt_question: string | null;
  status: "COMPLETED" | "FAILED";
  summary: string;
  confirmed_observations: string[];
  hypotheses: string[];
  suggested_steps: string[];
  missing_information: string[];
  cited_evidence_refs: string[];
  error_message: string | null;
  created_by: string | null;
  created_at: string;
  evidence: InvestigationEvidence[];
}

export interface InvestigationCreatePayload {
  question?: string | null;
  provider?: string;
  model?: string | null;
  top_k?: number;
}
