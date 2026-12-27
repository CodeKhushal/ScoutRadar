from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.chunking import cosine_similarity
from app.modules.ai.models import Runbook, RunbookChunk
from app.modules.ai.providers.base import EmbeddingProvider
from app.modules.ai.providers.mock import local_hash_embed


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: UUID
    runbook_id: UUID
    runbook_title: str
    content: str
    score: float


async def retrieve_relevant_chunks(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    query: str,
    embedding_provider: EmbeddingProvider,
    top_k: int = 4,
) -> list[RetrievedChunk]:
    """Retrieve top-K semantically relevant runbook chunks strictly scoped to workspace_id."""
    if top_k <= 0 or not query.strip():
        return []

    stmt = (
        select(RunbookChunk, Runbook.title)
        .join(Runbook, Runbook.id == RunbookChunk.runbook_id)
        .where(RunbookChunk.workspace_id == workspace_id)
    )
    rows = (await db.execute(stmt)).all()
    if not rows:
        return []

    query_vec = (await embedding_provider.embed([query]))[0]
    fallback_query_vec: list[float] | None = None
    scored: list[RetrievedChunk] = []

    for chunk, title in rows:
        chunk_vec = chunk.embedding or []
        if (
            chunk.embedding_provider == embedding_provider.name
            and chunk.embedding_model == embedding_provider.model
            and len(chunk_vec) == len(query_vec)
        ):
            score = cosine_similarity(query_vec, chunk_vec)
        else:
            # Safe fallback if user switched embedding providers after ingesting a runbook.
            if fallback_query_vec is None:
                fallback_query_vec = local_hash_embed(query)
            score = cosine_similarity(fallback_query_vec, local_hash_embed(chunk.content))

        scored.append(
            RetrievedChunk(
                chunk_id=chunk.id,
                runbook_id=chunk.runbook_id,
                runbook_title=title,
                content=chunk.content,
                score=round(score, 4),
            )
        )

    scored.sort(key=lambda item: item.score, reverse=True)
    return scored[:top_k]
