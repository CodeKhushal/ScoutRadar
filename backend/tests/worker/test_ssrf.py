import pytest

from app.worker.ssrf import DNSResolutionError, SSRFError, resolve_and_validate_target


def _static_resolver(mapping: dict[str, list[str]]):
    async def _resolve(hostname: str, _port: int) -> list[str]:
        if hostname not in mapping:
            raise DNSResolutionError(f"NXDOMAIN: {hostname}")
        return mapping[hostname]

    return _resolve


async def test_resolves_and_pins_public_ipv4() -> None:
    resolver = _static_resolver({"api.example.com": ["93.184.216.34"]})
    target = await resolve_and_validate_target(
        "https://api.example.com/v1/health?ok=1",
        resolver=resolver,
    )
    assert target.pinned_ip == "93.184.216.34"
    assert target.pinned_url == "https://93.184.216.34:443/v1/health?ok=1"
    assert target.host_header == "api.example.com"
    assert target.hostname == "api.example.com"
    assert target.scheme == "https"


async def test_rejects_round_robin_containing_private_ip() -> None:
    resolver = _static_resolver({"evil.example.com": ["93.184.216.34", "10.0.0.5"]})
    with pytest.raises(SSRFError, match="blocked"):
        await resolve_and_validate_target("https://evil.example.com/health", resolver=resolver)


@pytest.mark.parametrize(
    "resolved_ip",
    [
        "127.0.0.1",
        "10.0.0.1",
        "172.16.5.4",
        "192.168.1.1",
        "169.254.169.254",
        "::1",
        "::ffff:127.0.0.1",
    ],
)
async def test_rejects_prohibited_resolved_ips(resolved_ip: str) -> None:
    resolver = _static_resolver({"rebind.example.com": [resolved_ip]})
    with pytest.raises(SSRFError):
        await resolve_and_validate_target("http://rebind.example.com/health", resolver=resolver)


async def test_dns_failure_raises_dns_resolution_error() -> None:
    resolver = _static_resolver({})
    with pytest.raises(DNSResolutionError):
        await resolve_and_validate_target("https://missing.example.com/health", resolver=resolver)


async def test_rejects_disallowed_port_and_credentials() -> None:
    resolver = _static_resolver({"api.example.com": ["93.184.216.34"]})
    with pytest.raises(SSRFError, match="port"):
        await resolve_and_validate_target("https://api.example.com:8443/health", resolver=resolver)
    with pytest.raises(SSRFError, match="credentials"):
        await resolve_and_validate_target(
            "https://user:pass@api.example.com/health", resolver=resolver
        )
