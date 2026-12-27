from datetime import UTC, datetime

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.incidents.models import Incident, IncidentEvent, IncidentEventType, IncidentStatus
from app.modules.notifications.models import NotificationEventType
from app.modules.notifications.service import create_incident_notifications


async def _setup_workspace_and_monitor(client: AsyncClient, email: str):
    reg = await client.post(
        "/api/v1/auth/register",
        json={"name": "Owner", "email": email, "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    data = reg.json()
    headers = {
        "Authorization": f"Bearer {data['access_token']}",
        "X-Workspace-ID": data["workspace"]["id"],
    }
    mon = await client.post(
        "/api/v1/monitors",
        headers=headers,
        json={"name": "Checkout API", "target_url": "https://checkout.example.com/health"},
    )
    assert mon.status_code == 201
    return headers, data["workspace"]["id"], data["user"]["id"], mon.json()["id"]


async def test_incidents_and_notifications_api_flows_and_isolation(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers_a, ws_a, user_a, mon_a = await _setup_workspace_and_monitor(client, "inc.a@example.com")
    headers_b, _, _, _ = await _setup_workspace_and_monitor(client, "inc.b@example.com")

    now = datetime.now(tz=UTC)
    inc = Incident(
        workspace_id=ws_a,
        monitor_id=mon_a,
        title="Checkout API is failing",
        description="3 consecutive failures",
        status=IncidentStatus.OPEN.value,
        started_at=now,
    )
    db_session.add(inc)
    await db_session.flush()
    db_session.add(
        IncidentEvent(
            incident_id=inc.id,
            event_type=IncidentEventType.CREATED.value,
            description="Incident opened",
            event_metadata={"consecutive_failures": 3},
        )
    )
    created_first = await create_incident_notifications(
        db_session,
        workspace_id=ws_a,
        incident_id=inc.id,
        event_type=NotificationEventType.INCIDENT_OPENED,
        message="Checkout API down",
    )
    # Re-running with same dedupe key must insert 0 rows.
    created_dup = await create_incident_notifications(
        db_session,
        workspace_id=ws_a,
        incident_id=inc.id,
        event_type=NotificationEventType.INCIDENT_OPENED,
        message="Checkout API down duplicate",
    )
    assert created_first == 1
    assert created_dup == 0
    await db_session.commit()
    inc_id = str(inc.id)

    # Monitor status endpoint now reports active_incident_id.
    mon_status = await client.get(f"/api/v1/monitors/{mon_a}/status", headers=headers_a)
    assert mon_status.status_code == 200
    assert mon_status.json()["active_incident_id"] == inc_id

    # List & filter incidents
    listed = await client.get("/api/v1/incidents?status=open", headers=headers_a)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["id"] == inc_id

    # Acknowledge incident (OPEN -> ACKNOWLEDGED)
    ack = await client.post(f"/api/v1/incidents/{inc_id}/acknowledge", headers=headers_a)
    assert ack.status_code == 200
    assert ack.json()["status"] == "ACKNOWLEDGED"
    assert ack.json()["acknowledged_by"] == user_a

    # Re-acknowledging returns 409 Conflict
    ack_again = await client.post(f"/api/v1/incidents/{inc_id}/acknowledge", headers=headers_a)
    assert ack_again.status_code == 409

    # Manual resolve (ACKNOWLEDGED -> RESOLVED)
    res = await client.post(f"/api/v1/incidents/{inc_id}/resolve", headers=headers_a)
    assert res.status_code == 200
    assert res.json()["status"] == "RESOLVED"
    assert [e["event_type"] for e in res.json()["events"]] == [
        "CREATED",
        "ACKNOWLEDGED",
        "RESOLVED",
    ]

    # Resolving twice returns 409 Conflict
    res_again = await client.post(f"/api/v1/incidents/{inc_id}/resolve", headers=headers_a)
    assert res_again.status_code == 409

    # Notifications inbox shows opened + resolved notifications (both unread).
    notifs = await client.get("/api/v1/notifications?unread_only=true", headers=headers_a)
    assert notifs.status_code == 200
    assert notifs.json()["total"] == 2
    notif_id = notifs.json()["items"][0]["id"]

    # Mark one read -> unread_only drops to 1.
    marked = await client.post(f"/api/v1/notifications/{notif_id}/read", headers=headers_a)
    assert marked.status_code == 200
    assert marked.json()["read_at"] is not None

    unread = await client.get("/api/v1/notifications?unread_only=true", headers=headers_a)
    assert unread.json()["total"] == 1

    # Cross-workspace isolation
    assert (await client.get(f"/api/v1/incidents/{inc_id}", headers=headers_b)).status_code == 404
    assert (
        await client.post(f"/api/v1/incidents/{inc_id}/resolve", headers=headers_b)
    ).status_code == 404
    assert (
        await client.post(f"/api/v1/notifications/{notif_id}/read", headers=headers_b)
    ).status_code == 404
