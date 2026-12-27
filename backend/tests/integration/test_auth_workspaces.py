from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.workspaces.models import WorkspaceMember, WorkspaceRole


async def _register(client: AsyncClient, name: str, email: str, password: str = "StrongPass123!"):
    resp = await client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def test_register_creates_user_and_personal_workspace(client: AsyncClient) -> None:
    data = await _register(client, "Ada Lovelace", "  Ada@Example.com ")
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "ada@example.com"
    assert "password_hash" not in data["user"]
    assert data["workspace"]["owner_id"] == data["user"]["id"]

    # Duplicate email (different casing) returns 409.
    dup = await client.post(
        "/api/v1/auth/register",
        json={"name": "Ada 2", "email": "ada@example.com", "password": "StrongPass123!"},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "EMAIL_EXISTS"


async def test_login_and_me(client: AsyncClient) -> None:
    await _register(client, "Grace", "grace@example.com", "MySecretPass9!")

    bad_pw = await client.post(
        "/api/v1/auth/login",
        json={"email": "grace@example.com", "password": "wrong"},
    )
    assert bad_pw.status_code == 401
    assert bad_pw.json()["error"]["code"] == "INVALID_CREDENTIALS"

    ok = await client.post(
        "/api/v1/auth/login",
        json={"email": "GRACE@example.com", "password": "MySecretPass9!"},
    )
    assert ok.status_code == 200
    token = ok.json()["access_token"]

    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "grace@example.com"

    no_auth = await client.get("/api/v1/auth/me")
    assert no_auth.status_code == 401


async def test_workspace_crud_and_isolation(client: AsyncClient, db_session: AsyncSession) -> None:
    user_a = await _register(client, "Alice", "alice@example.com")
    user_b = await _register(client, "Bob", "bob@example.com")

    headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {user_b['access_token']}"}

    ws_resp = await client.post(
        "/api/v1/workspaces",
        json={"name": "Platform", "slug": "platform-core"},
        headers=headers_a,
    )
    assert ws_resp.status_code == 201
    ws_id = ws_resp.json()["id"]
    assert ws_resp.json()["role"] == "OWNER"

    # Duplicate explicit slug rejected.
    dup_slug = await client.post(
        "/api/v1/workspaces",
        json={"name": "Other", "slug": "platform-core"},
        headers=headers_b,
    )
    assert dup_slug.status_code == 409

    # Bob cannot read or update Alice's workspace (404 hides existence).
    assert (await client.get(f"/api/v1/workspaces/{ws_id}", headers=headers_b)).status_code == 404
    assert (
        await client.patch(
            f"/api/v1/workspaces/{ws_id}", json={"name": "Hijack"}, headers=headers_b
        )
    ).status_code == 404

    # Alice can list both her personal and created workspaces.
    listed = await client.get("/api/v1/workspaces", headers=headers_a)
    assert listed.status_code == 200
    assert len(listed.json()) == 2

    # Add Bob as MEMBER: Bob can read, but cannot update workspace.
    db_session.add(
        WorkspaceMember(
            workspace_id=ws_id,
            user_id=user_b["user"]["id"],
            role=WorkspaceRole.MEMBER.value,
        )
    )
    await db_session.commit()

    assert (await client.get(f"/api/v1/workspaces/{ws_id}", headers=headers_b)).status_code == 200
    patch_member = await client.patch(
        f"/api/v1/workspaces/{ws_id}", json={"name": "Nope"}, headers=headers_b
    )
    assert patch_member.status_code == 403

    patch_owner = await client.patch(
        f"/api/v1/workspaces/{ws_id}", json={"name": "Platform v2"}, headers=headers_a
    )
    assert patch_owner.status_code == 200
    assert patch_owner.json()["name"] == "Platform v2"
