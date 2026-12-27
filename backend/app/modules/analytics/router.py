from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.modules.analytics import service
from app.modules.analytics.schemas import (
    DashboardSummaryRead,
    MonitorMetricsRead,
    PerformanceTrendRead,
    UptimeTrendRead,
)
from app.modules.workspaces.dependencies import WorkspaceContext, require_workspace_context

monitor_metrics_router = APIRouter(prefix="/monitors", tags=["analytics"])
dashboard_router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@monitor_metrics_router.get("/{monitor_id}/metrics", response_model=MonitorMetricsRead)
async def get_monitor_metrics(
    monitor_id: UUID,
    range_preset: str | None = Query(default=None, alias="range"),
    from_dt: datetime | None = Query(default=None, alias="from"),
    to_dt: datetime | None = Query(default=None, alias="to"),
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> MonitorMetricsRead:
    return await service.get_monitor_metrics(
        db,
        workspace_id=ctx.workspace_id,
        monitor_id=monitor_id,
        range_preset=range_preset,
        from_dt=from_dt,
        to_dt=to_dt,
    )


@dashboard_router.get("/summary", response_model=DashboardSummaryRead)
async def get_summary(
    range_preset: str | None = Query(default=None, alias="range"),
    from_dt: datetime | None = Query(default=None, alias="from"),
    to_dt: datetime | None = Query(default=None, alias="to"),
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> DashboardSummaryRead:
    return await service.get_dashboard_summary(
        db,
        workspace_id=ctx.workspace_id,
        range_preset=range_preset,
        from_dt=from_dt,
        to_dt=to_dt,
    )


@dashboard_router.get("/uptime", response_model=UptimeTrendRead)
async def get_uptime(
    monitor_id: UUID | None = Query(default=None),
    range_preset: str | None = Query(default=None, alias="range"),
    from_dt: datetime | None = Query(default=None, alias="from"),
    to_dt: datetime | None = Query(default=None, alias="to"),
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> UptimeTrendRead:
    return await service.get_uptime_trend(
        db,
        workspace_id=ctx.workspace_id,
        monitor_id=monitor_id,
        range_preset=range_preset,
        from_dt=from_dt,
        to_dt=to_dt,
    )


@dashboard_router.get("/performance", response_model=PerformanceTrendRead)
async def get_performance(
    monitor_id: UUID | None = Query(default=None),
    range_preset: str | None = Query(default=None, alias="range"),
    from_dt: datetime | None = Query(default=None, alias="from"),
    to_dt: datetime | None = Query(default=None, alias="to"),
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> PerformanceTrendRead:
    return await service.get_performance_trend(
        db,
        workspace_id=ctx.workspace_id,
        monitor_id=monitor_id,
        range_preset=range_preset,
        from_dt=from_dt,
        to_dt=to_dt,
    )
