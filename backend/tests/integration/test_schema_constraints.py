from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import User
from app.modules.checks.models import CheckResult, CheckStatus
from app.modules.incidents.models import Incident, IncidentStatus
from app.modules.monitors.models import Monitor
from app.modules.notifications.models import (
    Notification,
    NotificationChannel,
    NotificationEventType,
)
from app.modules.workspaces.models import Workspace, WorkspaceMember, WorkspaceRole


async def _seed_monitor(session: AsyncSession) -> tuple[User, Workspace, Monitor]:
    user = User(name="Ada", email="ada@example.com", password_hash="hashed")
    session.add(user)
    await session.flush()

    ws = Workspace(name="Core API", slug="core-api", owner_id=user.id)
    session.add(ws)
    await session.flush()

    session.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role=WorkspaceRole.OWNER))
    monitor = Monitor(
        workspace_id=ws.id,
        name="Payments",
        target_url="https://api.example.com/health",
    )
    session.add(monitor)
    await session.commit()
    return user, ws, monitor


async def test_duplicate_active_incident_blocked_by_partial_unique_index(
    db_session: AsyncSession,
) -> None:
    _, ws, monitor = await _seed_monitor(db_session)
    ws_id, monitor_id = ws.id, monitor.id
    now = datetime.now(tz=UTC)

    inc1 = Incident(
        workspace_id=ws_id,
        monitor_id=monitor_id,
        title="Payments down",
        status=IncidentStatus.OPEN,
        started_at=now,
    )
    db_session.add(inc1)
    await db_session.commit()
    inc1_id = inc1.id

    # Second active incident (even ACKNOWLEDGED) for same monitor must fail.
    inc_dup = Incident(
        workspace_id=ws_id,
        monitor_id=monitor_id,
        title="Duplicate incident",
        status=IncidentStatus.ACKNOWLEDGED,
        started_at=now,
    )
    db_session.add(inc_dup)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()

    # Once RESOLVED, a new OPEN incident is allowed.
    persisted_inc1 = await db_session.get(Incident, inc1_id)
    assert persisted_inc1 is not None
    persisted_inc1.status = IncidentStatus.RESOLVED
    persisted_inc1.resolved_at = now
    await db_session.commit()

    inc2 = Incident(
        workspace_id=ws_id,
        monitor_id=monitor_id,
        title="Payments down again",
        status=IncidentStatus.OPEN,
        started_at=now,
    )
    db_session.add(inc2)
    await db_session.commit()
    assert inc2.id != inc1_id


async def test_monitor_check_constraints_enforced(db_session: AsyncSession) -> None:
    _, ws, _ = await _seed_monitor(db_session)
    ws_id = ws.id

    bad_interval = Monitor(
        workspace_id=ws_id,
        name="Too fast",
        target_url="https://api.example.com/fast",
        check_interval_seconds=5,
    )
    db_session.add(bad_interval)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()

    bad_method = Monitor(
        workspace_id=ws_id,
        name="Unsupported method",
        target_url="https://api.example.com/post",
        http_method="POST",
    )
    db_session.add(bad_method)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


async def test_notification_dedupe_key_unique(db_session: AsyncSession) -> None:
    user, ws, _ = await _seed_monitor(db_session)

    n1 = Notification(
        workspace_id=ws.id,
        user_id=user.id,
        channel=NotificationChannel.IN_APP,
        event_type=NotificationEventType.INCIDENT_OPENED,
        dedupe_key="incident:123:opened:in_app:ada",
        message="Incident opened",
    )
    db_session.add(n1)
    await db_session.commit()

    n2 = Notification(
        workspace_id=ws.id,
        user_id=user.id,
        channel=NotificationChannel.IN_APP,
        event_type=NotificationEventType.INCIDENT_OPENED,
        dedupe_key="incident:123:opened:in_app:ada",
        message="Duplicate",
    )
    db_session.add(n2)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


async def test_deleting_monitor_cascades_checks_and_incidents(db_session: AsyncSession) -> None:
    _, ws, monitor = await _seed_monitor(db_session)
    now = datetime.now(tz=UTC)

    db_session.add(
        CheckResult(
            monitor_id=monitor.id,
            status=CheckStatus.HEALTHY,
            http_status_code=200,
            response_time_ms=42.5,
            checked_at=now,
        )
    )
    db_session.add(
        Incident(
            workspace_id=ws.id,
            monitor_id=monitor.id,
            title="Transient outage",
            status=IncidentStatus.RESOLVED,
            started_at=now,
            resolved_at=now,
        )
    )
    await db_session.commit()

    await db_session.delete(monitor)
    await db_session.commit()

    checks = (await db_session.execute(select(CheckResult))).scalars().all()
    incidents = (await db_session.execute(select(Incident))).scalars().all()
    assert checks == []
    assert incidents == []
