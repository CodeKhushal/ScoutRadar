import logging
from datetime import timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.checks.models import CheckResult, CheckStatus
from app.modules.incidents.service import evaluate_incident_for_check
from app.modules.monitors.models import Monitor
from app.worker.executor import CheckExecutionResult

logger = logging.getLogger(__name__)


async def release_lease(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    monitor_id: UUID,
    worker_id: str,
) -> None:
    """Best-effort lease release when execution fails unexpectedly before persistence."""
    async with session_factory() as session:
        stmt = select(Monitor).where(Monitor.id == monitor_id).with_for_update()
        monitor = (await session.execute(stmt)).scalar_one_or_none()
        if monitor is not None and monitor.locked_by == worker_id:
            monitor.locked_by = None
            monitor.locked_until = None
            await session.commit()


async def persist_check_result(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    monitor_id: UUID,
    worker_id: str,
    result: CheckExecutionResult,
) -> CheckResult | None:
    """Persist a check result, advance schedule, and release lease in one short transaction.

    Phase 4 attaches incident lifecycle evaluation inside this same transaction
    so check persistence and incident state transitions remain atomic.
    """
    async with session_factory() as session:
        stmt = select(Monitor).where(Monitor.id == monitor_id).with_for_update()
        monitor = (await session.execute(stmt)).scalar_one_or_none()
        if monitor is None:
            logger.info("Monitor deleted while check in-flight", extra={"monitor_id": monitor_id})
            return None

        if monitor.locked_by != worker_id:
            logger.warning(
                "Skipped persisting check result because lease ownership changed",
                extra={
                    "monitor_id": monitor_id,
                    "expected_worker": worker_id,
                    "actual_worker": monitor.locked_by,
                },
            )
            return None

        if not monitor.is_active:
            monitor.locked_by = None
            monitor.locked_until = None
            await session.commit()
            logger.info(
                "Monitor paused while check in-flight; lease released",
                extra={"monitor_id": monitor_id},
            )
            return None

        check = CheckResult(
            monitor_id=monitor.id,
            status=result.status.value,
            http_status_code=result.http_status_code,
            response_time_ms=result.response_time_ms,
            error_type=result.error_type,
            error_message=result.error_message,
            checked_at=result.checked_at,
        )
        session.add(check)

        if result.status == CheckStatus.HEALTHY:
            monitor.consecutive_successes += 1
            monitor.consecutive_failures = 0
        else:
            monitor.consecutive_failures += 1
            monitor.consecutive_successes = 0

        monitor.last_status = result.status.value
        monitor.last_checked_at = result.checked_at
        # Advance from checked_at (not prior next_check_at) to avoid catch-up bursts.
        monitor.next_check_at = result.checked_at + timedelta(
            seconds=monitor.check_interval_seconds
        )
        monitor.locked_by = None
        monitor.locked_until = None

        await session.flush()
        await evaluate_incident_for_check(session, monitor=monitor, check=check)

        await session.commit()
        await session.refresh(check)
        return check
