import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ConflictError, NotFoundError
from app.core.pagination import PaginationParams
from app.modules.checks.models import CheckResult, CheckStatus
from app.modules.incidents.models import (
    Incident,
    IncidentEvent,
    IncidentEventType,
    IncidentSeverity,
    IncidentStatus,
)
from app.modules.monitors.models import Monitor
from app.modules.notifications.models import NotificationEventType
from app.modules.notifications.service import create_incident_notifications

logger = logging.getLogger(__name__)

ACTIVE_STATUSES = (IncidentStatus.OPEN.value, IncidentStatus.ACKNOWLEDGED.value)


async def _get_active_incident(db: AsyncSession, monitor_id: UUID) -> Incident | None:
    stmt = select(Incident).where(
        Incident.monitor_id == monitor_id,
        Incident.status.in_(ACTIVE_STATUSES),
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def evaluate_incident_for_check(
    db: AsyncSession,
    *,
    monitor: Monitor,
    check: CheckResult,
) -> Incident | None:
    """Evaluate incident creation/update/auto-resolution inside the worker's transaction.

    Caller MUST hold the monitor row lock (SELECT ... FOR UPDATE) and must already
    have updated monitor.consecutive_failures / monitor.consecutive_successes.
    """
    active = await _get_active_incident(db, monitor.id)

    if check.status != CheckStatus.HEALTHY.value:
        if active is not None:
            active.last_error_type = check.error_type or check.status
            active.last_error_message = check.error_message
            return active

        if monitor.consecutive_failures < monitor.failure_threshold:
            return None

        title = f"{monitor.name} is failing health checks"
        description = (
            f"Detected {monitor.consecutive_failures} consecutive failed checks "
            f"(latest status: {check.status})."
        )
        new_incident = Incident(
            workspace_id=monitor.workspace_id,
            monitor_id=monitor.id,
            title=title,
            description=description,
            severity=IncidentSeverity.HIGH.value,
            status=IncidentStatus.OPEN.value,
            started_at=check.checked_at,
            last_error_type=check.error_type or check.status,
            last_error_message=check.error_message,
        )
        try:
            async with db.begin_nested():
                db.add(new_incident)
                await db.flush()
        except IntegrityError:
            # Rare concurrent race hit uq_incidents_active_per_monitor; reuse active incident.
            logger.warning(
                "Duplicate active incident prevented by partial unique index",
                extra={"monitor_id": str(monitor.id)},
            )
            return await _get_active_incident(db, monitor.id)

        db.add(
            IncidentEvent(
                incident_id=new_incident.id,
                event_type=IncidentEventType.CREATED.value,
                description=description,
                event_metadata={
                    "check_id": str(check.id),
                    "check_status": check.status,
                    "http_status_code": check.http_status_code,
                    "consecutive_failures": monitor.consecutive_failures,
                },
            )
        )
        await create_incident_notifications(
            db,
            workspace_id=monitor.workspace_id,
            incident_id=new_incident.id,
            event_type=NotificationEventType.INCIDENT_OPENED,
            message=f"Incident opened for {monitor.name}: {description}",
        )
        return new_incident

    # Check is HEALTHY — check for automatic recovery resolution.
    if active is not None and monitor.consecutive_successes >= monitor.recovery_threshold:
        active.status = IncidentStatus.RESOLVED.value
        active.resolved_at = check.checked_at
        active.resolved_by = None

        description = (
            f"Monitor recovered after {monitor.consecutive_successes} consecutive healthy checks."
        )
        db.add(
            IncidentEvent(
                incident_id=active.id,
                event_type=IncidentEventType.AUTO_RESOLVED.value,
                description=description,
                event_metadata={
                    "check_id": str(check.id),
                    "http_status_code": check.http_status_code,
                    "consecutive_successes": monitor.consecutive_successes,
                },
            )
        )
        await create_incident_notifications(
            db,
            workspace_id=monitor.workspace_id,
            incident_id=active.id,
            event_type=NotificationEventType.INCIDENT_RESOLVED,
            message=f"Incident resolved for {monitor.name}: {description}",
        )
        return active

    return active


async def list_incidents(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    pagination: PaginationParams,
    status: str | None = None,
    severity: str | None = None,
    monitor_id: UUID | None = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
) -> tuple[list[Incident], int]:
    conditions = [Incident.workspace_id == workspace_id]
    if status is not None:
        conditions.append(Incident.status == status.upper())
    if severity is not None:
        conditions.append(Incident.severity == severity.upper())
    if monitor_id is not None:
        conditions.append(Incident.monitor_id == monitor_id)
    if from_dt is not None:
        conditions.append(Incident.started_at >= from_dt)
    if to_dt is not None:
        conditions.append(Incident.started_at <= to_dt)

    count_stmt = select(func.count(Incident.id)).where(*conditions)
    total = int((await db.execute(count_stmt)).scalar_one())

    stmt = (
        select(Incident)
        .where(*conditions)
        .order_by(Incident.started_at.desc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
    )
    items = list((await db.execute(stmt)).scalars().all())
    return items, total


async def get_incident_detail(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    incident_id: UUID,
) -> Incident:
    stmt = (
        select(Incident)
        .options(selectinload(Incident.events))
        .execution_options(populate_existing=True)
        .where(
            Incident.id == incident_id,
            Incident.workspace_id == workspace_id,
        )
    )
    incident = (await db.execute(stmt)).scalar_one_or_none()
    if incident is None:
        raise NotFoundError("Incident not found", code="INCIDENT_NOT_FOUND")
    return incident


async def acknowledge_incident(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    incident_id: UUID,
    user_id: UUID,
) -> Incident:
    stmt = select(Incident).where(
        Incident.id == incident_id,
        Incident.workspace_id == workspace_id,
    )
    incident = (await db.execute(stmt)).scalar_one_or_none()
    if incident is None:
        raise NotFoundError("Incident not found", code="INCIDENT_NOT_FOUND")
    if incident.status != IncidentStatus.OPEN.value:
        raise ConflictError(
            f"Cannot acknowledge incident in status {incident.status}",
            code="INVALID_INCIDENT_STATE",
        )

    now = datetime.now(tz=UTC)
    incident.status = IncidentStatus.ACKNOWLEDGED.value
    incident.acknowledged_at = now
    incident.acknowledged_by = user_id

    db.add(
        IncidentEvent(
            incident_id=incident.id,
            event_type=IncidentEventType.ACKNOWLEDGED.value,
            description="Incident acknowledged by user.",
            event_metadata={"user_id": str(user_id)},
        )
    )
    await db.commit()
    return await get_incident_detail(db, workspace_id=workspace_id, incident_id=incident.id)


async def resolve_incident(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    incident_id: UUID,
    user_id: UUID,
) -> Incident:
    stmt = select(Incident).where(
        Incident.id == incident_id,
        Incident.workspace_id == workspace_id,
    )
    incident = (await db.execute(stmt)).scalar_one_or_none()
    if incident is None:
        raise NotFoundError("Incident not found", code="INCIDENT_NOT_FOUND")
    if incident.status == IncidentStatus.RESOLVED.value:
        raise ConflictError("Incident is already resolved", code="INVALID_INCIDENT_STATE")

    now = datetime.now(tz=UTC)
    incident.status = IncidentStatus.RESOLVED.value
    incident.resolved_at = now
    incident.resolved_by = user_id

    db.add(
        IncidentEvent(
            incident_id=incident.id,
            event_type=IncidentEventType.RESOLVED.value,
            description="Incident manually resolved by user.",
            event_metadata={"user_id": str(user_id)},
        )
    )
    await create_incident_notifications(
        db,
        workspace_id=workspace_id,
        incident_id=incident.id,
        event_type=NotificationEventType.INCIDENT_RESOLVED,
        message=f"Incident resolved: {incident.title}",
    )
    await db.commit()
    return await get_incident_detail(db, workspace_id=workspace_id, incident_id=incident.id)
