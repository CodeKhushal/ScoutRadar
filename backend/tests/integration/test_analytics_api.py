from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.checks.models import CheckResult, CheckStatus
from app.modules.incidents.models import Incident, IncidentStatus
from app.modules.monitors.models import Monitor


async def _register(client: AsyncClient, email: str):
    reg = await client.post(
        "/api/v1/auth/register",
        json={"name": "Analytics User", "email": email, "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    data = reg.json()
    headers = {
        "Authorization": f"Bearer {data['access_token']}",
        "X-Workspace-ID": data["workspace"]["id"],
    }
    return headers, data["workspace"]["id"]


async def _create_monitor(client: AsyncClient, headers: dict[str, str], name: str) -> str:
    resp = await client.post(
        "/api/v1/monitors",
        headers=headers,
        json={"name": name, "target_url": "https://api.example.com/health"},
    )
    assert resp.status_code == 201
    return resp.json()["id"]


async def test_monitor_metrics_exact_calculations_and_empty_case(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers_a, _ = await _register(client, "metrics.a@example.com")
    headers_b, _ = await _register(client, "metrics.b@example.com")
    mon_id = await _create_monitor(client, headers_a, "Core API")
    empty_id = await _create_monitor(client, headers_a, "Empty API")

    # Empty monitor returns 0 checks and None percentages/latencies.
    empty_resp = await client.get(f"/api/v1/monitors/{empty_id}/metrics", headers=headers_a)
    assert empty_resp.status_code == 200
    empty_data = empty_resp.json()
    assert empty_data["total_checks"] == 0
    assert empty_data["uptime_percentage"] is None
    assert empty_data["p95_response_time_ms"] is None
    assert empty_data["status_breakdown"] == {}

    # Seed 10 checks: 8 HEALTHY (100..800ms), 1 UNHEALTHY (1000ms), 1 TIMEOUT (NULL ms)
    now = datetime.now(tz=UTC)
    for idx, latency in enumerate([100, 200, 300, 400, 500, 600, 700, 800]):
        db_session.add(
            CheckResult(
                monitor_id=mon_id,
                status=CheckStatus.HEALTHY.value,
                http_status_code=200,
                response_time_ms=float(latency),
                checked_at=now - timedelta(minutes=10 + idx),
            )
        )
    db_session.add(
        CheckResult(
            monitor_id=mon_id,
            status=CheckStatus.UNHEALTHY.value,
            http_status_code=500,
            response_time_ms=1000.0,
            checked_at=now - timedelta(minutes=5),
        )
    )
    db_session.add(
        CheckResult(
            monitor_id=mon_id,
            status=CheckStatus.TIMEOUT.value,
            http_status_code=None,
            response_time_ms=None,
            checked_at=now - timedelta(minutes=2),
        )
    )
    await db_session.commit()

    resp = await client.get(f"/api/v1/monitors/{mon_id}/metrics?range=24h", headers=headers_a)
    assert resp.status_code == 200, resp.text
    m = resp.json()
    assert m["total_checks"] == 10
    assert m["healthy_checks"] == 8
    assert m["failed_checks"] == 2
    assert m["uptime_percentage"] == 80.0
    assert m["error_rate_percentage"] == 20.0
    # HTTP latencies: [100, 200, 300, 400, 500, 600, 700, 800, 1000] (TIMEOUT NULL excluded)
    assert m["min_response_time_ms"] == 100.0
    assert m["max_response_time_ms"] == 1000.0
    assert m["avg_response_time_ms"] == round((3600 + 1000) / 9, 2)
    assert m["p95_response_time_ms"] == 920.0
    assert m["status_breakdown"] == {"HEALTHY": 8, "UNHEALTHY": 1, "TIMEOUT": 1}

    # Invalid range -> 400
    bad_range = await client.get(f"/api/v1/monitors/{mon_id}/metrics?range=999d", headers=headers_a)
    assert bad_range.status_code == 400

    # Cross-workspace isolation -> 404
    assert (
        await client.get(f"/api/v1/monitors/{mon_id}/metrics", headers=headers_b)
    ).status_code == 404


async def test_dashboard_summary_uptime_and_performance_trends(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers_a, ws_a = await _register(client, "dash.a@example.com")
    headers_b, _ = await _register(client, "dash.b@example.com")

    mon_healthy = await _create_monitor(client, headers_a, "Healthy API")
    mon_down = await _create_monitor(client, headers_a, "Down API")
    mon_paused = await _create_monitor(client, headers_a, "Paused API")
    await client.post(f"/api/v1/monitors/{mon_paused}/pause", headers=headers_a)

    # Set snapshot statuses & active incident
    m1 = await db_session.get(Monitor, mon_healthy)
    m2 = await db_session.get(Monitor, mon_down)
    assert m1 is not None and m2 is not None
    m1.last_status = CheckStatus.HEALTHY.value
    m2.last_status = CheckStatus.UNHEALTHY.value

    now = datetime.now(tz=UTC)
    db_session.add(
        Incident(
            workspace_id=ws_a,
            monitor_id=mon_down,
            title="Down API outage",
            status=IncidentStatus.OPEN.value,
            started_at=now - timedelta(minutes=15),
        )
    )
    db_session.add_all(
        [
            CheckResult(
                monitor_id=mon_healthy,
                status=CheckStatus.HEALTHY.value,
                http_status_code=200,
                response_time_ms=100.0,
                checked_at=now - timedelta(hours=2),
            ),
            CheckResult(
                monitor_id=mon_down,
                status=CheckStatus.UNHEALTHY.value,
                http_status_code=503,
                response_time_ms=500.0,
                checked_at=now - timedelta(minutes=30),
            ),
        ]
    )
    await db_session.commit()

    # Summary reflects workspace A only
    summary = await client.get("/api/v1/dashboard/summary?range=24h", headers=headers_a)
    assert summary.status_code == 200
    s = summary.json()
    assert s["total_monitors"] == 3
    assert s["active_monitors"] == 2
    assert s["paused_monitors"] == 1
    assert s["healthy_monitors"] == 1
    assert s["unhealthy_monitors"] == 1
    assert s["pending_monitors"] == 0
    assert s["open_incidents"] == 1
    assert s["active_incidents"] == 1
    assert s["total_checks"] == 2
    assert s["overall_uptime_percentage"] == 50.0

    # Workspace B summary must stay completely empty
    summary_b = await client.get("/api/v1/dashboard/summary?range=24h", headers=headers_b)
    assert summary_b.json()["total_monitors"] == 0
    assert summary_b.json()["total_checks"] == 0

    # Uptime & performance trend endpoints
    uptime = await client.get("/api/v1/dashboard/uptime?range=24h", headers=headers_a)
    assert uptime.status_code == 200
    assert uptime.json()["bucket"] == "hour"
    assert len(uptime.json()["points"]) >= 1

    uptime_hour = await client.get("/api/v1/dashboard/uptime?range=1h", headers=headers_a)
    assert uptime_hour.status_code == 200
    assert uptime_hour.json()["bucket"] == "minute"

    uptime_six_hours = await client.get("/api/v1/dashboard/uptime?range=6h", headers=headers_a)
    assert uptime_six_hours.status_code == 200
    assert uptime_six_hours.json()["bucket"] == "hour"

    perf = await client.get(
        f"/api/v1/dashboard/performance?range=7d&monitor_id={mon_healthy}",
        headers=headers_a,
    )
    assert perf.status_code == 200
    assert perf.json()["bucket"] == "day"
    assert len(perf.json()["points"]) == 1
    assert perf.json()["points"][0]["avg_response_time_ms"] == 100.0
    assert perf.json()["points"][0]["error_rate_percentage"] == 0.0

    perf_minute = await client.get(
        f"/api/v1/dashboard/performance?range=1h&monitor_id={mon_down}",
        headers=headers_a,
    )
    assert perf_minute.status_code == 200
    assert perf_minute.json()["bucket"] == "minute"
    assert len(perf_minute.json()["points"]) == 1

    # Cross-workspace monitor_id filter returns 404
    spoof = await client.get(
        f"/api/v1/dashboard/performance?monitor_id={mon_healthy}",
        headers=headers_b,
    )
    assert spoof.status_code == 404
