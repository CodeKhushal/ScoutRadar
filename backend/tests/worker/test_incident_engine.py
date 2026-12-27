from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.modules.auth.models import User
from app.modules.incidents.models import (
    Incident,
    IncidentEvent,
    IncidentEventType,
    IncidentStatus,
)
from app.modules.monitors.models import Monitor
from app.modules.notifications.models import Notification, NotificationEventType
from app.modules.workspaces.models import Workspace, WorkspaceMember, WorkspaceRole
from app.worker.scheduler import run_once


def _resolver(mapping: dict[str, list[str]]):
    async def _resolve(hostname: str, _port: int) -> list[str]:
        return mapping[hostname]

    return _resolve


async def test_incident_lifecycle_open_dedupe_ack_and_auto_resolve(
    test_engine: AsyncEngine,
) -> None:
    factory = async_sessionmaker(test_engine, expire_on_commit=False)
    past = datetime.now(tz=UTC) - timedelta(minutes=1)

    async with factory() as session:
        user = User(name="Alice", email="inc-life@example.com", password_hash="hashed")
        session.add(user)
        await session.flush()

        ws = Workspace(name="Lifecycle WS", slug="lifecycle-ws", owner_id=user.id)
        session.add(ws)
        await session.flush()

        session.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role=WorkspaceRole.OWNER))
        monitor = Monitor(
            workspace_id=ws.id,
            name="Billing API",
            target_url="https://billing.example.com/health",
            failure_threshold=3,
            recovery_threshold=2,
            next_check_at=past,
        )
        session.add(monitor)
        await session.commit()
        user_id, ws_id, monitor_id = user.id, ws.id, monitor.id

    async def _make_due() -> None:
        async with factory() as session:
            m = await session.get(Monitor, monitor_id)
            assert m is not None
            m.next_check_at = datetime.now(tz=UTC) - timedelta(seconds=1)
            await session.commit()

    resolver = _resolver({"billing.example.com": ["93.184.216.34"]})
    fail_transport = httpx.MockTransport(lambda _req: httpx.Response(500))
    ok_transport = httpx.MockTransport(lambda _req: httpx.Response(200))

    try:
        # 2 consecutive failures -> below threshold (3), NO incident yet.
        for _ in range(2):
            await run_once(factory, worker_id="w1", resolver=resolver, transport=fail_transport)
            await _make_due()

        async with factory() as session:
            assert (
                await session.execute(select(Incident).where(Incident.monitor_id == monitor_id))
            ).scalars().all() == []

        # 3rd failure -> opens incident + CREATED event + 1 IN_APP notification.
        await run_once(factory, worker_id="w1", resolver=resolver, transport=fail_transport)
        await _make_due()

        async with factory() as session:
            incidents = (
                (await session.execute(select(Incident).where(Incident.monitor_id == monitor_id)))
                .scalars()
                .all()
            )
            assert len(incidents) == 1
            inc_id = incidents[0].id
            assert incidents[0].status == IncidentStatus.OPEN.value

        # 4th failure -> MUST NOT create duplicate incident or duplicate notification.
        await run_once(factory, worker_id="w1", resolver=resolver, transport=fail_transport)
        await _make_due()

        async with factory() as session:
            incidents = (
                (await session.execute(select(Incident).where(Incident.monitor_id == monitor_id)))
                .scalars()
                .all()
            )
            assert len(incidents) == 1
            notifs = (
                (
                    await session.execute(
                        select(Notification).where(Notification.incident_id == inc_id)
                    )
                )
                .scalars()
                .all()
            )
            assert len(notifs) == 1
            assert notifs[0].event_type == NotificationEventType.INCIDENT_OPENED.value

            # Simulate user acknowledging the incident — must STILL auto-resolve on recovery.
            incidents[0].status = IncidentStatus.ACKNOWLEDGED.value
            await session.commit()

        # 1st healthy check -> still below recovery_threshold (2).
        await run_once(factory, worker_id="w1", resolver=resolver, transport=ok_transport)
        await _make_due()

        async with factory() as session:
            inc = await session.get(Incident, inc_id)
            assert inc is not None
            assert inc.status == IncidentStatus.ACKNOWLEDGED.value

        # 2nd healthy check -> AUTO_RESOLVED + INCIDENT_RESOLVED notification.
        await run_once(factory, worker_id="w1", resolver=resolver, transport=ok_transport)

        async with factory() as session:
            inc = await session.get(Incident, inc_id)
            assert inc is not None
            assert inc.status == IncidentStatus.RESOLVED.value
            assert inc.resolved_at is not None
            assert inc.resolved_by is None

            events = (
                (
                    await session.execute(
                        select(IncidentEvent)
                        .where(IncidentEvent.incident_id == inc_id)
                        .order_by(IncidentEvent.created_at.asc())
                    )
                )
                .scalars()
                .all()
            )
            assert [e.event_type for e in events] == [
                IncidentEventType.CREATED.value,
                IncidentEventType.AUTO_RESOLVED.value,
            ]

            notifs = (
                (
                    await session.execute(
                        select(Notification).where(Notification.incident_id == inc_id)
                    )
                )
                .scalars()
                .all()
            )
            assert {n.event_type for n in notifs} == {
                NotificationEventType.INCIDENT_OPENED.value,
                NotificationEventType.INCIDENT_RESOLVED.value,
            }
    finally:
        async with factory() as session:
            await session.execute(delete(Workspace).where(Workspace.id == ws_id))
            await session.execute(delete(User).where(User.id == user_id))
            await session.commit()
