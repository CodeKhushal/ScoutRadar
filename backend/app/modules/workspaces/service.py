import re
import secrets
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.modules.auth.models import User
from app.modules.workspaces.models import Workspace, WorkspaceMember, WorkspaceRole
from app.modules.workspaces.schemas import WorkspaceUpdate


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:110] or "workspace"


async def _ensure_unique_slug(db: AsyncSession, desired: str, *, allow_suffix: bool) -> str:
    existing = await db.execute(select(Workspace.id).where(Workspace.slug == desired))
    if existing.scalar_one_or_none() is None:
        return desired
    if not allow_suffix:
        raise ConflictError("Workspace slug is already taken", code="SLUG_EXISTS")
    return f"{desired[:110]}-{secrets.token_hex(3)}"


async def create_workspace_with_owner(
    db: AsyncSession,
    *,
    owner: User,
    name: str,
    slug: str | None = None,
    commit: bool = True,
) -> Workspace:
    if slug is not None:
        final_slug = await _ensure_unique_slug(db, slug, allow_suffix=False)
    else:
        final_slug = await _ensure_unique_slug(db, slugify(name), allow_suffix=True)

    workspace = Workspace(name=name, slug=final_slug, owner_id=owner.id)
    db.add(workspace)
    try:
        await db.flush()
    except IntegrityError as exc:
        if commit:
            await db.rollback()
        raise ConflictError("Workspace slug is already taken", code="SLUG_EXISTS") from exc

    db.add(
        WorkspaceMember(
            workspace_id=workspace.id,
            user_id=owner.id,
            role=WorkspaceRole.OWNER.value,
        )
    )
    await db.flush()
    if commit:
        await db.commit()
        await db.refresh(workspace)
    return workspace


async def list_user_workspaces(db: AsyncSession, user_id: UUID) -> list[tuple[Workspace, str]]:
    stmt = (
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user_id)
        .order_by(Workspace.created_at.desc())
    )
    rows = (await db.execute(stmt)).all()
    return [(row[0], row[1]) for row in rows]


async def get_workspace_for_member(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    user_id: UUID,
) -> tuple[Workspace, str]:
    stmt = (
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(
            Workspace.id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
    )
    row = (await db.execute(stmt)).one_or_none()
    if row is None:
        raise NotFoundError("Workspace not found", code="WORKSPACE_NOT_FOUND")
    return row[0], row[1]


async def update_workspace(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    user_id: UUID,
    payload: WorkspaceUpdate,
) -> tuple[Workspace, str]:
    workspace, role = await get_workspace_for_member(db, workspace_id=workspace_id, user_id=user_id)
    if role not in (WorkspaceRole.OWNER.value, WorkspaceRole.ADMIN.value):
        raise ForbiddenError("Only workspace owners and admins can update the workspace")

    if payload.name is not None:
        workspace.name = payload.name
    if payload.slug is not None and payload.slug != workspace.slug:
        workspace.slug = await _ensure_unique_slug(db, payload.slug, allow_suffix=False)

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError("Workspace slug is already taken", code="SLUG_EXISTS") from exc
    await db.refresh(workspace)
    return workspace, role
