from unittest.mock import AsyncMock, patch

from httpx import AsyncClient


async def test_liveness_endpoint(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "ScoutRadar"


async def test_readiness_endpoint_ok(client: AsyncClient) -> None:
    response = await client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "ok"}


async def test_readiness_endpoint_handles_db_failure_without_leaking(client: AsyncClient) -> None:
    with patch(
        "app.main.check_db_connection",
        new=AsyncMock(side_effect=RuntimeError("secret connection string")),
    ):
        response = await client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unhealthy", "database": "unavailable"}
    assert "secret" not in response.text


async def test_not_found_uses_standard_error_envelope(client: AsyncClient) -> None:
    response = await client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
