import type {
  AIInvestigation,
  AIProvidersResponse,
  ApiErrorEnvelope,
  AuthTokenResponse,
  CheckResult,
  DashboardSummary,
  Incident,
  IncidentDetail,
  InvestigationCreatePayload,
  Monitor,
  MonitorCreatePayload,
  MonitorMetrics,
  MonitorStatus,
  MonitorUpdatePayload,
  NotificationItem,
  OAuthProvidersStatus,
  PaginatedResponse,
  PerformanceTrend,
  RegisterResponse,
  Runbook,
  RunbookCreatePayload,
  TimeRange,
  UptimeTrend,
  User,
  Workspace,
} from "../types/api";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";

export const TOKEN_STORAGE_KEY = "scoutradar_access_token";
export const WORKSPACE_STORAGE_KEY = "scoutradar_workspace_id";

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const qs = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      qs.set(key, String(value));
    }
  }
  const encoded = qs.toString();
  return encoded ? `?${encoded}` : "";
}

interface RequestOptions {
  method?: string;
  body?: unknown;
  auth?: boolean;
  workspace?: boolean;
  tokenOverride?: string;
  workspaceOverride?: string;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const {
    method = "GET",
    body,
    auth = true,
    workspace = false,
    tokenOverride,
    workspaceOverride,
  } = options;

  const headers: Record<string, string> = {
    Accept: "application/json",
  };

  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  if (auth) {
    const token = tokenOverride ?? localStorage.getItem(TOKEN_STORAGE_KEY);
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
  }

  if (workspace) {
    const workspaceId = workspaceOverride ?? localStorage.getItem(WORKSPACE_STORAGE_KEY);
    if (workspaceId) {
      headers["X-Workspace-ID"] = workspaceId;
    }
  }

  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const text = await response.text();
  let json: unknown = null;
  if (text) {
    try {
      json = JSON.parse(text);
    } catch {
      json = null;
    }
  }

  if (!response.ok) {
    const envelope = json as ApiErrorEnvelope | null;
    const code = envelope?.error?.code ?? "HTTP_ERROR";
    let message = envelope?.error?.message ?? `Request failed (${response.status})`;
    const details = envelope?.error?.details;
    if (Array.isArray(details) && details.length > 0 && details[0]?.message) {
      message = details[0].message;
    }
    throw new ApiError(response.status, code, message, details);
  }

  return json as T;
}

export const api = {
  // Auth
  register: (payload: { name: string; email: string; password: string }) =>
    apiRequest<RegisterResponse>("/auth/register", { method: "POST", body: payload, auth: false }),
  login: (payload: { email: string; password: string }) =>
    apiRequest<AuthTokenResponse>("/auth/login", { method: "POST", body: payload, auth: false }),
  me: (tokenOverride?: string) => apiRequest<User>("/auth/me", { tokenOverride }),
  verifyEmail: (payload: { email: string; code: string }) =>
    apiRequest<AuthTokenResponse>("/auth/verify-email", {
      method: "POST",
      body: payload,
      auth: false,
    }),
  resendVerification: (payload: { email: string }) =>
    apiRequest<{ message: string }>("/auth/resend-verification", {
      method: "POST",
      body: payload,
      auth: false,
    }),
  getOAuthProviders: () => apiRequest<OAuthProvidersStatus>("/auth/oauth/providers", { auth: false }),
  getOAuthStartUrl: (provider: "google" | "github") => `${API_BASE}/auth/oauth/${provider}/start`,

  // Workspaces
  listWorkspaces: (tokenOverride?: string) =>
    apiRequest<Workspace[]>("/workspaces", { tokenOverride }),
  createWorkspace: (payload: { name: string; slug?: string }) =>
    apiRequest<Workspace>("/workspaces", { method: "POST", body: payload }),
  updateWorkspace: (id: string, payload: { name?: string; slug?: string }) =>
    apiRequest<Workspace>(`/workspaces/${id}`, { method: "PATCH", body: payload }),

  // Monitors
  listMonitors: (params?: {
    page?: number;
    page_size?: number;
    is_active?: boolean;
    last_status?: string;
    search?: string;
  }) =>
    apiRequest<PaginatedResponse<Monitor>>(`/monitors${buildQuery(params ?? {})}`, {
      workspace: true,
    }),
  getMonitor: (id: string) => apiRequest<Monitor>(`/monitors/${id}`, { workspace: true }),
  createMonitor: (payload: MonitorCreatePayload) =>
    apiRequest<Monitor>("/monitors", { method: "POST", body: payload, workspace: true }),
  updateMonitor: (id: string, payload: MonitorUpdatePayload) =>
    apiRequest<Monitor>(`/monitors/${id}`, { method: "PATCH", body: payload, workspace: true }),
  deleteMonitor: (id: string) =>
    apiRequest<void>(`/monitors/${id}`, { method: "DELETE", workspace: true }),
  pauseMonitor: (id: string) =>
    apiRequest<Monitor>(`/monitors/${id}/pause`, { method: "POST", workspace: true }),
  resumeMonitor: (id: string) =>
    apiRequest<Monitor>(`/monitors/${id}/resume`, { method: "POST", workspace: true }),

  // Checks, Status & Metrics
  listChecks: (
    monitorId: string,
    params?: { page?: number; page_size?: number; status?: string },
  ) =>
    apiRequest<PaginatedResponse<CheckResult>>(
      `/monitors/${monitorId}/checks${buildQuery(params ?? {})}`,
      { workspace: true },
    ),
  getMonitorStatus: (monitorId: string) =>
    apiRequest<MonitorStatus>(`/monitors/${monitorId}/status`, { workspace: true }),
  getMonitorMetrics: (monitorId: string, range: TimeRange = "24h") =>
    apiRequest<MonitorMetrics>(`/monitors/${monitorId}/metrics${buildQuery({ range })}`, {
      workspace: true,
    }),

  // Incidents
  listIncidents: (params?: {
    page?: number;
    page_size?: number;
    status?: string;
    severity?: string;
    monitor_id?: string;
  }) =>
    apiRequest<PaginatedResponse<Incident>>(`/incidents${buildQuery(params ?? {})}`, {
      workspace: true,
    }),
  getIncident: (id: string) => apiRequest<IncidentDetail>(`/incidents/${id}`, { workspace: true }),
  acknowledgeIncident: (id: string) =>
    apiRequest<IncidentDetail>(`/incidents/${id}/acknowledge`, {
      method: "POST",
      workspace: true,
    }),
  resolveIncident: (id: string) =>
    apiRequest<IncidentDetail>(`/incidents/${id}/resolve`, { method: "POST", workspace: true }),

  // Notifications
  listNotifications: (params?: { page?: number; page_size?: number; unread_only?: boolean }) =>
    apiRequest<PaginatedResponse<NotificationItem>>(
      `/notifications${buildQuery(params ?? {})}`,
      { workspace: true },
    ),
  markNotificationRead: (id: string) =>
    apiRequest<NotificationItem>(`/notifications/${id}/read`, {
      method: "POST",
      workspace: true,
    }),

  // Dashboard
  getDashboardSummary: (range: TimeRange = "24h") =>
    apiRequest<DashboardSummary>(`/dashboard/summary${buildQuery({ range })}`, {
      workspace: true,
    }),
  getUptimeTrend: (params: { range: TimeRange; monitor_id?: string }) =>
    apiRequest<UptimeTrend>(`/dashboard/uptime${buildQuery(params)}`, { workspace: true }),
  getPerformanceTrend: (params: { range: TimeRange; monitor_id?: string }) =>
    apiRequest<PerformanceTrend>(`/dashboard/performance${buildQuery(params)}`, {
      workspace: true,
    }),

  // AI & Runbooks (Phase 7 — Multi-LLM)
  listAIProviders: () => apiRequest<AIProvidersResponse>("/ai/providers", { workspace: true }),
  listRunbooks: () => apiRequest<Runbook[]>("/runbooks", { workspace: true }),
  createRunbook: (payload: RunbookCreatePayload) =>
    apiRequest<Runbook>("/runbooks", { method: "POST", body: payload, workspace: true }),
  updateRunbook: (id: string, payload: Partial<RunbookCreatePayload>) =>
    apiRequest<Runbook>(`/runbooks/${id}`, { method: "PATCH", body: payload, workspace: true }),
  deleteRunbook: (id: string) =>
    apiRequest<void>(`/runbooks/${id}`, { method: "DELETE", workspace: true }),
  listInvestigations: (incidentId: string) =>
    apiRequest<AIInvestigation[]>(`/incidents/${incidentId}/investigations`, { workspace: true }),
  runInvestigation: (incidentId: string, payload: InvestigationCreatePayload) =>
    apiRequest<AIInvestigation>(`/incidents/${incidentId}/investigations`, {
      method: "POST",
      body: payload,
      workspace: true,
    }),
};
