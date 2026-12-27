from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.workspaces.models import WorkspaceMember, WorkspaceRole


async def _setup_user(client: AsyncClient, name: str, email: str) -> tuple[dict[str, str], str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": "StrongPassword123!"},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    headers = {
        "Authorization": f"Bearer {data['access_token']}",
        "X-Workspace-ID": data["workspace"]["id"],
    }
    return headers, data["user"]["id"]


async def test_monitor_crud_pause_resume_and_filters(client: AsyncClient) -> None:
    headers, _ = await _setup_user(client, "Alice", "alice.m@example.com")

    # Create monitor
    created = await client.post(
        "/api/v1/monitors",
        headers=headers,
        json={
            "name": "Payment API",
            "target_url": "https://api.example.com/health",
            "check_interval_seconds": 60,
            "timeout_seconds": 5,
            "expected_status_codes": [204, 200, 200],
        },
    )
    assert created.status_code == 201, created.text
    monitor = created.json()
    monitor_id = monitor["id"]
    assert monitor["expected_status_codes"] == [200, 204]
    assert monitor["is_active"] is True

    # Second monitor for search/pagination
    second = await client.post(
        "/api/v1/monitors",
        headers=headers,
        json={"name": "Auth Service", "target_url": "https://auth.example.com/ready"},
    )
    assert second.status_code == 201

    # Pause & verify filter
    paused = await client.post(f"/api/v1/monitors/{monitor_id}/pause", headers=headers)
    assert paused.status_code == 200
    assert paused.json()["is_active"] is False

    only_active = await client.get("/api/v1/monitors?is_active=true", headers=headers)
    assert only_active.status_code == 200
    assert only_active.json()["total"] == 1
    assert only_active.json()["items"][0]["name"] == "Auth Service"

    search = await client.get("/api/v1/monitors?search=payment", headers=headers)
    assert search.json()["total"] == 1
    assert search.json()["items"][0]["id"] == monitor_id

    # Resume
    resumed = await client.post(f"/api/v1/monitors/{monitor_id}/resume", headers=headers)
    assert resumed.status_code == 200
    assert resumed.json()["is_active"] is True

    # Update
    updated = await client.patch(
        f"/api/v1/monitors/{monitor_id}",
        headers=headers,
        json={"name": "Payments v2", "failure_threshold": 5},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Payments v2"
    assert updated.json()["failure_threshold"] == 5

    # Delete
    deleted = await client.delete(f"/api/v1/monitors/{monitor_id}", headers=headers)
    assert deleted.status_code == 204
    assert (await client.get(f"/api/v1/monitors/{monitor_id}", headers=headers)).status_code == 404


async def test_workspace_header_validation_and_cross_tenant_isolation(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers_a, _ = await _setup_user(client, "Alice", "iso.a@example.com")
    headers_b, user_b_id = await _setup_user(client, "Bob", "iso.b@example.com")

    # Missing X-Workspace-ID -> 400
    auth_only = {"Authorization": headers_a["Authorization"]}
    missing = await client.get("/api/v1/monitors", headers=auth_only)
    assert missing.status_code == 400
    assert missing.json()["error"]["code"] == "INVALID_WORKSPACE_HEADER"

    # Malformed X-Workspace-ID -> 400
    malformed = await client.get(
        "/api/v1/monitors",
        headers={**auth_only, "X-Workspace-ID": "not-a-uuid"},
    )
    assert malformed.status_code == 400

    # Alice creates a monitor in Workspace A
    created = await client.post(
        "/api/v1/monitors",
        headers=headers_a,
        json={"name": "Secret API", "target_url": "https://secret.example.com/health"},
    )
    monitor_id = created.json()["id"]
    ws_a_id = headers_a["X-Workspace-ID"]

    # Bob using Workspace B cannot see Alice's monitor
    assert (
        await client.get(f"/api/v1/monitors/{monitor_id}", headers=headers_b)
    ).status_code == 404
    assert (
        await client.delete(f"/api/v1/monitors/{monitor_id}", headers=headers_b)
    ).status_code == 404

    # Bob trying to spoof Alice's X-Workspace-ID gets 404 (not member)
    spoof = await client.get(
        f"/api/v1/monitors/{monitor_id}",
        headers={"Authorization": headers_b["Authorization"], "X-Workspace-ID": ws_a_id},
    )
    assert spoof.status_code == 404

    # Add Bob as read-only MEMBER of Workspace A
    db_session.add(
        WorkspaceMember(
            workspace_id=ws_a_id,
            user_id=user_b_id,
            role=WorkspaceRole.MEMBER.value,
        )
    )
    await db_session.commit()

    member_headers = {
        "Authorization": headers_b["Authorization"],
        "X-Workspace-ID": ws_a_id,
    }
    assert (
        await client.get(f"/api/v1/monitors/{monitor_id}", headers=member_headers)
    ).status_code == 200
    assert (
        await client.post(
            "/api/v1/monitors",
            headers=member_headers,
            json={"name": "Blocked", "target_url": "https://ok.example.com/health"},
        )
    ).status_code == 403
    assert (
        await client.post(f"/api/v1/monitors/{monitor_id}/pause", headers=member_headers)
    ).status_code == 403
    assert (
        await client.delete(f"/api/v1/monitors/{monitor_id}", headers=member_headers)
    ).status_code == 403


async def test_monitor_ssrf_and_payload_validation(client: AsyncClient) -> None:
    headers, _ = await _setup_user(client, "Alice", "val.a@example.com")

    ssrf = await client.post(
        "/api/v1/monitors",
        headers=headers,
        json={"name": "Metadata", "target_url": "http://169.254.169.254/latest/meta-data/"},
    )
    assert ssrf.status_code == 422
    assert ssrf.json()["error"]["code"] == "VALIDATION_ERROR"

    bad_codes = await client.post(
        "/api/v1/monitors",
        headers=headers,
        json={
            "name": "Bad codes",
            "target_url": "https://api.example.com/health",
            "expected_status_codes": [999],
        },
    )
    assert bad_codes.status_code == 422
