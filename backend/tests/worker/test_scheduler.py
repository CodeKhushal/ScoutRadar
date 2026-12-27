import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import httpx
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.modules.auth.models import User
from app.modules.checks.models import CheckResult, CheckStatus
from app.modules.monitors.models import Monitor
from app.modules.workspaces.models import Workspace, WorkspaceMember, WorkspaceRole
from app.worker.scheduler import claim_due_monitors, run_once


def _resolver(mapping: dict[str, list[str]]):
    async def _resolve(hostname: str, _port: int) -> list[str]:
        return mapping[hostname]

    return _resolve


async def _create_committed_fixture(
    factory: async_sessionmaker[AsyncSession],
    *,
    email: str,
    slug: str,
    monitors: list[Monitor],
) -> tuple[User, Workspace]:
    async with factory() as session:
        user = User(name="Worker Tester", email=email, password_hash="hashed")
        session.add(user)
        await session.flush()

        ws = Workspace(name="Worker WS", slug=slug, owner_id=user.id)
        session.add(ws)
        await session.flush()

        session.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role=WorkspaceRole.OWNER))
        for m in monitors:
            m.workspace_id = ws.id
            session.add(m)
        await session.commit()
        return user, ws


async def _cleanup(factory: async_sessionmaker[AsyncSession], ws_id, user_id) -> None:
    async with factory() as session:
        await session.execute(delete(Workspace).where(Workspace.id == ws_id))
        await session.execute(delete(User).where(User.id == user_id))
        await session.commit()


async def test_concurrent_workers_do_not_double_claim_same_monitor(
    test_engine: AsyncEngine,
) -> None:
    factory = async_sessionmaker(test_engine, expire_on_commit=False)
    past = datetime.now(tz=UTC) - timedelta(minutes=5)
    due_monitor = Monitor(
        name="Single Target",
        target_url="https://api.example.com/health",
        is_active=True,
        next_check_at=past,
    )
    paused_monitor = Monitor(
        name="Paused Target",
        target_url="https://paused.example.com/health",
        is_active=False,
        next_check_at=past,
    )
    user, ws = await _create_committed_fixture(
        factory,
        email="claim-race@example.com",
        slug="claim-race-ws",
        monitors=[due_monitor, paused_monitor],
    )
    try:
        res1, res2 = await asyncio.gather(
            claim_due_monitors(factory, worker_id="w1", batch_size=10, lease_seconds=60),
            claim_due_monitors(factory, worker_id="w2", batch_size=10, lease_seconds=60),
        )
        all_claimed = res1 + res2
        assert len(all_claimed) == 1
        assert all_claimed[0].id == due_monitor.id

        # Expired lease becomes reclaimable by another worker.
        expired_time = datetime.now(tz=UTC) + timedelta(minutes=2)
        reclaimed = await claim_due_monitors(
            factory,
            worker_id="w3",
            batch_size=10,
            lease_seconds=60,
            now=expired_time,
        )
        assert len(reclaimed) == 1
        assert reclaimed[0].id == due_monitor.id
    finally:
        await _cleanup(factory, ws.id, user.id)


async def test_run_once_persists_results_advances_schedule_and_isolates_errors(
    test_engine: AsyncEngine,
) -> None:
    factory = async_sessionmaker(test_engine, expire_on_commit=False)
    old_due = datetime.now(tz=UTC) - timedelta(hours=2)
    m_ok = Monitor(
        name="Healthy API",
        target_url="https://ok.example.com/health",
        check_interval_seconds=60,
        next_check_at=old_due,
    )
    m_fail = Monitor(
        name="Failing API",
        target_url="https://fail.example.com/health",
        check_interval_seconds=60,
        next_check_at=old_due,
    )
    user, ws = await _create_committed_fixture(
        factory,
        email="run-once@example.com",
        slug="run-once-ws",
        monitors=[m_ok, m_fail],
    )
    try:

        def handler(request: httpx.Request) -> httpx.Response:
            if request.headers.get("host") == "fail.example.com":
                return httpx.Response(503)
            return httpx.Response(200)

        before = datetime.now(tz=UTC)
        stats = await run_once(
            factory,
            worker_id="worker-test",
            resolver=_resolver(
                {"ok.example.com": ["93.184.216.34"], "fail.example.com": ["93.184.216.35"]}
            ),
            transport=httpx.MockTransport(handler),
        )
        assert stats.claimed == 2
        assert stats.processed == 2
        assert stats.errors == 0

        async with factory() as session:
            refreshed_ok = await session.get(Monitor, m_ok.id)
            refreshed_fail = await session.get(Monitor, m_fail.id)
            assert refreshed_ok is not None and refreshed_fail is not None

            assert refreshed_ok.last_status == CheckStatus.HEALTHY.value
            assert refreshed_ok.consecutive_successes == 1
            assert refreshed_ok.consecutive_failures == 0
            assert refreshed_ok.locked_by is None
            assert refreshed_ok.locked_until is None
            # Scheduled relative to checked_at, NOT old_due (no catch-up storm).
            assert refreshed_ok.next_check_at >= before + timedelta(seconds=55)

            assert refreshed_fail.last_status == CheckStatus.UNHEALTHY.value
            assert refreshed_fail.consecutive_failures == 1
            assert refreshed_fail.consecutive_successes == 0

            checks = (
                (
                    await session.execute(
                        select(CheckResult).where(CheckResult.monitor_id.in_([m_ok.id, m_fail.id]))
                    )
                )
                .scalars()
                .all()
            )
            assert len(checks) == 2

        # Verify an unexpected crash inside persist/execute releases lease cleanly
        # without stopping the cycle.
        async with factory() as session:
            refreshed_ok = await session.get(Monitor, m_ok.id)
            assert refreshed_ok is not None
            refreshed_ok.next_check_at = old_due
            await session.commit()

        with patch(
            "app.worker.scheduler.execute_http_check",
            side_effect=RuntimeError("unexpected boom"),
        ):
            err_stats = await run_once(factory, worker_id="worker-boom")

        assert err_stats.claimed == 1
        assert err_stats.processed == 0
        assert err_stats.errors == 1

        async with factory() as session:
            after_boom = await session.get(Monitor, m_ok.id)
            assert after_boom is not None
            assert after_boom.locked_by is None
            assert after_boom.locked_until is None
    finally:
        await _cleanup(factory, ws.id, user.id)
