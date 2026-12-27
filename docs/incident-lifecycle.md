# ScoutRadar — Incident Lifecycle

## 1. States & Transitions

```mermaid
stateDiagram-v2
    [*] --> OPEN : consecutive_failures >= failure_threshold (no active incident)
    OPEN --> ACKNOWLEDGED : User acknowledges
    OPEN --> RESOLVED : User resolves OR consecutive_successes >= recovery_threshold
    ACKNOWLEDGED --> RESOLVED : User resolves OR consecutive_successes >= recovery_threshold
    RESOLVED --> [*]
```

- **Active incident:** status in `('OPEN', 'ACKNOWLEDGED')`.
- **Database invariant:** Partial unique index `uq_incidents_active_per_monitor` enforces at most **one** active incident per monitor.
- **Severity:** `CRITICAL`, `HIGH` (default for outage incidents), `MEDIUM`, `LOW`.

---

## 2. Automated Evaluation Rules (Inside Worker Tx 2)

For each persisted check result, while holding the monitor row lock (`FOR UPDATE`):

### If check is NOT `HEALTHY`:
1. `consecutive_failures += 1`, `consecutive_successes = 0`.
2. Check for an active incident (`OPEN` or `ACKNOWLEDGED`) for this `monitor_id`.
3. **If none exists** AND `consecutive_failures >= monitor.failure_threshold`:
   - Insert `incidents` row (`status='OPEN'`, `severity='HIGH'`, `started_at=check.checked_at`).
   - Insert `incident_events` row (`event_type='CREATED'`).
   - Insert deduplicated `notifications` rows (`channel='IN_APP'`, `event_type='INCIDENT_OPENED'`, `dedupe_key='incident:{incident_id}:opened:in_app:{user_id}'`) for workspace members.
   - *(On `IntegrityError` from the partial unique index in a rare race, handle gracefully without creating a duplicate.)*
4. **If an active incident already exists:**
   - Update `last_error_type` and `last_error_message`.
   - Do **not** create a duplicate incident or resend opened notifications.

### If check IS `HEALTHY`:
1. `consecutive_successes += 1`, `consecutive_failures = 0`.
2. If an active incident (`OPEN` or `ACKNOWLEDGED`) exists AND `consecutive_successes >= monitor.recovery_threshold`:
   - Update incident: `status='RESOLVED'`, `resolved_at=check.checked_at`, `resolved_by=NULL`.
   - Insert `incident_events` row (`event_type='AUTO_RESOLVED'`).
   - Insert deduplicated `notifications` rows (`event_type='INCIDENT_RESOLVED'`).

---

## 3. Manual Actions (Via API)

- **Acknowledge (`POST /api/v1/incidents/{id}/acknowledge`):**
  - Only valid when `status == 'OPEN'` (returns `409 Conflict` if already `ACKNOWLEDGED` or `RESOLVED`).
  - Sets `status='ACKNOWLEDGED'`, `acknowledged_at=now()`, `acknowledged_by=current_user.id`.
  - Appends `ACKNOWLEDGED` event to `incident_events`.
- **Resolve (`POST /api/v1/incidents/{id}/resolve`):**
  - Valid when `status IN ('OPEN', 'ACKNOWLEDGED')` (returns `409 Conflict` if already `RESOLVED`).
  - Sets `status='RESOLVED'`, `resolved_at=now()`, `resolved_by=current_user.id`.
  - Appends `RESOLVED` event to `incident_events`.
  - Emits deduplicated `INCIDENT_RESOLVED` notification.

*(Note: When an incident is manually resolved while the endpoint is still down, if the monitor keeps failing, the next check increments `consecutive_failures` and may open a new incident once threshold is met. Resetting `consecutive_failures` on manual resolve is optional and will be evaluated during Phase 4 testing.)*
