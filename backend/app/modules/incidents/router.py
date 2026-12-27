from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.modules.incidents import service
from app.modules.incidents.schemas import (
    IncidentDetailRead,
    IncidentEventRead,
    IncidentRead,
)
from app.modules.workspaces.dependencies import WorkspaceContext, require_workspace_context

router = APIRouter(prefix="/incidents", tags=["incidents"])


def _to_detail(incident) -> IncidentDetailRead:
    base = IncidentRead.model_validate(incident).model_dump()
    events = [IncidentEventRead.from_orm_event(ev) for ev in incident.events]
    return IncidentDetailRead(**base, events=events)


@router.get("", response_model=PaginatedResponse[IncidentRead])
async def list_incidents(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    monitor_id: UUID | None = Query(default=None),
    from_dt: datetime | None = Query(default=None, alias="from"),
    to_dt: datetime | None = Query(default=None, alias="to"),
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[IncidentRead]:
    pagination = PaginationParams(page=page, page_size=page_size)
    items, total = await service.list_incidents(
        db,
        workspace_id=ctx.workspace_id,
        pagination=pagination,
        status=status,
        severity=severity,
        monitor_id=monitor_id,
        from_dt=from_dt,
        to_dt=to_dt,
    )
    return PaginatedResponse(
        items=[IncidentRead.model_validate(item) for item in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.get("/{incident_id}", response_model=IncidentDetailRead)
async def get_incident(
    incident_id: UUID,
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> IncidentDetailRead:
    incident = await service.get_incident_detail(
        db, workspace_id=ctx.workspace_id, incident_id=incident_id
    )
    return _to_detail(incident)


@router.post("/{incident_id}/acknowledge", response_model=IncidentDetailRead)
async def acknowledge_incident(
    incident_id: UUID,
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> IncidentDetailRead:
    incident = await service.acknowledge_incident(
        db,
        workspace_id=ctx.workspace_id,
        incident_id=incident_id,
        user_id=ctx.user.id,
    )
    return _to_detail(incident)


@router.post("/{incident_id}/resolve", response_model=IncidentDetailRead)
async def resolve_incident(
    incident_id: UUID,
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> IncidentDetailRead:
    incident = await service.resolve_incident(
        db,
        workspace_id=ctx.workspace_id,
        incident_id=incident_id,
        user_id=ctx.user.id,
    )
    return _to_detail(incident)
