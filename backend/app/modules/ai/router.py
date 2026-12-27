from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_db
from app.modules.ai import service
from app.modules.ai.providers.registry import list_llm_providers
from app.modules.ai.schemas import (
    InvestigationRead,
    InvestigationRequest,
    ProviderInfoRead,
    ProvidersResponse,
    RunbookCreate,
    RunbookRead,
    RunbookUpdate,
)
from app.modules.workspaces.dependencies import (
    WorkspaceContext,
    require_roles,
    require_workspace_context,
)
from app.modules.workspaces.models import WorkspaceRole

ai_router = APIRouter(prefix="/ai", tags=["ai"])
runbooks_router = APIRouter(prefix="/runbooks", tags=["runbooks"])
investigations_router = APIRouter(prefix="/incidents", tags=["ai"])


def _runbook_to_read(runbook, chunk_count: int) -> RunbookRead:
    data = RunbookRead.model_validate(runbook)
    return data.model_copy(update={"chunk_count": chunk_count})


@ai_router.get("/providers", response_model=ProvidersResponse)
async def get_providers(
    _ctx: WorkspaceContext = Depends(require_workspace_context),
) -> ProvidersResponse:
    settings = get_settings()
    infos = list_llm_providers(settings)
    return ProvidersResponse(
        default_provider=settings.ai_default_provider.lower(),
        embedding_provider=settings.ai_embedding_provider.lower(),
        providers=[
            ProviderInfoRead(
                name=info.name,
                label=info.label,
                default_model=info.default_model,
                configured=info.configured,
                supports_embeddings=info.supports_embeddings,
                is_default=info.is_default,
            )
            for info in infos
        ],
    )


@runbooks_router.post("", response_model=RunbookRead, status_code=status.HTTP_201_CREATED)
async def create_runbook(
    payload: RunbookCreate,
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> RunbookRead:
    runbook, count = await service.create_runbook(
        db, workspace_id=ctx.workspace_id, user_id=ctx.user.id, payload=payload
    )
    return _runbook_to_read(runbook, count)


@runbooks_router.get("", response_model=list[RunbookRead])
async def list_runbooks(
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> list[RunbookRead]:
    rows = await service.list_runbooks(db, workspace_id=ctx.workspace_id)
    return [_runbook_to_read(rb, count) for rb, count in rows]


@runbooks_router.get("/{runbook_id}", response_model=RunbookRead)
async def get_runbook(
    runbook_id: UUID,
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> RunbookRead:
    runbook, count = await service.get_runbook(
        db, workspace_id=ctx.workspace_id, runbook_id=runbook_id
    )
    return _runbook_to_read(runbook, count)


@runbooks_router.patch("/{runbook_id}", response_model=RunbookRead)
async def update_runbook(
    runbook_id: UUID,
    payload: RunbookUpdate,
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> RunbookRead:
    runbook, count = await service.update_runbook(
        db, workspace_id=ctx.workspace_id, runbook_id=runbook_id, payload=payload
    )
    return _runbook_to_read(runbook, count)


@runbooks_router.delete("/{runbook_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_runbook(
    runbook_id: UUID,
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await service.delete_runbook(db, workspace_id=ctx.workspace_id, runbook_id=runbook_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@investigations_router.post(
    "/{incident_id}/investigations",
    response_model=InvestigationRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_investigation(
    incident_id: UUID,
    payload: InvestigationRequest,
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> InvestigationRead:
    inv = await service.run_incident_investigation(
        db,
        workspace_id=ctx.workspace_id,
        incident_id=incident_id,
        user_id=ctx.user.id,
        payload=payload,
    )
    return InvestigationRead.model_validate(inv)


@investigations_router.get(
    "/{incident_id}/investigations",
    response_model=list[InvestigationRead],
)
async def list_investigations(
    incident_id: UUID,
    ctx: WorkspaceContext = Depends(require_workspace_context),
    db: AsyncSession = Depends(get_db),
) -> list[InvestigationRead]:
    items = await service.list_incident_investigations(
        db, workspace_id=ctx.workspace_id, incident_id=incident_id
    )
    return [InvestigationRead.model_validate(item) for item in items]
