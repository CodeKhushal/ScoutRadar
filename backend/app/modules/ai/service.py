import logging
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundError
from app.modules.ai.chunking import chunk_text
from app.modules.ai.context_builder import build_incident_evidence_bundle
from app.modules.ai.models import (
    AIInvestigation,
    AIInvestigationEvidence,
    InvestigationStatus,
    Runbook,
    RunbookChunk,
)
from app.modules.ai.prompts import SYSTEM_PROMPT, parse_investigation_response
from app.modules.ai.providers.base import (
    AIProviderError,
    EmbeddingProvider,
    LLMProvider,
    LLMRequest,
)
from app.modules.ai.providers.registry import get_embedding_provider, get_llm_provider
from app.modules.ai.retriever import retrieve_relevant_chunks
from app.modules.ai.schemas import InvestigationRequest, RunbookCreate, RunbookUpdate
from app.modules.analytics.service import get_monitor_metrics
from app.modules.checks.models import CheckResult
from app.modules.incidents.service import get_incident_detail
from app.modules.monitors.models import Monitor

logger = logging.getLogger(__name__)


async def _rebuild_chunks(
    db: AsyncSession,
    *,
    runbook: Runbook,
    embedding_provider: EmbeddingProvider,
) -> int:
    await db.execute(delete(RunbookChunk).where(RunbookChunk.runbook_id == runbook.id))
    parts = chunk_text(runbook.content)
    if not parts:
        return 0
    vectors = await embedding_provider.embed(parts)
    for idx, (part, vector) in enumerate(zip(parts, vectors, strict=True)):
        db.add(
            RunbookChunk(
                runbook_id=runbook.id,
                workspace_id=runbook.workspace_id,
                chunk_index=idx,
                content=part,
                embedding=vector,
                embedding_provider=embedding_provider.name,
                embedding_model=embedding_provider.model,
            )
        )
    return len(parts)


async def create_runbook(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    user_id: UUID,
    payload: RunbookCreate,
    embedding_provider: EmbeddingProvider | None = None,
) -> tuple[Runbook, int]:
    emb = embedding_provider or get_embedding_provider()
    runbook = Runbook(
        workspace_id=workspace_id,
        title=payload.title,
        content=payload.content,
        tags=payload.tags,
        created_by=user_id,
    )
    db.add(runbook)
    await db.flush()
    chunk_count = await _rebuild_chunks(db, runbook=runbook, embedding_provider=emb)
    await db.commit()
    await db.refresh(runbook)
    return runbook, chunk_count


async def list_runbooks(
    db: AsyncSession,
    *,
    workspace_id: UUID,
) -> list[tuple[Runbook, int]]:
    chunk_count_sq = (
        select(RunbookChunk.runbook_id, func.count(RunbookChunk.id).label("cnt"))
        .where(RunbookChunk.workspace_id == workspace_id)
        .group_by(RunbookChunk.runbook_id)
        .subquery()
    )
    stmt = (
        select(Runbook, func.coalesce(chunk_count_sq.c.cnt, 0))
        .outerjoin(chunk_count_sq, chunk_count_sq.c.runbook_id == Runbook.id)
        .where(Runbook.workspace_id == workspace_id)
        .order_by(Runbook.updated_at.desc())
    )
    return [(row[0], int(row[1])) for row in (await db.execute(stmt)).all()]


async def get_runbook(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    runbook_id: UUID,
) -> tuple[Runbook, int]:
    stmt = select(Runbook).where(
        Runbook.id == runbook_id,
        Runbook.workspace_id == workspace_id,
    )
    runbook = (await db.execute(stmt)).scalar_one_or_none()
    if runbook is None:
        raise NotFoundError("Runbook not found", code="RUNBOOK_NOT_FOUND")

    count_stmt = select(func.count(RunbookChunk.id)).where(RunbookChunk.runbook_id == runbook.id)
    count = int((await db.execute(count_stmt)).scalar_one())
    return runbook, count


async def update_runbook(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    runbook_id: UUID,
    payload: RunbookUpdate,
    embedding_provider: EmbeddingProvider | None = None,
) -> tuple[Runbook, int]:
    runbook, count = await get_runbook(db, workspace_id=workspace_id, runbook_id=runbook_id)
    content_changed = payload.content is not None and payload.content != runbook.content

    if payload.title is not None:
        runbook.title = payload.title
    if payload.content is not None:
        runbook.content = payload.content
    if payload.tags is not None:
        runbook.tags = payload.tags

    if content_changed:
        emb = embedding_provider or get_embedding_provider()
        count = await _rebuild_chunks(db, runbook=runbook, embedding_provider=emb)

    await db.commit()
    await db.refresh(runbook)
    return runbook, count


async def delete_runbook(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    runbook_id: UUID,
) -> None:
    runbook, _ = await get_runbook(db, workspace_id=workspace_id, runbook_id=runbook_id)
    await db.delete(runbook)
    await db.commit()


async def run_incident_investigation(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    incident_id: UUID,
    user_id: UUID,
    payload: InvestigationRequest,
    llm_provider: LLMProvider | None = None,
    embedding_provider: EmbeddingProvider | None = None,
) -> AIInvestigation:
    incident = await get_incident_detail(db, workspace_id=workspace_id, incident_id=incident_id)
    monitor = await db.get(Monitor, incident.monitor_id)
    if monitor is None:
        raise NotFoundError("Monitor not found", code="MONITOR_NOT_FOUND")

    checks_stmt = (
        select(CheckResult)
        .where(CheckResult.monitor_id == monitor.id)
        .order_by(CheckResult.checked_at.desc())
        .limit(15)
    )
    recent_checks = list((await db.execute(checks_stmt)).scalars().all())
    metrics = await get_monitor_metrics(
        db,
        workspace_id=workspace_id,
        monitor_id=monitor.id,
        range_preset="24h",
    )

    emb = embedding_provider or get_embedding_provider()
    query_parts = [
        monitor.name,
        incident.title,
        incident.last_error_type or "",
        incident.last_error_message or "",
        payload.question or "",
    ]
    runbook_chunks = await retrieve_relevant_chunks(
        db,
        workspace_id=workspace_id,
        query=" ".join(query_parts),
        embedding_provider=emb,
        top_k=payload.top_k,
    )

    bundle = build_incident_evidence_bundle(
        incident=incident,
        monitor=monitor,
        recent_checks=recent_checks,
        metrics=metrics,
        runbook_chunks=runbook_chunks,
        question=payload.question,
    )

    provider = llm_provider or get_llm_provider(payload.provider)
    requested_model = payload.model or provider.default_model

    investigation = AIInvestigation(
        workspace_id=workspace_id,
        incident_id=incident.id,
        provider=provider.name,
        model=requested_model,
        prompt_question=payload.question,
        status=InvestigationStatus.COMPLETED.value,
        created_by=user_id,
    )

    try:
        response = await provider.generate(
            LLMRequest(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=bundle.context_text,
                model=requested_model,
            )
        )
        parsed = parse_investigation_response(
            response.content,
            valid_refs=bundle.valid_refs,
        )
        investigation.provider = response.provider
        investigation.model = response.model
        investigation.summary = parsed.summary
        investigation.confirmed_observations = parsed.confirmed_observations
        investigation.hypotheses = parsed.hypotheses
        investigation.suggested_steps = parsed.suggested_steps
        investigation.missing_information = parsed.missing_information
        investigation.cited_evidence_refs = parsed.cited_evidence_refs
        investigation.raw_response = response.content[:10000]
    except AIProviderError as exc:
        logger.warning(
            "AI investigation provider failed",
            extra={
                "incident_id": str(incident.id),
                "provider": exc.provider,
                "error": str(exc),
            },
        )
        investigation.status = InvestigationStatus.FAILED.value
        investigation.summary = ""
        investigation.error_message = str(exc)[:1000]

    db.add(investigation)
    await db.flush()

    for ev in bundle.evidence_items:
        db.add(
            AIInvestigationEvidence(
                investigation_id=investigation.id,
                ref_id=ev.ref_id,
                evidence_type=ev.evidence_type.value,
                source_id=ev.source_id,
                title=ev.title,
                excerpt=ev.excerpt,
                relevance_score=ev.relevance_score,
            )
        )

    await db.commit()
    return await get_investigation(db, workspace_id=workspace_id, investigation_id=investigation.id)


async def get_investigation(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    investigation_id: UUID,
) -> AIInvestigation:
    stmt = (
        select(AIInvestigation)
        .options(selectinload(AIInvestigation.evidence))
        .execution_options(populate_existing=True)
        .where(
            AIInvestigation.id == investigation_id,
            AIInvestigation.workspace_id == workspace_id,
        )
    )
    inv = (await db.execute(stmt)).scalar_one_or_none()
    if inv is None:
        raise NotFoundError("Investigation not found", code="INVESTIGATION_NOT_FOUND")
    return inv


async def list_incident_investigations(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    incident_id: UUID,
) -> list[AIInvestigation]:
    # Verify incident belongs to workspace first.
    await get_incident_detail(db, workspace_id=workspace_id, incident_id=incident_id)
    stmt = (
        select(AIInvestigation)
        .options(selectinload(AIInvestigation.evidence))
        .where(
            AIInvestigation.incident_id == incident_id,
            AIInvestigation.workspace_id == workspace_id,
        )
        .order_by(AIInvestigation.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())
