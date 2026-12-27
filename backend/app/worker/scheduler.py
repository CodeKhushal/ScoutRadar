import asyncio
import contextlib
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.monitors.models import Monitor
from app.worker.executor import execute_http_check
from app.worker.processor import persist_check_result, release_lease
from app.worker.ssrf import DNSResolver

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ClaimedMonitor:
    """Detached snapshot of a leased monitor carried across async HTTP I/O."""

    id: UUID
    workspace_id: UUID
    name: str
    target_url: str
    timeout_seconds: int
    expected_status_codes: list[int]


@dataclass(frozen=True)
class WorkerCycleStats:
    claimed: int
    processed: int
    errors: int


async def claim_due_monitors(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    worker_id: str,
    batch_size: int,
    lease_seconds: int,
    now: datetime | None = None,
) -> list[ClaimedMonitor]:
    """Claim due active monitors using FOR UPDATE SKIP LOCKED in a short transaction."""
    claim_time = now or datetime.now(tz=UTC)
    lease_until = claim_time + timedelta(seconds=lease_seconds)

    async with session_factory() as session:
        stmt = (
            select(Monitor)
            .where(
                Monitor.is_active.is_(True),
                Monitor.next_check_at <= claim_time,
                or_(Monitor.locked_until.is_(None), Monitor.locked_until < claim_time),
            )
            .order_by(Monitor.next_check_at.asc())
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        )
        monitors = list((await session.execute(stmt)).scalars().all())
        if not monitors:
            return []

        claimed: list[ClaimedMonitor] = []
        for monitor in monitors:
            monitor.locked_by = worker_id
            monitor.locked_until = lease_until
            claimed.append(
                ClaimedMonitor(
                    id=monitor.id,
                    workspace_id=monitor.workspace_id,
                    name=monitor.name,
                    target_url=monitor.target_url,
                    timeout_seconds=monitor.timeout_seconds,
                    expected_status_codes=list(monitor.expected_status_codes),
                )
            )
        await session.commit()
        return claimed


async def _process_one(
    session_factory: async_sessionmaker[AsyncSession],
    semaphore: asyncio.Semaphore,
    claimed: ClaimedMonitor,
    *,
    worker_id: str,
    allow_private_targets: bool,
    resolver: DNSResolver | None,
    transport: httpx.AsyncBaseTransport | None,
) -> bool:
    async with semaphore:
        try:
            result = await execute_http_check(
                target_url=claimed.target_url,
                timeout_seconds=claimed.timeout_seconds,
                expected_status_codes=claimed.expected_status_codes,
                allow_private_targets=allow_private_targets,
                resolver=resolver,
                transport=transport,
            )
            await persist_check_result(
                session_factory,
                monitor_id=claimed.id,
                worker_id=worker_id,
                result=result,
            )
            logger.info(
                "Executed monitor check",
                extra={
                    "worker_id": worker_id,
                    "monitor_id": str(claimed.id),
                    "workspace_id": str(claimed.workspace_id),
                    "status": result.status.value,
                    "http_status_code": result.http_status_code,
                    "response_time_ms": result.response_time_ms,
                },
            )
            return True
        except Exception:
            logger.exception(
                "Failed processing monitor check",
                extra={"worker_id": worker_id, "monitor_id": str(claimed.id)},
            )
            try:
                await release_lease(session_factory, monitor_id=claimed.id, worker_id=worker_id)
            except Exception:
                logger.exception(
                    "Failed releasing monitor lease after error",
                    extra={"worker_id": worker_id, "monitor_id": str(claimed.id)},
                )
            return False


async def run_once(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    worker_id: str,
    batch_size: int = 20,
    concurrency: int = 10,
    lease_seconds: int = 60,
    allow_private_targets: bool = False,
    resolver: DNSResolver | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    now: datetime | None = None,
) -> WorkerCycleStats:
    """Execute one polling cycle: claim due monitors, check concurrently, persist results."""
    claimed = await claim_due_monitors(
        session_factory,
        worker_id=worker_id,
        batch_size=batch_size,
        lease_seconds=lease_seconds,
        now=now,
    )
    if not claimed:
        return WorkerCycleStats(claimed=0, processed=0, errors=0)

    semaphore = asyncio.Semaphore(max(1, concurrency))
    outcomes = await asyncio.gather(
        *(
            _process_one(
                session_factory,
                semaphore,
                item,
                worker_id=worker_id,
                allow_private_targets=allow_private_targets,
                resolver=resolver,
                transport=transport,
            )
            for item in claimed
        )
    )
    processed = sum(1 for ok in outcomes if ok)
    return WorkerCycleStats(
        claimed=len(claimed),
        processed=processed,
        errors=len(claimed) - processed,
    )


async def run_worker_loop(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    stop_event: asyncio.Event,
    worker_id: str,
    poll_interval_seconds: int,
    batch_size: int,
    concurrency: int,
    lease_seconds: int,
    allow_private_targets: bool,
) -> None:
    """Continuously poll for due monitors until stop_event is set."""
    logger.info(
        "Monitoring worker started",
        extra={
            "worker_id": worker_id,
            "poll_interval_seconds": poll_interval_seconds,
            "batch_size": batch_size,
            "concurrency": concurrency,
            "lease_seconds": lease_seconds,
        },
    )
    while not stop_event.is_set():
        try:
            stats = await run_once(
                session_factory,
                worker_id=worker_id,
                batch_size=batch_size,
                concurrency=concurrency,
                lease_seconds=lease_seconds,
                allow_private_targets=allow_private_targets,
            )
            if stats.claimed > 0:
                logger.info(
                    "Worker cycle completed",
                    extra={
                        "worker_id": worker_id,
                        "claimed": stats.claimed,
                        "processed": stats.processed,
                        "errors": stats.errors,
                    },
                )
        except Exception:
            logger.exception("Worker polling cycle failed", extra={"worker_id": worker_id})

        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop_event.wait(), timeout=poll_interval_seconds)

    logger.info("Monitoring worker stopped cleanly", extra={"worker_id": worker_id})
