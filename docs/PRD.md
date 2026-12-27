# ScoutRadar — Product Requirements Document (PRD)

**Version:** 1.1 (Aligned with `writing-block.md`)  
**Status:** Approved for MVP Implementation

## 1. Objective

Build a reliable, developer-focused API monitoring and incident management platform that answers:

1. **What is broken?** — Surface failing and degraded HTTP/HTTPS endpoints quickly.
2. **When and how did it happen?** — Preserve check history, latency metrics, and incident timelines.
3. **What should I investigate next?** — *(Post-MVP / Phase 7)* Grounded AI investigation citing monitoring evidence and runbooks.

## 2. Target Users

- Independent backend and full-stack developers
- Small startup engineering teams maintaining HTTP/HTTPS APIs

## 3. MVP Functional Requirements (Phases 1–6)

| Module | Requirement | Priority |
|---|---|---|
| Auth & Users | Register, login, profile (`GET /auth/me`), Argon2id hashing, JWT auth | Critical |
| Workspaces | Create/list/get/update workspaces; membership & RBAC (`OWNER`, `ADMIN`, `MEMBER`); strict workspace isolation via `X-Workspace-ID` | High |
| Monitors | Create, list, view, update, pause, resume, delete HTTP/HTTPS `GET` monitors; configure interval, timeout, expected status codes, failure/recovery thresholds | Critical |
| Monitoring Engine | Separate async worker using PostgreSQL lease-based scheduling, HTTPX, SSRF protection, and fault isolation per monitor | Critical |
| Check Results | Store raw check outcomes (`HEALTHY`, `UNHEALTHY`, `TIMEOUT`, `CONNECTION_ERROR`, `DNS_ERROR`), status code, latency, error type/message, UTC timestamp | Critical |
| Incidents | Detect repeated failures, create `OPEN` incident (no duplicates), acknowledge, auto-resolve on recovery, maintain chronological `incident_events` | Critical |
| Notifications | In-app notifications (`GET`, mark read) with deduplication; pluggable `NotificationSender` for future email/Slack | High |
| Analytics & Dashboard | Summary counts, uptime %, avg/min/max/P95 latency, error rate, recent incidents, time-range & monitor filters | Critical |

## 4. Non-Functional Requirements

- **Async & non-blocking:** Health checks never run inside FastAPI request handlers.
- **Reliability:** One failing monitor never crashes the worker; restarts resume safely from PostgreSQL state; duplicate incidents are prevented at the DB layer.
- **Security:** Workspace RBAC on every tenant-scoped request; Argon2id; strict SSRF defense (DNS validation, IP pinning, manual redirect checks, port allowlist); no secrets logged or committed.
- **Timestamps:** All timestamps are timezone-aware UTC (`TIMESTAMPTZ`).
- **Maintainability:** Modular monolith boundaries, typed Python (3.12) & TypeScript, Alembic-only schema changes, automated tests against a real PostgreSQL test DB.

## 5. Out of Scope for MVP (Deferred)

- AI Incident Assistant & RAG runbook retrieval (Phase 7 — Gemini API)
- Custom/secret request headers (`monitor_headers` table)
- HTTP methods beyond `GET`
- Redis & Celery distributed queue
- Email delivery provider integration (console adapter in MVP)
- Slack, Microsoft Teams, webhooks
- API-key log/event ingestion REST API
- Kubernetes monitoring, distributed tracing, automatic remediation

## 6. Key Assumptions & Defaults

| Setting | Default | Notes |
|---|---|---|
| Check interval | 60s (`30..3600s` allowed) | Configurable per monitor |
| Request timeout | 10s (`1..30s` allowed) | Configurable per monitor |
| Expected status codes | `[200]` (`100..599` validated) | Configurable per monitor |
| Consecutive failure threshold | 3 | Creates `OPEN` incident |
| Consecutive recovery threshold | 2 | Resolves `OPEN` or `ACKNOWLEDGED` incident |
| Incident severity | `HIGH` | Enum: `CRITICAL`, `HIGH`, `MEDIUM`, `LOW` |
| Access JWT lifetime | 60 min | Refresh/revocation deferred to Phase 8 |
| Raw check retention target | 30 days | Enforcement job added in Phase 6 |
| Deletion semantics | `ON DELETE CASCADE` on monitor removal | Soft delete deferred unless audit trail requires it |

## 7. MVP Completion Criteria

A user can sign up, create a workspace, register an API monitor, observe automated health checks and historical latency/uptime metrics, see an incident created after repeated failures (with an in-app notification), acknowledge it, and observe automatic resolution when the API recovers.
