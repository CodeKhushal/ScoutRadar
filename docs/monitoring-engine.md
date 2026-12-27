# ScoutRadar — Monitoring Engine Design

The monitoring worker is an independent async Python process (`app.worker.main`) that polls PostgreSQL, claims due monitors safely, executes SSRF-guarded HTTPX checks, persists results, and evaluates incidents.

---

## 1. Execution Loop & Lease Claiming

We **never** hold a database transaction open across an outbound HTTP request (a 10–30s request would exhaust connection pools and hit idle transaction limits). Instead, execution uses two short transactions separated by async I/O:

```text
Tx 1 (claim, <10ms):
  SELECT id FROM monitors
  WHERE is_active = true
    AND next_check_at <= now()
    AND (locked_until IS NULL OR locked_until < now())
  ORDER BY next_check_at ASC
  LIMIT :batch_size
  FOR UPDATE SKIP LOCKED

  UPDATE monitors
  SET locked_by = :worker_id,
      locked_until = now() + interval ':lease_seconds seconds'
  WHERE id = ANY(:ids)
  RETURNING *

Async I/O (no DB lock held, bounded by asyncio.Semaphore):
  1. Validate URL + resolve DNS + SSRF checks
  2. Execute HTTPX GET with configured timeout & manual redirect revalidation
  3. Measure elapsed monotonic time and classify result

Tx 2 (persist & evaluate, <20ms):
  1. Lock monitor row FOR UPDATE (verify lease ownership or active state)
  2. INSERT check_results row
  3. Update consecutive_failures / consecutive_successes, last_status, last_checked_at
  4. Set next_check_at = checked_at + check_interval_seconds  (no catch-up storms!)
  5. Clear locked_by = NULL, locked_until = NULL
  6. Evaluate incident open / update / auto-resolve inside the SAME transaction
  7. Insert deduplicated notification rows if state transitioned
```

### Why This Handles Failures & Scale
- **Multiple workers:** `FOR UPDATE SKIP LOCKED` prevents two workers from claiming the same row.
- **Worker crash:** If a worker dies mid-check, `locked_until` expires automatically and another worker reclaims the monitor.
- **Paused while in-flight:** In Tx 2, if `is_active` is now `false`, we still clear the lease and skip updating `next_check_at` / triggering incidents.
- **Missed checks / downtime:** Setting `next_check_at = checked_at + interval` avoids thundering-herd catch-up bursts after restarts.
- **Single bad target:** Every per-monitor coroutine catches unexpected exceptions, logs them, persists a classified failure if appropriate, and releases the lease — never crashing the worker loop.

---

## 2. Check Result Classification

| Condition | `check_results.status` | Counts as Healthy? | `response_time_ms` |
|---|---|---|---|
| HTTP response in `expected_status_codes` | `HEALTHY` | Yes | Measured ms |
| HTTP response NOT in `expected_status_codes` | `UNHEALTHY` | No | Measured ms |
| `httpx.TimeoutException` | `TIMEOUT` | No | `NULL` |
| `socket.gaierror` / DNS failure | `DNS_ERROR` | No | `NULL` |
| `httpx.ConnectError`, TLS error, blocked SSRF target, excessive redirects, protocol error | `CONNECTION_ERROR` | No | `NULL` |

Error messages are truncated (e.g., max 500 chars) and sanitized so no credentials or raw stack traces are stored.

---

## 3. SSRF Protection Rules

Because users supply arbitrary URLs, SSRF is a critical risk:

1. **Scheme allowlist:** Only `http` and `https`.
2. **Port allowlist:** Only `80` and `443` by default (non-standard ports blocked unless explicitly permitted in test/dev configuration).
3. **DNS resolution & IP validation:** Resolve all A/AAAA records and reject any address that is:
   - Loopback (`127.0.0.0/8`, `::1`)
   - Private RFC1918 (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`)
   - Unique local IPv6 (`fc00::/7`)
   - Link-local / cloud metadata (`169.254.0.0/16`, `fe80::/10`, `169.254.169.254`, `fd00:ec2::254`)
   - Multicast, unspecified (`0.0.0.0`, `::`), or reserved
   - IPv4-mapped IPv6 addresses wrapping any blocked IPv4 address (`::ffff:127.0.0.1`)
4. **DNS rebinding defense:** Connect directly to the validated IP (setting the HTTP `Host` header and TLS SNI to the original hostname) so a second DNS lookup cannot switch to an internal IP between validation and connect.
5. **Redirect handling:** Set `follow_redirects=False` and manually follow redirects up to **5 hops**, re-running full URL/DNS/IP validation on every `Location` target.
6. **Testing:** Unit tests use `httpx.MockTransport`; integration tests can enable loopback only via explicit test-only policy injection (`ALLOW_PRIVATE_NETWORK_TARGETS=true` is rejected when `APP_ENV=production`).
