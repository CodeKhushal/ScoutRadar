import httpx

from app.modules.checks.models import CheckStatus
from app.worker.executor import execute_http_check
from app.worker.ssrf import DNSResolutionError


def _resolver(mapping: dict[str, list[str]]):
    async def _resolve(hostname: str, _port: int) -> list[str]:
        if hostname not in mapping:
            raise DNSResolutionError(f"NXDOMAIN: {hostname}")
        return mapping[hostname]

    return _resolve


async def test_healthy_200_uses_pinned_ip_with_host_and_sni() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["host"] = request.headers.get("host")
        captured["sni"] = request.extensions.get("sni_hostname")
        return httpx.Response(200, json={"status": "ok"})

    result = await execute_http_check(
        target_url="https://api.example.com/health",
        timeout_seconds=5,
        expected_status_codes=[200],
        resolver=_resolver({"api.example.com": ["93.184.216.34"]}),
        transport=httpx.MockTransport(handler),
    )

    assert result.status == CheckStatus.HEALTHY
    assert result.http_status_code == 200
    assert result.response_time_ms is not None and result.response_time_ms >= 0
    assert result.error_type is None
    assert captured["url"] == "https://93.184.216.34/health"
    assert captured["host"] == "api.example.com"
    assert captured["sni"] == "api.example.com"


async def test_unexpected_status_classified_unhealthy() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="boom")

    result = await execute_http_check(
        target_url="https://api.example.com/health",
        timeout_seconds=5,
        expected_status_codes=[200],
        resolver=_resolver({"api.example.com": ["93.184.216.34"]}),
        transport=httpx.MockTransport(handler),
    )
    assert result.status == CheckStatus.UNHEALTHY
    assert result.http_status_code == 500
    assert result.error_type == "UnexpectedStatus"
    assert result.response_time_ms is not None


async def test_redirect_to_public_target_succeeds() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/old":
            return httpx.Response(302, headers={"Location": "https://new.example.com/health"})
        return httpx.Response(200)

    result = await execute_http_check(
        target_url="https://api.example.com/old",
        timeout_seconds=5,
        expected_status_codes=[200],
        resolver=_resolver(
            {"api.example.com": ["93.184.216.34"], "new.example.com": ["93.184.216.35"]}
        ),
        transport=httpx.MockTransport(handler),
    )
    assert result.status == CheckStatus.HEALTHY
    assert result.http_status_code == 200


async def test_redirect_to_metadata_ip_is_blocked() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "http://169.254.169.254/latest/meta-data/"})

    result = await execute_http_check(
        target_url="https://api.example.com/redirect",
        timeout_seconds=5,
        expected_status_codes=[200],
        resolver=_resolver({"api.example.com": ["93.184.216.34"]}),
        transport=httpx.MockTransport(handler),
    )
    assert result.status == CheckStatus.CONNECTION_ERROR
    assert result.error_type == "SSRFBlocked"
    assert result.http_status_code is None


async def test_excessive_redirects_fail() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "https://api.example.com/loop"})

    result = await execute_http_check(
        target_url="https://api.example.com/loop",
        timeout_seconds=5,
        expected_status_codes=[200],
        resolver=_resolver({"api.example.com": ["93.184.216.34"]}),
        transport=httpx.MockTransport(handler),
    )
    assert result.status == CheckStatus.CONNECTION_ERROR
    assert result.error_type == "TooManyRedirects"


async def test_timeout_connection_and_dns_errors_classified() -> None:
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    t_res = await execute_http_check(
        target_url="https://api.example.com/slow",
        timeout_seconds=1,
        expected_status_codes=[200],
        resolver=_resolver({"api.example.com": ["93.184.216.34"]}),
        transport=httpx.MockTransport(timeout_handler),
    )
    assert t_res.status == CheckStatus.TIMEOUT
    assert t_res.response_time_ms is None

    def conn_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    c_res = await execute_http_check(
        target_url="https://api.example.com/down",
        timeout_seconds=1,
        expected_status_codes=[200],
        resolver=_resolver({"api.example.com": ["93.184.216.34"]}),
        transport=httpx.MockTransport(conn_handler),
    )
    assert c_res.status == CheckStatus.CONNECTION_ERROR

    d_res = await execute_http_check(
        target_url="https://nonexistent.example.com/health",
        timeout_seconds=1,
        expected_status_codes=[200],
        resolver=_resolver({}),
        transport=httpx.MockTransport(conn_handler),
    )
    assert d_res.status == CheckStatus.DNS_ERROR


async def test_invalid_url_blocked_without_network_call() -> None:
    called = False

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200)

    result = await execute_http_check(
        target_url="ftp://example.com/file",
        timeout_seconds=5,
        expected_status_codes=[200],
        transport=httpx.MockTransport(handler),
    )
    assert result.status == CheckStatus.CONNECTION_ERROR
    assert result.error_type == "SSRFBlocked"
    assert called is False
