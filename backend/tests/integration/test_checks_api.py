from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.checks.models import CheckResult, CheckStatus


async def _setup_monitor(client: AsyncClient, email: str) -> tuple[dict[str, str], str]:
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
        json={"name": "Orders API", "target_url": "https://orders.example.com/health"},
    )
    assert mon.status_code == 201
    return headers, mon.json()["id"]


async def test_list_checks_filters_and_status_endpoint(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers_a, monitor_id = await _setup_monitor(client, "checks.a@example.com")
    headers_b, _ = await _setup_monitor(client, "checks.b@example.com")

    now = datetime.now(tz=UTC)
    db_session.add_all(
        [
            CheckResult(
                monitor_id=monitor_id,
                status=CheckStatus.HEALTHY.value,
                http_status_code=200,
                response_time_ms=45.2,
                checked_at=now - timedelta(minutes=10),
            ),
            CheckResult(
                monitor_id=monitor_id,
                status=CheckStatus.TIMEOUT.value,
                http_status_code=None,
                response_time_ms=None,
                error_type="ReadTimeout",
                error_message="timed out",
                checked_at=now - timedelta(minutes=1),
            ),
        ]
    )
    await db_session.commit()

    # Full history ordered newest first
    hist = await client.get(f"/api/v1/monitors/{monitor_id}/checks", headers=headers_a)
    assert hist.status_code == 200
    body = hist.json()
    assert body["total"] == 2
    assert body["items"][0]["status"] == "TIMEOUT"
    assert body["items"][1]["status"] == "HEALTHY"

    # Status filter
    filtered = await client.get(
        f"/api/v1/monitors/{monitor_id}/checks?status=healthy", headers=headers_a
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["http_status_code"] == 200

    # Time range filter
    since = (now - timedelta(minutes=5)).isoformat().replace("+00:00", "Z")
    ranged = await client.get(
        f"/api/v1/monitors/{monitor_id}/checks",
        headers=headers_a,
        params={"from": since},
    )
    assert ranged.status_code == 200
    assert ranged.json()["total"] == 1
    assert ranged.json()["items"][0]["status"] == "TIMEOUT"

    # Status snapshot endpoint
    status_resp = await client.get(f"/api/v1/monitors/{monitor_id}/status", headers=headers_a)
    assert status_resp.status_code == 200
    status_body = status_resp.json()
    assert status_body["monitor_id"] == monitor_id
    assert status_body["active_incident_id"] is None
    assert status_body["latest_http_status_code"] is None

    # Cross-workspace isolation
    assert (
        await client.get(f"/api/v1/monitors/{monitor_id}/checks", headers=headers_b)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/monitors/{monitor_id}/status", headers=headers_b)
    ).status_code == 404
