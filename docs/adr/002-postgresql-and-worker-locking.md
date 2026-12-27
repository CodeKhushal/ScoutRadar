# ADR-002: PostgreSQL as Primary Store & Lease-Based Worker Locking

- **Status:** Accepted
- **Date:** 2026-12-25

## Context
The spec recommends PostgreSQL for transactional and time-based data and defers Redis + Celery until actually needed. At the same time, multiple worker processes must not execute the same scheduled monitor check concurrently, and worker crashes must self-heal.

## Decision
1. Use **PostgreSQL** as the sole datastore and scheduling coordinator for the MVP (no Redis/Celery yet).
2. Implement **two-phase lease-based claiming** on `monitors` using `locked_by`, `locked_until`, and `FOR UPDATE SKIP LOCKED`:
   - Short Tx 1 claims due monitors and sets `locked_until`.
   - Async HTTP I/O runs outside any DB transaction.
   - Short Tx 2 writes `check_results`, advances `next_check_at = checked_at + interval`, clears the lease, and evaluates incidents atomically.
3. Enforce at most one active incident per monitor via PostgreSQL partial unique index:
   `UNIQUE (monitor_id) WHERE status IN ('OPEN', 'ACKNOWLEDGED')`.

## Rationale
- Holding DB locks during 10–30s HTTP calls exhausts pools and causes lock contention.
- Lease expiry handles crashed workers automatically without external coordination.
- `next_check_at = checked_at + interval` avoids thundering-herd catch-up storms after downtime.
- Partial unique index guarantees no duplicate active incidents even under concurrent races.

## Consequences
- Positive: Zero extra infrastructure in MVP; strong transactional consistency; multi-worker safe.
- Negative: At very high monitor counts (tens of thousands/min), polling overhead grows — at which point Redis/Celery or partitioned job queues can replace `worker/scheduler.py`.
