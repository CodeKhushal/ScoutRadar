from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.modules.notifications import service
from app.modules.notifications.schemas import NotificationRead
from app.modules.workspaces.dependencies import WorkspaceContext, require_workspace_context

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=PaginatedResponse[NotificationRead])
async def list_notifications(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    unread_only: bool = Query(default=False),
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[NotificationRead]:
    pagination = PaginationParams(page=page, page_size=page_size)
    items, total = await service.list_notifications(
        db,
        workspace_id=ctx.workspace_id,
        user_id=ctx.user.id,
        pagination=pagination,
        unread_only=unread_only,
    )
    return PaginatedResponse(
        items=[NotificationRead.model_validate(item) for item in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post("/{notification_id}/read", response_model=NotificationRead)
async def mark_read(
    notification_id: UUID,
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> NotificationRead:
    notification = await service.mark_notification_read(
        db,
        workspace_id=ctx.workspace_id,
        user_id=ctx.user.id,
        notification_id=notification_id,
    )
    return NotificationRead.model_validate(notification)
