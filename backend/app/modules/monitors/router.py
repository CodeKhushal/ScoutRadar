from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.modules.monitors import service
from app.modules.monitors.schemas import MonitorCreate, MonitorRead, MonitorUpdate
from app.modules.workspaces.dependencies import (
    WorkspaceContext,
    require_roles,
    require_workspace_context,
)
from app.modules.workspaces.models import WorkspaceRole

router = APIRouter(prefix="/monitors", tags=["monitors"])


@router.post("", response_model=MonitorRead, status_code=status.HTTP_201_CREATED)
async def create_monitor(
    payload: MonitorCreate,
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> MonitorRead:
    monitor = await service.create_monitor(db, workspace_id=ctx.workspace_id, payload=payload)
    return MonitorRead.model_validate(monitor)


@router.get("", response_model=PaginatedResponse[MonitorRead])
async def list_monitors(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    is_active: bool | None = Query(default=None),
    last_status: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=200),
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[MonitorRead]:
    pagination = PaginationParams(page=page, page_size=page_size)
    items, total = await service.list_monitors(
        db,
        workspace_id=ctx.workspace_id,
        pagination=pagination,
        is_active=is_active,
        last_status=last_status,
        search=search,
    )
    return PaginatedResponse(
        items=[MonitorRead.model_validate(m) for m in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.get("/{monitor_id}", response_model=MonitorRead)
async def get_monitor(
    monitor_id: UUID,
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> MonitorRead:
    monitor = await service.get_monitor(db, workspace_id=ctx.workspace_id, monitor_id=monitor_id)
    return MonitorRead.model_validate(monitor)


@router.patch("/{monitor_id}", response_model=MonitorRead)
async def update_monitor(
    monitor_id: UUID,
    payload: MonitorUpdate,
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> MonitorRead:
    monitor = await service.update_monitor(
        db, workspace_id=ctx.workspace_id, monitor_id=monitor_id, payload=payload
    )
    return MonitorRead.model_validate(monitor)


@router.delete("/{monitor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_monitor(
    monitor_id: UUID,
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await service.delete_monitor(db, workspace_id=ctx.workspace_id, monitor_id=monitor_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{monitor_id}/pause", response_model=MonitorRead)
async def pause_monitor(
    monitor_id: UUID,
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> MonitorRead:
    monitor = await service.pause_monitor(db, workspace_id=ctx.workspace_id, monitor_id=monitor_id)
    return MonitorRead.model_validate(monitor)


@router.post("/{monitor_id}/resume", response_model=MonitorRead)
async def resume_monitor(
    monitor_id: UUID,
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> MonitorRead:
    monitor = await service.resume_monitor(db, workspace_id=ctx.workspace_id, monitor_id=monitor_id)
    return MonitorRead.model_validate(monitor)
