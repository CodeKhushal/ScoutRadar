# ADR-001: Modular Monolith with Separate Background Worker

- **Status:** Accepted
- **Date:** 2026-12-25

## Context
ScoutRadar needs a REST API, authentication, workspace management, scheduled HTTP health checks, incident evaluation, analytics, and eventually AI-assisted investigation. It is starting as a single-developer MVP.

## Decision
Build a **modular monolith** (`backend/app/modules/`) deployed as two processes sharing one codebase and PostgreSQL database:
1. **FastAPI API server** for synchronous client requests.
2. **Standalone Python monitoring worker** (`app.worker.main`) for scheduled outbound health checks and incident evaluation.

## Rationale
- Avoids microservice operational overhead (multiple repos, service discovery, distributed tracing, duplicate schemas).
- Keeps outbound HTTP checks completely isolated from API request latency and restarts.
- Clear module boundaries (`router`, `schemas`, `service`, `models`) allow extracting components later if scale demands it.

## Consequences
- Positive: Fast iteration, shared models/validation, simple local debugging.
- Negative: API and worker share DB connection pools and migrations; schema changes must remain backward-compatible across rolling restarts.
