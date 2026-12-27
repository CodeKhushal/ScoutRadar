from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import PaginationParams
from app.modules.checks.models import CheckResult
from app.modules.checks.schemas import MonitorStatusRead
from app.modules.incidents.models import Incident, IncidentStatus
from app.modules.monitors.service import get_monitor


async def list_monitor_checks(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    monitor_id: UUID,
    pagination: PaginationParams,
    status: str | None = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
) -> tuple[list[CheckResult], int]:
    # Enforce workspace ownership before querying check history.
    await get_monitor(db, workspace_id=workspace_id, monitor_id=monitor_id)

    conditions = [CheckResult.monitor_id == monitor_id]
    if status is not None:
        conditions.append(CheckResult.status == status.upper())
    if from_dt is not None:
        conditions.append(CheckResult.checked_at >= from_dt)
    if to_dt is not None:
        conditions.append(CheckResult.checked_at <= to_dt)

    count_stmt = select(func.count(CheckResult.id)).where(*conditions)
    total = int((await db.execute(count_stmt)).scalar_one())

    stmt = (
        select(CheckResult)
        .where(*conditions)
        .order_by(CheckResult.checked_at.desc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
    )
    items = list((await db.execute(stmt)).scalars().all())
    return items, total


async def get_monitor_status(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    monitor_id: UUID,
) -> MonitorStatusRead:
    monitor = await get_monitor(db, workspace_id=workspace_id, monitor_id=monitor_id)

    latest_stmt = (
        select(CheckResult)
        .where(CheckResult.monitor_id == monitor.id)
        .order_by(CheckResult.checked_at.desc())
        .limit(1)
    )
    latest_check = (await db.execute(latest_stmt)).scalar_one_or_none()

    incident_stmt = select(Incident.id).where(
        Incident.monitor_id == monitor.id,
        Incident.status.in_((IncidentStatus.OPEN.value, IncidentStatus.ACKNOWLEDGED.value)),
    )
    active_incident_id = (await db.execute(incident_stmt)).scalar_one_or_none()

    return MonitorStatusRead(
        monitor_id=monitor.id,
        name=monitor.name,
        is_active=monitor.is_active,
        last_status=monitor.last_status,
        last_checked_at=monitor.last_checked_at,
        next_check_at=monitor.next_check_at,
        consecutive_failures=monitor.consecutive_failures,
        consecutive_successes=monitor.consecutive_successes,
        latest_http_status_code=latest_check.http_status_code if latest_check else None,
        latest_response_time_ms=latest_check.response_time_ms if latest_check else None,
        active_incident_id=active_incident_id,
    )
