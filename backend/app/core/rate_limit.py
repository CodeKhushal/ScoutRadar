import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

SECURITY_HEADERS: tuple[tuple[str, str], ...] = (
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "strict-origin-when-cross-origin"),
    ("Permissions-Policy", "geolocation=(), microphone=(), camera=()"),
)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach baseline HTTP security headers to every API response."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        for header, value in SECURITY_HEADERS:
            response.headers.setdefault(header, value)
        return response


class SlidingWindowRateLimiter:
    """In-memory per-key sliding-window rate limiter (suitable for single-instance MVP).

    For multi-replica deployments, swap this store for Redis INCR/ZSET.
    """

    def __init__(self, *, window_seconds: int = 60) -> None:
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, *, limit: int, now: float | None = None) -> tuple[bool, int]:
        """Record a hit and return (allowed, retry_after_seconds)."""
        ts = now if now is not None else time.monotonic()
        cutoff = ts - self.window_seconds
        bucket = self._buckets[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= limit:
            retry_after = max(1, int(self.window_seconds - (ts - bucket[0])) + 1)
            return False, retry_after

        bucket.append(ts)
        return True, 0


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Protect API endpoints with stricter limits on auth and AI investigation routes."""

    def __init__(
        self,
        app,
        *,
        enabled: bool = True,
        general_limit: int = 120,
        auth_limit: int = 20,
        ai_limit: int = 15,
        limiter: SlidingWindowRateLimiter | None = None,
    ) -> None:
        super().__init__(app)
        self.enabled = enabled
        self.general_limit = general_limit
        self.auth_limit = auth_limit
        self.ai_limit = ai_limit
        self.limiter = limiter or SlidingWindowRateLimiter(window_seconds=60)

    def _classify(self, path: str) -> tuple[str, int] | None:
        if path in ("/health", "/health/ready", "/docs", "/redoc", "/openapi.json"):
            return None
        if path.startswith("/api/v1/auth/"):
            return "auth", self.auth_limit
        if path.endswith("/investigations"):
            return "ai", self.ai_limit
        return "api", self.general_limit

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not self.enabled or request.method == "OPTIONS":
            return await call_next(request)

        classified = self._classify(request.url.path)
        if classified is None:
            return await call_next(request)

        scope, limit = classified
        key = f"{scope}:{_client_ip(request)}"
        allowed, retry_after = self.limiter.check(key, limit=limit)
        if not allowed:
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(retry_after)},
                content={
                    "error": {
                        "code": "RATE_LIMIT_EXCEEDED",
                        "message": f"Too many requests. Retry in {retry_after}s.",
                        "details": None,
                    }
                },
            )
        return await call_next(request)
