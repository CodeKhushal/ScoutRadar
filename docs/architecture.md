# ScoutRadar — System Architecture

## 1. Architectural Style

**Modular Monolith with a Separate Asynchronous Background Worker**, sharing a single PostgreSQL database and codebase.

Why this over microservices:
- Minimizes operational overhead for an initial single-developer build.
- Keeps strict domain boundaries inside `backend/app/modules/` so components can be extracted later if workload warrants it.
- Shares SQLAlchemy models, Pydantic validation, SSRF guards, and incident logic between API and worker without network hops or duplicate schemas.

---

## 2. Runtime Components

```mermaid
flowchart LR
    Client["Web UI / API Client"] -->|HTTPS + JWT + X-Workspace-ID| API["FastAPI Process"]
    API --> DB[("PostgreSQL")]
    Worker["Monitoring Worker Process"] -->|"Lease claim / result write"| DB
    Worker -->|"SSRF-guarded HTTPX GET"| Targets["External APIs"]
    Worker --> Notif["In-App Notification Writer (console email adapter)"]
    Notif --> DB
```

- **FastAPI Process (`app.main:app`):** Handles REST requests, authentication, workspace RBAC, CRUD, incident actions, analytics queries, and health probes. Never executes outbound monitor checks.
- **Monitoring Worker Process (`app.worker.main`):** Independent asyncio loop that claims due monitors in short DB transactions, executes concurrent HTTPX checks with SSRF protection, persists `check_results`, updates `monitors`, runs incident evaluation, and emits deduplicated notifications.
- **PostgreSQL:** Single source of truth for transactional data, check history, worker leases, and incident state.

---

## 3. Repository Layout

```text
ScoutRadar/
├── README.md
├── .env.example
├── .gitignore
├── docker-compose.yml
├── docs/
│   ├── PRD.md, architecture.md, database-design.md, api-contracts.md,
│   │   monitoring-engine.md, incident-lifecycle.md, security.md,
│   │   testing-strategy.md, deployment.md
│   └── adr/
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/
│   ├── app/
│   │   ├── main.py                  # FastAPI app factory & lifespan
│   │   ├── api/v1/router.py         # Aggregates module routers under /api/v1
│   │   ├── core/                    # Config, DB engine/session, logging, security, errors, pagination
│   │   ├── modules/
│   │   │   ├── auth/                # Register, login, JWT, current user
│   │   │   ├── workspaces/          # Workspace CRUD, membership, RBAC dependency
│   │   │   ├── monitors/            # Monitor CRUD, pause/resume, validation
│   │   │   ├── checks/              # CheckResult model, persistence, history queries
│   │   │   ├── incidents/           # State machine, evaluation engine, timeline events
│   │   │   ├── notifications/       # In-app records, dedupe, NotificationSender protocol
│   │   │   └── analytics/           # Uptime, latency (avg/min/max/P95), dashboard queries
│   │   └── worker/
│   │       ├── main.py              # CLI entrypoint & graceful shutdown
│   │       ├── scheduler.py         # Polling loop, lease acquisition, concurrency semaphore
│   │       ├── ssrf.py              # URL/DNS/IP/redirect validation & IP pinning
│   │       ├── executor.py          # Async HTTPX execution & classification
│   │       └── processor.py         # Result write, monitor update, incident trigger
│   └── tests/
│       ├── unit/
│       ├── integration/
│       └── worker/
└── frontend/                        # Created in Phase 5 (React + TypeScript + Tailwind)
```

---

## 4. Module Layering & Dependency Rules

Each business module follows a consistent separation:
- `router.py` — HTTP routing, request parsing, status codes, dependencies. **No business logic or raw SQL.**
- `schemas.py` — Pydantic v2 request/response DTOs.
- `service.py` — Business rules, transaction coordination, tenant scoping.
- `models.py` — SQLAlchemy 2.x ORM definitions (imported into Alembic metadata).
- `dependencies.py` *(optional)* — FastAPI dependencies (e.g., `get_current_user`, `require_workspace_context`).

Cross-module rules:
- Modules may import `core/` and other modules' `service.py` / `models.py` — avoid circular imports.
- Every tenant-scoped DB query **must** filter by `workspace_id` from the validated `WorkspaceContext`.
- `worker/` reuses `checks`, `incidents`, and `notifications` services rather than duplicating persistence or incident rules.

---

## 5. Future Extension Points

- **Distributed Queue (post-MVP):** Swap the polling loop in `worker/scheduler.py` for Redis + Celery while keeping `executor.py` and `processor.py` unchanged.
- **Email / Slack Alerts:** Add concrete implementations of `NotificationSender` alongside the MVP console adapter.
- **AI Incident Assistant (Phase 7):** Add `modules/ai/` with an incident context builder, runbook RAG storage/retrieval, and Gemini API client — reading existing `incidents`, `check_results`, and `incident_events` read-only.
