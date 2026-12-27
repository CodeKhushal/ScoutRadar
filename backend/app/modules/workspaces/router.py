from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.workspaces import service
from app.modules.workspaces.models import WorkspaceRole
from app.modules.workspaces.schemas import WorkspaceCreate, WorkspaceRead, WorkspaceUpdate

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


def _to_read(workspace, role: str) -> WorkspaceRead:
    data = WorkspaceRead.model_validate(workspace)
    return data.model_copy(update={"role": role})


@router.post("", response_model=WorkspaceRead, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    payload: WorkspaceCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceRead:
    workspace = await service.create_workspace_with_owner(
        db, owner=current_user, name=payload.name, slug=payload.slug
    )
    return _to_read(workspace, WorkspaceRole.OWNER.value)


@router.get("", response_model=list[WorkspaceRead])
async def list_workspaces(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[WorkspaceRead]:
    rows = await service.list_user_workspaces(db, current_user.id)
    return [_to_read(ws, role) for ws, role in rows]


@router.get("/{workspace_id}", response_model=WorkspaceRead)
async def get_workspace(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceRead:
    workspace, role = await service.get_workspace_for_member(
        db, workspace_id=workspace_id, user_id=current_user.id
    )
    return _to_read(workspace, role)


@router.patch("/{workspace_id}", response_model=WorkspaceRead)
async def update_workspace(
    workspace_id: UUID,
    payload: WorkspaceUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceRead:
    workspace, role = await service.update_workspace(
        db, workspace_id=workspace_id, user_id=current_user.id, payload=payload
    )
    return _to_read(workspace, role)
