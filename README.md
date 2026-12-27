# ScoutRadar

> **Monitor APIs. Detect anomalies. Investigate incidents. Keep your applications healthy.**

ScoutRadar is an AI-powered API monitoring and incident intelligence platform for backend developers and small engineering teams. It monitors HTTP/HTTPS endpoints asynchronously, records health and latency metrics, detects and tracks incidents through recovery, and will layer evidence-based AI investigation on top of reliable core telemetry.

- **Status:** Phase 8 Complete — Production-Ready (Phases 0–8: Auth/OAuth/OTP, Worker, Incidents, Analytics, Multi-LLM RAG, React UI, Docker, CI, Rate Limiting)
- **Architecture:** Modular Monolith + Separate Asynchronous Background Worker
- **Primary Spec:** [writing-block.md](writing-block.md)

---

## MVP Scope

1. **Authentication & Workspaces:** Registration, login (Argon2id + JWT), workspace creation, RBAC (`OWNER`, `ADMIN`, `MEMBER`), and strict tenant isolation via `X-Workspace-ID`.
2. **Monitor Management:** CRUD, pause/resume, configurable interval, timeout, expected HTTP status codes, and failure/recovery thresholds (GET-only in MVP).
3. **Monitoring Engine:** Independent Python worker using PostgreSQL lease-based claiming (`FOR UPDATE SKIP LOCKED`), async HTTPX requests, and SSRF protection (DNS validation, pinned IP / redirect revalidation, port restrictions).
4. **Check Results & Metrics:** Raw check persistence separated from aggregated metrics (uptime %, avg/min/max/P95 latency, error rate).
5. **Incident Lifecycle:** Consecutive-failure creation, DB-guaranteed uniqueness (partial unique index), acknowledgement, auto-resolution on consecutive recoveries, and chronological event timeline.
6. **Notifications & Dashboard:** In-app notifications with deduplication keys (email behind a pluggable adapter), plus a React + TypeScript dashboard (Phase 5).

**Deferred / Post-MVP:** AI Incident Assistant & RAG runbooks (Gemini API — Phase 7), Redis + Celery, Slack/Teams/webhooks, custom secret headers, API-key log ingestion, distributed tracing, and auto-remediation.

---

## High-Level Architecture

```mermaid
flowchart TD
    Dev["Developer"] --> UI["React + TypeScript UI (Phase 5)"]
    UI --> API["FastAPI Backend (/api/v1)"]
    API --> DB[("PostgreSQL")]
    Worker["Monitoring Worker (async HTTPX)"] --> DB
    Worker -->|"SSRF-guarded GET"| Targets["External API Targets"]
    Worker --> Incidents["Incident & Alert Engine"]
    Incidents --> DB
```

See [docs/architecture.md](docs/architecture.md) for module boundaries and data flow.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2 |
| Database & ORM | PostgreSQL, SQLAlchemy 2.x (async), `asyncpg`, Alembic |
| Worker / HTTP | Standalone async Python worker, HTTPX |
| Frontend (Phase 5) | React, TypeScript, Tailwind CSS, Recharts |
| Testing & Lint | Pytest, Ruff, Vitest + React Testing Library |
| Future AI (Phase 7) | Google Gemini API + runbook RAG |

---

## Local Development Prerequisites

| Tool | Purpose | Notes |
|---|---|---|
| Python 3.12 + `uv` | Backend & worker runtime and dependency management | Pin 3.12 (avoid 3.15 native wheel issues) |
| PostgreSQL | Primary & test databases (`scoutradar`, `scoutradar_test`) | Homebrew PostgreSQL 19 or Docker Compose |
| Docker (optional) | Containerized Postgres / deployment parity | Template provided in `docker-compose.yml` |
| Node.js + npm (Phase 5) | Frontend dev server and tests | Not required for Phases 1–4 |

### Environment & Backend Setup

```bash
cp .env.example .env
# Edit .env with local credentials and a random JWT_SECRET_KEY (min 32 bytes).

# Create local PostgreSQL databases (if not already created)
createdb scoutradar
createdb scoutradar_test

# Install dependencies (Python 3.12 via uv)
cd backend
uv sync

# Apply migrations
uv run alembic upgrade head

# Run API server
uv run uvicorn app.main:app --reload

# Run monitoring worker (separate terminal)
uv run python -m app.worker.main

# Run tests and linter
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

### Frontend Setup (Phase 5)

```bash
cd frontend
npm install

# Run Vite dev server (proxies /api -> http://127.0.0.1:8000)
npm run dev

# Type-check, test, and build
npm run typecheck
npm test
npm run build
```

### Google & GitHub OAuth Setup (Optional)

Add credentials to `.env` to enable social sign-in and registration:

```env
OAUTH_REDIRECT_BASE_URL=http://localhost:8000
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GITHUB_CLIENT_ID=...
GITHUB_CLIENT_SECRET=...
```

Authorized callback URLs to register in each provider console:
- **Google:** `http://localhost:8000/api/v1/auth/oauth/google/callback`
- **GitHub:** `http://localhost:8000/api/v1/auth/oauth/github/callback`

### Free Email OTP Verification

New email/password registrations trigger a 6-digit OTP (hashed with HMAC-SHA256, 10-minute expiry, 5 max attempts, 60s resend cooldown). OAuth accounts with verified provider emails are marked verified automatically.

- **Local dev (default, free):** `EMAIL_PROVIDER=console` prints the 6-digit OTP code in the backend terminal logs.
- **Production free HTTPS email (recommended for Render Free):** Set `EMAIL_PROVIDER=brevo`, `EMAIL_FROM` (verified Brevo sender), and `BREVO_API_KEY` (300 emails/day free, no credit card, bypasses blocked SMTP ports).
- **Local / non-blocked SMTP:** Set `EMAIL_PROVIDER=smtp` plus `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, and `SMTP_PASSWORD`.

---

## Documentation

- [docs/PRD.md](docs/PRD.md) — Product requirements, MVP scope, and assumptions
- [docs/architecture.md](docs/architecture.md) — Modular monolith & worker architecture
- [docs/database-design.md](docs/database-design.md) — Schema, constraints, indexes, and retention
- [docs/api-contracts.md](docs/api-contracts.md) — REST v1 contracts (`flat /api/v1/...` + `X-Workspace-ID`)
- [docs/monitoring-engine.md](docs/monitoring-engine.md) — Scheduler, lease claiming, result classification, SSRF
- [docs/incident-lifecycle.md](docs/incident-lifecycle.md) — State machine and concurrency guarantees
- [docs/security.md](docs/security.md) — Auth, RBAC, SSRF, and secrets policy
- [docs/testing-strategy.md](docs/testing-strategy.md) — Unit, integration, and worker test plan
- [docs/deployment.md](docs/deployment.md) — Local & cloud deployment plan
- [docs/adr/](docs/adr/) — Architecture Decision Records
