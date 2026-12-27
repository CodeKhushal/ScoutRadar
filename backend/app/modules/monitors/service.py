from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.pagination import PaginationParams
from app.modules.monitors.models import Monitor
from app.modules.monitors.schemas import MonitorCreate, MonitorUpdate


async def create_monitor(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    payload: MonitorCreate,
) -> Monitor:
    monitor = Monitor(
        workspace_id=workspace_id,
        name=payload.name,
        description=payload.description,
        target_url=payload.target_url,
        http_method=payload.http_method,
        check_interval_seconds=payload.check_interval_seconds,
        timeout_seconds=payload.timeout_seconds,
        expected_status_codes=payload.expected_status_codes,
        failure_threshold=payload.failure_threshold,
        recovery_threshold=payload.recovery_threshold,
        is_active=True,
        next_check_at=datetime.now(tz=UTC),
    )
    db.add(monitor)
    await db.commit()
    await db.refresh(monitor)
    return monitor


async def list_monitors(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    pagination: PaginationParams,
    is_active: bool | None = None,
    last_status: str | None = None,
    search: str | None = None,
) -> tuple[list[Monitor], int]:
    conditions = [Monitor.workspace_id == workspace_id]
    if is_active is not None:
        conditions.append(Monitor.is_active == is_active)
    if last_status is not None:
        conditions.append(Monitor.last_status == last_status.upper())
    if search:
        pattern = f"%{search.strip()}%"
        conditions.append(or_(Monitor.name.ilike(pattern), Monitor.target_url.ilike(pattern)))

    count_stmt = select(func.count(Monitor.id)).where(*conditions)
    total = int((await db.execute(count_stmt)).scalar_one())

    items_stmt = (
        select(Monitor)
        .where(*conditions)
        .order_by(Monitor.created_at.desc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
    )
    items = list((await db.execute(items_stmt)).scalars().all())
    return items, total


async def get_monitor(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    monitor_id: UUID,
) -> Monitor:
    stmt = select(Monitor).where(
        Monitor.id == monitor_id,
        Monitor.workspace_id == workspace_id,
    )
    monitor = (await db.execute(stmt)).scalar_one_or_none()
    if monitor is None:
        raise NotFoundError("Monitor not found", code="MONITOR_NOT_FOUND")
    return monitor


async def update_monitor(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    monitor_id: UUID,
    payload: MonitorUpdate,
) -> Monitor:
    monitor = await get_monitor(db, workspace_id=workspace_id, monitor_id=monitor_id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(monitor, field, value)

    await db.commit()
    await db.refresh(monitor)
    return monitor


async def delete_monitor(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    monitor_id: UUID,
) -> None:
    monitor = await get_monitor(db, workspace_id=workspace_id, monitor_id=monitor_id)
    await db.delete(monitor)
    await db.commit()


async def pause_monitor(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    monitor_id: UUID,
) -> Monitor:
    monitor = await get_monitor(db, workspace_id=workspace_id, monitor_id=monitor_id)
    monitor.is_active = False
    monitor.locked_by = None
    monitor.locked_until = None
    await db.commit()
    await db.refresh(monitor)
    return monitor


async def resume_monitor(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    monitor_id: UUID,
) -> Monitor:
    monitor = await get_monitor(db, workspace_id=workspace_id, monitor_id=monitor_id)
    monitor.is_active = True
    monitor.next_check_at = datetime.now(tz=UTC)
    await db.commit()
    await db.refresh(monitor)
    return monitor
