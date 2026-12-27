# ScoutRadar — Testing Strategy

## 1. Test Pyramid & Database Choice
- **Backend Unit Tests (`backend/tests/unit/`):** Fast, isolated tests for validation, check classification, SSRF IP/URL guards, metrics math, and pure state-transition logic.
- **Backend Integration Tests (`backend/tests/integration/`):** Real HTTP tests via `httpx.AsyncClient` + FastAPI ASGI app against a dedicated **PostgreSQL test database** (`scoutradar_test`). We intentionally avoid SQLite so partial unique indexes, `JSONB`, `TIMESTAMPTZ`, `FOR UPDATE SKIP LOCKED`, and `percentile_cont` match production behavior.
- **Worker Tests (`backend/tests/worker/`):** Lease claiming (including concurrent multi-worker claim tests and expired-lease recovery), `httpx.MockTransport` simulated responses (200, 404, 500, timeout, DNS error, connection error, redirects, SSRF-blocked URLs), and transactional incident open/dedupe/resolve flows.
- **Frontend Tests (Phase 5):** Vitest + React Testing Library covering forms, loading/empty/error states, dashboard rendering, and incident actions.
- **Load Testing (Phase 6):** k6 or Locust against seeded monitors and check histories; results recorded before making any performance claims.

## 2. Quality Gates
- Lint & format check: `ruff check` and `ruff format --check`
- Tests: `pytest` (must run and pass before closing each milestone)
- Migrations: verify `alembic upgrade head` and `alembic downgrade base` (or previous revision) round-trip cleanly.
- Never depend on live external websites in automated tests.
