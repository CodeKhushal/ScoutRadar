# ScoutRadar — API Contracts (v1)

**Base URL:** `/api/v1` (except liveness/readiness probes at `/health` and `/health/ready`)  
**Style:** Flat resource routes with explicit workspace context via the **`X-Workspace-ID`** header (per ADR-003).

---

## 1. Conventions

### Authentication & Workspace Header
- Protected endpoints require: `Authorization: Bearer <access_token>`
- Workspace-scoped endpoints require: `X-Workspace-ID: <workspace_uuid>`
  - Missing or malformed `X-Workspace-ID` → `400 Bad Request`
  - User is not a member of that workspace (or workspace does not exist) → `404 Not Found` *(prevents tenant ID enumeration)*
  - Member lacks required role → `403 Forbidden`
- The backend **never** trusts `workspace_id` from a request body and **always** scopes DB queries by `(id, workspace_id)`.

### Pagination & Filtering
List endpoints return:
```json
{
  "items": [],
  "total": 42,
  "page": 1,
  "page_size": 20
}
```
Query parameters: `page` (default `1`, min `1`), `page_size` (default `20`, range `1..100`).

### Standard Error Response
```json
{
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "Monitor not found",
    "details": null
  }
}
```
Validation errors return `422 Unprocessable Entity` with structured field details. Stack traces and internal errors are never exposed.

---

## 2. Endpoints

### Health (Public)
| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Process liveness check |
| GET | `/health/ready` | Database connectivity readiness check |

### Authentication (No `X-Workspace-ID`)
| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/v1/auth/register` | Public | Register user, create personal workspace (`OWNER`), return `{access_token, token_type, user, workspace}` (`201`) |
| POST | `/api/v1/auth/login` | Public | Authenticate and return JWT `access_token` |
| GET | `/api/v1/auth/me` | JWT | Return current authenticated user profile |

*Note:* During registration, ScoutRadar creates the user **and** an initial personal workspace with `OWNER` membership in the same transaction so new users can start immediately.

### Workspaces (JWT only — no `X-Workspace-ID`)
| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | `/api/v1/workspaces` | Any auth user | Create workspace (caller becomes `OWNER`) |
| GET | `/api/v1/workspaces` | Any auth user | List workspaces the user belongs to |
| GET | `/api/v1/workspaces/{id}` | Member of `{id}` | Get workspace details |
| PATCH | `/api/v1/workspaces/{id}` | `OWNER`/`ADMIN` | Update workspace name/slug |

### Monitors (`JWT + X-Workspace-ID`)
| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | `/api/v1/monitors` | `OWNER`/`ADMIN` | Create monitor |
| GET | `/api/v1/monitors` | Any member | List monitors (filter: `is_active`, `last_status`, `search`) |
| GET | `/api/v1/monitors/{id}` | Any member | Get monitor details |
| PATCH | `/api/v1/monitors/{id}` | `OWNER`/`ADMIN` | Update monitor configuration |
| DELETE | `/api/v1/monitors/{id}` | `OWNER`/`ADMIN` | Delete monitor (cascades checks & incidents) |
| POST | `/api/v1/monitors/{id}/pause` | `OWNER`/`ADMIN` | Pause monitoring (`is_active=false`, clear lease) |
| POST | `/api/v1/monitors/{id}/resume` | `OWNER`/`ADMIN` | Resume monitoring (`is_active=true`, `next_check_at=now()`) |

### Monitoring Results (`JWT + X-Workspace-ID`)
| Method | Path | Role | Purpose |
|---|---|---|---|
| GET | `/api/v1/monitors/{id}/checks` | Any member | Paginated check history (filter: `status`, `from`, `to`) |
| GET | `/api/v1/monitors/{id}/metrics` | Any member | Uptime %, avg/min/max/P95 latency, error rate (query: `from`, `to` or `range=1h/6h/24h/7d/30d`) |
| GET | `/api/v1/monitors/{id}/status` | Any member | Current status snapshot + active incident ID if any |

### Incidents (`JWT + X-Workspace-ID`)
| Method | Path | Role | Purpose |
|---|---|---|---|
| GET | `/api/v1/incidents` | Any member | List incidents (filter: `status`, `severity`, `monitor_id`, `from`, `to`) |
| GET | `/api/v1/incidents/{id}` | Any member | Incident details + chronological `incident_events` |
| POST | `/api/v1/incidents/{id}/acknowledge` | Any member | Transition `OPEN` → `ACKNOWLEDGED` |
| POST | `/api/v1/incidents/{id}/resolve` | Any member | Transition `OPEN`/`ACKNOWLEDGED` → `RESOLVED` |

### Notifications (`JWT + X-Workspace-ID`)
| Method | Path | Role | Purpose |
|---|---|---|---|
| GET | `/api/v1/notifications` | Any member | List current user's notifications in workspace (filter: `unread_only`) |
| POST | `/api/v1/notifications/{id}/read` | Recipient | Mark notification read |

### Dashboard & Analytics (`JWT + X-Workspace-ID`)
| Method | Path | Role | Purpose |
|---|---|---|---|
| GET | `/api/v1/dashboard/summary` | Any member | Total/healthy/unhealthy monitors, open incidents, overall uptime |
| GET | `/api/v1/dashboard/uptime` | Any member | Uptime trend over time (filter: `monitor_id`, `range`) |
| GET | `/api/v1/dashboard/performance` | Any member | Latency & error-rate trend buckets (filter: `monitor_id`, `range`) |

---

## 3. Metrics Calculation Rules

- **Uptime %:** `(healthy_checks / total_checks) * 100` over the requested window (null if `total_checks == 0`).
- **Error rate %:** `((total_checks - healthy_checks) / total_checks) * 100`.
- **Avg / Min / Max / P95 latency:** Computed via PostgreSQL (`AVG`, `MIN`, `MAX`, `percentile_cont(0.95)`) over checks where `response_time_ms IS NOT NULL` (checks that completed an HTTP response). Timeouts and network errors are excluded from HTTP latency percentiles and tracked via `error_rate` and status counts.
