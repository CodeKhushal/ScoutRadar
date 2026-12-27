# ADR-003: Flat `/api/v1` Routes with `X-Workspace-ID` & SSRF Controls

- **Status:** Accepted
- **Date:** 2026-12-25

## Context
ScoutRadar is multi-tenant by workspace. We evaluated nested URLs (`/api/v1/workspaces/{workspace_id}/monitors`) versus flat resource URLs (`/api/v1/monitors`). Additionally, the worker executes HTTP requests to user-provided URLs, creating a critical SSRF surface.

## Decision
1. **API URL style:** Use **flat `/api/v1/...` routes** (`/api/v1/monitors`, `/api/v1/incidents`, `/api/v1/notifications`, `/api/v1/dashboard/...`) paired with an explicit, **required `X-Workspace-ID` header** on all workspace-scoped requests.
   - Missing/malformed header → `400 Bad Request`.
   - Non-member or unknown workspace → `404 Not Found`.
   - Insufficient role → `403 Forbidden`.
   - Never guess a default workspace server-side and never trust `workspace_id` in request bodies.
   - Every service query scopes by `(id, workspace_id)`.
2. **SSRF controls:** Validate scheme (`http`/`https`), ports (`80`/`443`), DNS-resolved IPs (blocking loopback, private, link-local, metadata, IPv6-mapped variants), pin the resolved IP for the connection, disable automatic redirects, and revalidate every redirect hop (max 5).

## Rationale
- Flat routes match the original API table in `writing-block.md` cleanly and keep endpoint URLs concise while still enforcing explicit tenant context through one reusable FastAPI dependency.
- IP pinning + manual redirect validation closes DNS rebinding and redirect-to-localhost SSRF bypasses that string-only URL checks miss.

## Consequences
- Positive: Concise REST URLs, matches `writing-block.md`, strong tenant & SSRF security boundaries.
- Negative: Clients must remember to send `X-Workspace-ID` on every workspace-scoped request (and copy-pasted URLs do not embed the workspace ID). Frontend API helper will attach it centrally.
