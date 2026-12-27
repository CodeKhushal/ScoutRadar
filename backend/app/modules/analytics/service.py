from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError
from app.modules.analytics.schemas import (
    DashboardSummaryRead,
    MonitorMetricsRead,
    PerformanceTrendPoint,
    PerformanceTrendRead,
    UptimeTrendPoint,
    UptimeTrendRead,
)
from app.modules.checks.models import CheckResult, CheckStatus
from app.modules.incidents.models import Incident, IncidentStatus
from app.modules.monitors.models import Monitor
from app.modules.monitors.service import get_monitor

RANGE_DELTAS: dict[str, timedelta] = {
    "1h": timedelta(hours=1),
    "6h": timedelta(hours=6),
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
}
BucketSize = Literal["minute", "hour", "day"]


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def resolve_time_window(
    *,
    range_preset: str | None = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
    now: datetime | None = None,
) -> tuple[str, datetime, datetime, BucketSize]:
    """Resolve preset or explicit timestamps into a validated UTC window + bucket size."""
    end = _ensure_utc(to_dt) if to_dt is not None else (now or datetime.now(tz=UTC))

    if from_dt is not None:
        start = _ensure_utc(from_dt)
        label = "custom"
    else:
        preset = (range_preset or "24h").lower()
        delta = RANGE_DELTAS.get(preset)
        if delta is None:
            allowed = ", ".join(RANGE_DELTAS)
            raise BadRequestError(
                f"Invalid range '{preset}'. Supported values: {allowed}",
                code="INVALID_RANGE",
            )
        start = end - delta
        label = preset

    if start >= end:
        raise BadRequestError("'from' must be earlier than 'to'", code="INVALID_TIME_WINDOW")

    span = end - start
    if span <= timedelta(hours=1):
        bucket: BucketSize = "minute"
    elif span <= timedelta(hours=48):
        bucket = "hour"
    else:
        bucket = "day"
    return label, start, end, bucket


def _round_opt(value: float | None, digits: int = 2) -> float | None:
    return round(float(value), digits) if value is not None else None


def _pct(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    return round((numerator / denominator) * 100.0, 2)


async def get_monitor_metrics(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    monitor_id: UUID,
    range_preset: str | None = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
) -> MonitorMetricsRead:
    await get_monitor(db, workspace_id=workspace_id, monitor_id=monitor_id)
    label, start, end, _ = resolve_time_window(
        range_preset=range_preset, from_dt=from_dt, to_dt=to_dt
    )

    agg_stmt = select(
        func.count(CheckResult.id).label("total"),
        func.count(CheckResult.id)
        .filter(CheckResult.status == CheckStatus.HEALTHY.value)
        .label("healthy"),
        func.avg(CheckResult.response_time_ms).label("avg_ms"),
        func.min(CheckResult.response_time_ms).label("min_ms"),
        func.max(CheckResult.response_time_ms).label("max_ms"),
        func.percentile_cont(0.95).within_group(CheckResult.response_time_ms).label("p95_ms"),
    ).where(
        CheckResult.monitor_id == monitor_id,
        CheckResult.checked_at >= start,
        CheckResult.checked_at <= end,
    )
    row = (await db.execute(agg_stmt)).one()

    total = int(row.total or 0)
    healthy = int(row.healthy or 0)
    failed = total - healthy

    breakdown_stmt = (
        select(CheckResult.status, func.count(CheckResult.id))
        .where(
            CheckResult.monitor_id == monitor_id,
            CheckResult.checked_at >= start,
            CheckResult.checked_at <= end,
        )
        .group_by(CheckResult.status)
    )
    status_breakdown = {
        status_name: int(cnt) for status_name, cnt in (await db.execute(breakdown_stmt)).all()
    }

    return MonitorMetricsRead(
        monitor_id=monitor_id,
        range=label,
        from_at=start,
        to_at=end,
        total_checks=total,
        healthy_checks=healthy,
        failed_checks=failed,
        uptime_percentage=_pct(healthy, total),
        error_rate_percentage=_pct(failed, total),
        avg_response_time_ms=_round_opt(row.avg_ms),
        min_response_time_ms=_round_opt(row.min_ms),
        max_response_time_ms=_round_opt(row.max_ms),
        p95_response_time_ms=_round_opt(row.p95_ms),
        status_breakdown=status_breakdown,
    )


async def get_dashboard_summary(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    range_preset: str | None = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
) -> DashboardSummaryRead:
    label, start, end, _ = resolve_time_window(
        range_preset=range_preset, from_dt=from_dt, to_dt=to_dt
    )

    mon_stmt = select(
        func.count(Monitor.id).label("total"),
        func.count(Monitor.id).filter(Monitor.is_active.is_(True)).label("active"),
        func.count(Monitor.id).filter(Monitor.is_active.is_(False)).label("paused"),
        func.count(Monitor.id)
        .filter(
            and_(
                Monitor.is_active.is_(True),
                Monitor.last_status == CheckStatus.HEALTHY.value,
            )
        )
        .label("healthy"),
        func.count(Monitor.id)
        .filter(
            and_(
                Monitor.is_active.is_(True),
                Monitor.last_status.is_not(None),
                Monitor.last_status != CheckStatus.HEALTHY.value,
            )
        )
        .label("unhealthy"),
        func.count(Monitor.id)
        .filter(and_(Monitor.is_active.is_(True), Monitor.last_status.is_(None)))
        .label("pending"),
    ).where(Monitor.workspace_id == workspace_id)
    mon_row = (await db.execute(mon_stmt)).one()

    inc_stmt = select(
        func.count(Incident.id).filter(Incident.status == IncidentStatus.OPEN.value).label("open"),
        func.count(Incident.id)
        .filter(Incident.status == IncidentStatus.ACKNOWLEDGED.value)
        .label("acked"),
    ).where(Incident.workspace_id == workspace_id)
    inc_row = (await db.execute(inc_stmt)).one()

    check_stmt = (
        select(
            func.count(CheckResult.id).label("total"),
            func.sum(case((CheckResult.status == CheckStatus.HEALTHY.value, 1), else_=0)).label(
                "healthy"
            ),
        )
        .join(Monitor, Monitor.id == CheckResult.monitor_id)
        .where(
            Monitor.workspace_id == workspace_id,
            CheckResult.checked_at >= start,
            CheckResult.checked_at <= end,
        )
    )
    check_row = (await db.execute(check_stmt)).one()
    total_checks = int(check_row.total or 0)
    healthy_checks = int(check_row.healthy or 0)

    open_count = int(inc_row.open or 0)
    acked_count = int(inc_row.acked or 0)

    return DashboardSummaryRead(
        range=label,
        from_at=start,
        to_at=end,
        total_monitors=int(mon_row.total or 0),
        active_monitors=int(mon_row.active or 0),
        paused_monitors=int(mon_row.paused or 0),
        healthy_monitors=int(mon_row.healthy or 0),
        unhealthy_monitors=int(mon_row.unhealthy or 0),
        pending_monitors=int(mon_row.pending or 0),
        open_incidents=open_count,
        acknowledged_incidents=acked_count,
        active_incidents=open_count + acked_count,
        total_checks=total_checks,
        overall_uptime_percentage=_pct(healthy_checks, total_checks),
    )


async def get_uptime_trend(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    monitor_id: UUID | None = None,
    range_preset: str | None = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
) -> UptimeTrendRead:
    if monitor_id is not None:
        await get_monitor(db, workspace_id=workspace_id, monitor_id=monitor_id)

    label, start, end, bucket = resolve_time_window(
        range_preset=range_preset, from_dt=from_dt, to_dt=to_dt
    )
    bucket_expr = func.date_trunc(bucket, CheckResult.checked_at, "UTC").label("bucket_ts")
    conditions = [
        Monitor.workspace_id == workspace_id,
        CheckResult.checked_at >= start,
        CheckResult.checked_at <= end,
    ]
    if monitor_id is not None:
        conditions.append(CheckResult.monitor_id == monitor_id)

    stmt = (
        select(
            bucket_expr,
            func.count(CheckResult.id).label("total"),
            func.count(CheckResult.id)
            .filter(CheckResult.status == CheckStatus.HEALTHY.value)
            .label("healthy"),
        )
        .join(Monitor, Monitor.id == CheckResult.monitor_id)
        .where(*conditions)
        .group_by(bucket_expr)
        .order_by(bucket_expr.asc())
    )
    rows = (await db.execute(stmt)).all()
    points = [
        UptimeTrendPoint(
            timestamp=row.bucket_ts,
            total_checks=int(row.total),
            healthy_checks=int(row.healthy),
            failed_checks=int(row.total) - int(row.healthy),
            uptime_percentage=_pct(int(row.healthy), int(row.total)),
        )
        for row in rows
    ]
    return UptimeTrendRead(
        monitor_id=monitor_id,
        range=label,
        bucket=bucket,
        from_at=start,
        to_at=end,
        points=points,
    )


async def get_performance_trend(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    monitor_id: UUID | None = None,
    range_preset: str | None = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
) -> PerformanceTrendRead:
    if monitor_id is not None:
        await get_monitor(db, workspace_id=workspace_id, monitor_id=monitor_id)

    label, start, end, bucket = resolve_time_window(
        range_preset=range_preset, from_dt=from_dt, to_dt=to_dt
    )
    bucket_expr = func.date_trunc(bucket, CheckResult.checked_at, "UTC").label("bucket_ts")
    conditions = [
        Monitor.workspace_id == workspace_id,
        CheckResult.checked_at >= start,
        CheckResult.checked_at <= end,
    ]
    if monitor_id is not None:
        conditions.append(CheckResult.monitor_id == monitor_id)

    stmt = (
        select(
            bucket_expr,
            func.count(CheckResult.id).label("total"),
            func.count(CheckResult.id)
            .filter(CheckResult.status != CheckStatus.HEALTHY.value)
            .label("failed"),
            func.avg(CheckResult.response_time_ms).label("avg_ms"),
            func.percentile_cont(0.95).within_group(CheckResult.response_time_ms).label("p95_ms"),
        )
        .join(Monitor, Monitor.id == CheckResult.monitor_id)
        .where(*conditions)
        .group_by(bucket_expr)
        .order_by(bucket_expr.asc())
    )
    rows = (await db.execute(stmt)).all()
    points = [
        PerformanceTrendPoint(
            timestamp=row.bucket_ts,
            total_checks=int(row.total),
            failed_checks=int(row.failed),
            error_rate_percentage=_pct(int(row.failed), int(row.total)),
            avg_response_time_ms=_round_opt(row.avg_ms),
            p95_response_time_ms=_round_opt(row.p95_ms),
        )
        for row in rows
    ]
    return PerformanceTrendRead(
        monitor_id=monitor_id,
        range=label,
        bucket=bucket,
        from_at=start,
        to_at=end,
        points=points,
    )
