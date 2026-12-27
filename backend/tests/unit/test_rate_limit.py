from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.core.config import normalize_async_database_url
from app.core.rate_limit import (
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
    SlidingWindowRateLimiter,
)


def test_sliding_window_rate_limiter_allows_then_blocks_then_resets() -> None:
    limiter = SlidingWindowRateLimiter(window_seconds=60)
    assert limiter.check("auth:1.2.3.4", limit=2, now=100.0) == (True, 0)
    assert limiter.check("auth:1.2.3.4", limit=2, now=110.0) == (True, 0)

    allowed, retry_after = limiter.check("auth:1.2.3.4", limit=2, now=120.0)
    assert allowed is False
    assert retry_after >= 1

    # Different key is unaffected.
    assert limiter.check("auth:5.6.7.8", limit=2, now=120.0) == (True, 0)

    # After the window expires, hits are allowed again.
    assert limiter.check("auth:1.2.3.4", limit=2, now=161.0) == (True, 0)


async def test_rate_limit_middleware_and_security_headers() -> None:
    app = FastAPI()
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        RateLimitMiddleware,
        enabled=True,
        general_limit=10,
        auth_limit=2,
        ai_limit=2,
    )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/v1/auth/login")
    async def login() -> dict[str, str]:
        return {"ok": "true"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Health endpoint is never rate limited and carries security headers.
        for _ in range(5):
            r = await client.get("/health")
            assert r.status_code == 200
            assert r.headers["x-content-type-options"] == "nosniff"
            assert r.headers["x-frame-options"] == "DENY"

        # Auth endpoint hits limit on 3rd request.
        assert (await client.post("/api/v1/auth/login")).status_code == 200
        assert (await client.post("/api/v1/auth/login")).status_code == 200
        blocked = await client.post("/api/v1/auth/login")
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
        assert int(blocked.headers["retry-after"]) >= 1


def test_normalize_neon_database_url_for_asyncpg() -> None:
    raw = (
        "postgres://user:pass@ep-cool.neon.tech/scoutradar?sslmode=require&channel_binding=require"
    )
    normalized = normalize_async_database_url(raw)
    assert normalized == "postgresql+asyncpg://user:pass@ep-cool.neon.tech/scoutradar?ssl=require"

    already_async = "postgresql+asyncpg://postgres:pw@localhost:5432/scoutradar"
    assert normalize_async_database_url(already_async) == already_async
