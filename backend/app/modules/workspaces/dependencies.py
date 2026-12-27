from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.workspaces.models import WorkspaceMember, WorkspaceRole


@dataclass(frozen=True)
class WorkspaceContext:
    workspace_id: UUID
    user: User
    role: WorkspaceRole


async def require_workspace_context(
    x_workspace_id: str | None = Header(default=None, alias="X-Workspace-ID"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceContext:
    """Validate required X-Workspace-ID header and verify caller membership."""
    if not x_workspace_id:
        raise BadRequestError(
            "X-Workspace-ID header is required",
            code="INVALID_WORKSPACE_HEADER",
        )
    try:
        workspace_id = UUID(x_workspace_id)
    except ValueError as exc:
        raise BadRequestError(
            "X-Workspace-ID header must be a valid UUID",
            code="INVALID_WORKSPACE_HEADER",
        ) from exc

    stmt = select(WorkspaceMember).where(
        WorkspaceMember.workspace_id == workspace_id,
        WorkspaceMember.user_id == current_user.id,
    )
    membership = (await db.execute(stmt)).scalar_one_or_none()
    if membership is None:
        # Return 404 (not 403) so callers cannot enumerate existing workspace IDs.
        raise NotFoundError("Workspace not found", code="WORKSPACE_NOT_FOUND")

    return WorkspaceContext(
        workspace_id=workspace_id,
        user=current_user,
        role=WorkspaceRole(membership.role),
    )


def require_roles(*allowed_roles: WorkspaceRole):
    async def _check(
        ctx: WorkspaceContext = Depends(require_workspace_context),
    ) -> WorkspaceContext:
        if ctx.role not in allowed_roles:
            raise ForbiddenError("Insufficient workspace permissions")
        return ctx

    return _check
