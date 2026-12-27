from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.modules.checks import service
from app.modules.checks.schemas import CheckResultRead, MonitorStatusRead
from app.modules.workspaces.dependencies import WorkspaceContext, require_workspace_context

router = APIRouter(prefix="/monitors", tags=["checks"])


@router.get("/{monitor_id}/checks", response_model=PaginatedResponse[CheckResultRead])
async def list_checks(
    monitor_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: str | None = Query(default=None),
    from_dt: datetime | None = Query(default=None, alias="from"),
    to_dt: datetime | None = Query(default=None, alias="to"),
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[CheckResultRead]:
    pagination = PaginationParams(page=page, page_size=page_size)
    items, total = await service.list_monitor_checks(
        db,
        workspace_id=ctx.workspace_id,
        monitor_id=monitor_id,
        pagination=pagination,
        status=status,
        from_dt=from_dt,
        to_dt=to_dt,
    )
    return PaginatedResponse(
        items=[CheckResultRead.model_validate(item) for item in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.get("/{monitor_id}/status", response_model=MonitorStatusRead)
async def get_status(
    monitor_id: UUID,
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> MonitorStatusRead:
    return await service.get_monitor_status(
        db, workspace_id=ctx.workspace_id, monitor_id=monitor_id
    )
