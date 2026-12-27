# ScoutRadar — Security Baseline

## 1. Authentication & Authorization
- Passwords hashed with **Argon2id** (never stored or logged in plaintext).
- JWT signed with HS256 using `JWT_SECRET_KEY` (validated minimum length in non-development environments; startup fails fast if placeholder is used in production).
- Access tokens expire in 60 minutes (refresh/revocation deferred to Phase 8 hardening).
- Every tenant-scoped endpoint validates `Authorization` **and** `X-Workspace-ID` membership via a single shared dependency.
- Non-members receive `404 Not Found` on workspace checks to avoid leaking workspace existence.
- Every DB query scopes child resources by `workspace_id` in addition to primary `id`.
- Role enforcement (`OWNER`, `ADMIN`, `MEMBER`) gates destructive/mutating monitor and workspace actions.

## 2. API Security
- Pydantic v2 validates all inputs, bounds intervals/timeouts, and validates URL schemes and status code ranges.
- Explicit CORS allowlist (`CORS_ORIGINS`); no wildcard origins with credentials.
- Consistent error responses hide stack traces, SQL queries, and internal secrets.
- Rate limiting and request-size limits enforced before production release (Phase 8).

## 3. SSRF Defense (Critical)
ScoutRadar makes outbound HTTP requests to user-supplied URLs. Protections apply **both** at monitor creation (early user feedback) **and** immediately before every check execution (authoritative defense):
- Only `http` and `https` schemes.
- Default port allowlist: `80` and `443`.
- DNS resolution rejects loopback, RFC1918 private, IPv6 unique-local, link-local, cloud metadata (`169.254.169.254`, `fd00:ec2::254`), multicast, reserved, unspecified, and IPv4-mapped IPv6 variants of the above.
- Connect to the validated IP directly (preserving `Host` header and TLS SNI) to prevent DNS rebinding (TOCTOU).
- Disable automatic redirects; manually validate each redirect hop (max 5 hops).
- `ALLOW_PRIVATE_NETWORK_TARGETS=true` is forbidden when `APP_ENV=production`.
- Production deployments should add egress firewall rules blocking private/metadata CIDRs at the network layer (defense in depth).

## 4. Secrets & Data Protection
- `.env` is gitignored; `.env.example` holds placeholders only.
- Authorization headers, passwords, JWTs, and API keys are redacted from logs.
- Use HTTPS everywhere in production.
- Monitor error messages are truncated and sanitized before persistence.
