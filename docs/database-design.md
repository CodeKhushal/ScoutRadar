# ScoutRadar — Database Design

**Engine:** PostgreSQL (SQLAlchemy 2.x async + `asyncpg`, migrations strictly via Alembic)  
**Conventions:**
- Primary keys: `UUID` (generated in application/DB via `uuid4` / `gen_random_uuid()`).
- Timestamps: `TIMESTAMPTZ` stored in UTC (`created_at`, `updated_at`, etc.).
- Naming: `snake_case`, plural table names.
- Schema changes: never edit the DB outside Alembic migrations.

---

## 1. Entity-Relationship Overview

```mermaid
erDiagram
    users ||--o{ workspaces : owns
    users ||--o{ workspace_members : joins
    workspaces ||--o{ workspace_members : has
    workspaces ||--o{ monitors : contains
    workspaces ||--o{ incidents : scopes
    workspaces ||--o{ notifications : scopes
    monitors ||--o{ check_results : records
    monitors ||--o{ incidents : triggers
    incidents ||--o{ incident_events : logs
    incidents ||--o{ notifications : notifies
    users ||--o{ notifications : receives
```

---

## 2. Initial MVP Tables

### `users`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `name` | `VARCHAR(120)` | NOT NULL | |
| `email` | `VARCHAR(255)` | NOT NULL, UNIQUE | Stored lowercased/trimmed |
| `password_hash` | `VARCHAR(255)` | NOT NULL | Argon2id |
| `is_active` | `BOOLEAN` | NOT NULL, DEFAULT `true` | |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | UTC |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | UTC |

### `workspaces`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `name` | `VARCHAR(120)` | NOT NULL | |
| `slug` | `VARCHAR(140)` | NOT NULL, UNIQUE | URL-safe unique slug |
| `owner_id` | `UUID` | FK → `users.id` (`RESTRICT`), NOT NULL | |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | UTC |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | UTC |

### `workspace_members`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `workspace_id` | `UUID` | FK → `workspaces.id` (`CASCADE`), NOT NULL | |
| `user_id` | `UUID` | FK → `users.id` (`CASCADE`), NOT NULL | |
| `role` | `VARCHAR(20)` | NOT NULL, CHECK IN (`OWNER`,`ADMIN`,`MEMBER`) | |
| `joined_at` | `TIMESTAMPTZ` | NOT NULL | UTC |

- Unique constraint: `(workspace_id, user_id)`.
- Index: `user_id` (fast workspace list for a user).

### `monitors`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `workspace_id` | `UUID` | FK → `workspaces.id` (`CASCADE`), NOT NULL | |
| `name` | `VARCHAR(120)` | NOT NULL | |
| `description` | `TEXT` | NULL | |
| `target_url` | `VARCHAR(2048)` | NOT NULL | HTTP/HTTPS only |
| `http_method` | `VARCHAR(10)` | NOT NULL, DEFAULT `'GET'` | MVP: `GET` only |
| `check_interval_seconds` | `INTEGER` | NOT NULL, DEFAULT `60`, CHECK `30..3600` | |
| `timeout_seconds` | `INTEGER` | NOT NULL, DEFAULT `10`, CHECK `1..30` | |
| `expected_status_codes` | `JSONB` | NOT NULL, DEFAULT `'[200]'` | Validated list of ints `100..599` |
| `failure_threshold` | `INTEGER` | NOT NULL, DEFAULT `3`, CHECK `1..20` | Consecutive failures to open incident |
| `recovery_threshold` | `INTEGER` | NOT NULL, DEFAULT `2`, CHECK `1..20` | Consecutive successes to resolve incident |
| `consecutive_failures` | `INTEGER` | NOT NULL, DEFAULT `0` | Updated atomically with check result |
| `consecutive_successes` | `INTEGER` | NOT NULL, DEFAULT `0` | Updated atomically with check result |
| `is_active` | `BOOLEAN` | NOT NULL, DEFAULT `true` | `false` when paused |
| `last_status` | `VARCHAR(30)` | NULL | Latest check status snapshot |
| `last_checked_at` | `TIMESTAMPTZ` | NULL | |
| `next_check_at` | `TIMESTAMPTZ` | NOT NULL | Set to `now()` on create/resume |
| `locked_by` | `VARCHAR(100)` | NULL | Worker ID holding lease |
| `locked_until` | `TIMESTAMPTZ` | NULL | Lease expiry for crash recovery |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | UTC |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | UTC |

- Indexes:
  - `(workspace_id, created_at DESC)` — list monitors in workspace.
  - Partial index `ix_monitors_due_active` on `(next_check_at)` `WHERE is_active = true` — fast due-monitor claiming.

### `check_results`
Raw immutable monitoring observations (never overwritten).

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `monitor_id` | `UUID` | FK → `monitors.id` (`CASCADE`), NOT NULL | |
| `status` | `VARCHAR(30)` | NOT NULL, CHECK IN (`HEALTHY`,`UNHEALTHY`,`TIMEOUT`,`CONNECTION_ERROR`,`DNS_ERROR`) | Granular outcome |
| `http_status_code` | `INTEGER` | NULL | `NULL` on timeout/DNS/connection error |
| `response_time_ms` | `DOUBLE PRECISION` | NULL | Elapsed HTTP latency; `NULL` when no response completed (or recorded for timeouts separately — see `monitoring-engine.md`) |
| `error_type` | `VARCHAR(100)` | NULL | e.g., `ConnectTimeout`, `InvalidRedirect`, `UnexpectedStatus` |
| `error_message` | `TEXT` | NULL | Truncated, secret-free diagnostic message |
| `checked_at` | `TIMESTAMPTZ` | NOT NULL | Execution timestamp (UTC) |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | Insert timestamp (UTC) |

- Indexes:
  - `(monitor_id, checked_at DESC)` — paginated history & time-range metrics.
  - `(status, checked_at DESC)` — status breakdowns.
  - `checked_at` — retention cleanup.

### `incidents`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `workspace_id` | `UUID` | FK → `workspaces.id` (`CASCADE`), NOT NULL | Denormalized for fast tenant filtering |
| `monitor_id` | `UUID` | FK → `monitors.id` (`CASCADE`), NOT NULL | |
| `title` | `VARCHAR(255)` | NOT NULL | |
| `description` | `TEXT` | NULL | Summary of triggering failure |
| `severity` | `VARCHAR(20)` | NOT NULL, DEFAULT `'HIGH'`, CHECK IN (`CRITICAL`,`HIGH`,`MEDIUM`,`LOW`) | |
| `status` | `VARCHAR(20)` | NOT NULL, DEFAULT `'OPEN'`, CHECK IN (`OPEN`,`ACKNOWLEDGED`,`RESOLVED`) | |
| `started_at` | `TIMESTAMPTZ` | NOT NULL | Timestamp of failure opening the incident |
| `acknowledged_at` | `TIMESTAMPTZ` | NULL | |
| `acknowledged_by` | `UUID` | FK → `users.id` (`SET NULL`), NULL | |
| `resolved_at` | `TIMESTAMPTZ` | NULL | |
| `resolved_by` | `UUID` | FK → `users.id` (`SET NULL`), NULL | `NULL` if auto-resolved by worker |
| `last_error_type` | `VARCHAR(100)` | NULL | Latest failure context |
| `last_error_message` | `TEXT` | NULL | |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | |

- **Critical Constraint — Partial Unique Index:**
  - `uq_incidents_active_per_monitor`: `UNIQUE (monitor_id) WHERE status IN ('OPEN', 'ACKNOWLEDGED')`
  - Guarantees at the database layer that two concurrent workers can never create duplicate active incidents for the same monitor.
- Indexes:
  - `(workspace_id, status, started_at DESC)` — incident list & dashboard count.
  - `(monitor_id, started_at DESC)` — monitor detail incidents.

### `incident_events`
Append-only chronological audit trail for each incident.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `incident_id` | `UUID` | FK → `incidents.id` (`CASCADE`), NOT NULL | |
| `event_type` | `VARCHAR(50)` | NOT NULL | `CREATED`, `CHECK_FAILED`, `ACKNOWLEDGED`, `RESOLVED`, `AUTO_RESOLVED` |
| `description` | `TEXT` | NOT NULL | Human-readable summary |
| `metadata` | `JSONB` | NOT NULL, DEFAULT `'{}'` | Mapped in SQLAlchemy as `event_metadata` (avoids colliding with `Base.metadata`) |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | UTC |

- Index: `(incident_id, created_at ASC)`.

### `notifications`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `workspace_id` | `UUID` | FK → `workspaces.id` (`CASCADE`), NOT NULL | |
| `user_id` | `UUID` | FK → `users.id` (`CASCADE`), NOT NULL | Recipient |
| `incident_id` | `UUID` | FK → `incidents.id` (`CASCADE`), NULL | |
| `channel` | `VARCHAR(20)` | NOT NULL, CHECK IN (`IN_APP`,`EMAIL`) | |
| `event_type` | `VARCHAR(30)` | NOT NULL | e.g., `INCIDENT_OPENED`, `INCIDENT_RESOLVED` |
| `status` | `VARCHAR(20)` | NOT NULL, DEFAULT `'PENDING'`, CHECK IN (`PENDING`,`SENT`,`FAILED`) | |
| `dedupe_key` | `VARCHAR(255)` | NOT NULL, UNIQUE | e.g., `incident:{id}:opened:in_app:{user_id}` |
| `message` | `TEXT` | NOT NULL | |
| `read_at` | `TIMESTAMPTZ` | NULL | For in-app read tracking |
| `sent_at` | `TIMESTAMPTZ` | NULL | |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | UTC |

- Indexes:
  - `(workspace_id, user_id, read_at, created_at DESC)` — unread inbox queries.

---

## 3. Deletion & Retention Strategy

- **Monitor deletion:** `ON DELETE CASCADE` removes associated `check_results`, `incidents`, `incident_events`, and `notifications` in MVP. Revisit soft-delete only if compliance/audit requirements emerge.
- **Historical retention:** Target 30-day retention for raw `check_results` (batched delete job introduced in Phase 6).
- **Deferred tables (introduced only when their phase starts):** `aggregated_metrics` (Phase 6), `runbooks`, `documents`, `document_chunks`, `ai_investigations`, `ai_investigation_evidence` (Phase 7), `monitor_headers`, `api_keys`, `audit_logs`.
