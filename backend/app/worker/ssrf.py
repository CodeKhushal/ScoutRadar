import asyncio
import ipaddress
import socket
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

from app.modules.monitors.validators import (
    ALLOWED_PORTS,
    ALLOWED_SCHEMES,
    BLOCKED_HOSTNAMES,
    _is_blocked_ip,
)

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address
DNSResolver = Callable[[str, int], Awaitable[list[str]]]


class SSRFError(ValueError):
    """Raised when a target URL or resolved IP violates SSRF policy."""


class DNSResolutionError(RuntimeError):
    """Raised when DNS lookup fails for a target hostname."""


@dataclass(frozen=True)
class ValidatedTarget:
    """Validated outbound request target with DNS-pinned IP."""

    original_url: str
    pinned_url: str
    hostname: str
    host_header: str
    pinned_ip: str
    scheme: str
    port: int


def _format_host_for_url(host: str) -> str:
    return f"[{host}]" if ":" in host else host


def _build_host_header(hostname: str, scheme: str, port: int) -> str:
    formatted = _format_host_for_url(hostname)
    default_port = 443 if scheme == "https" else 80
    if port == default_port:
        return formatted
    return f"{formatted}:{port}"


async def default_dns_resolver(hostname: str, port: int) -> list[str]:
    """Resolve all IPv4/IPv6 addresses for hostname using asyncio's resolver."""
    loop = asyncio.get_running_loop()
    try:
        infos = await loop.getaddrinfo(
            hostname,
            port,
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror as exc:
        raise DNSResolutionError(f"DNS lookup failed for {hostname}: {exc}") from exc

    addresses: list[str] = []
    seen: set[str] = set()
    for info in infos:
        raw_ip = str(info[4][0])
        if raw_ip not in seen:
            seen.add(raw_ip)
            addresses.append(raw_ip)
    if not addresses:
        raise DNSResolutionError(f"DNS lookup returned no addresses for {hostname}")
    return addresses


async def resolve_and_validate_target(
    url: str,
    *,
    allow_private_targets: bool = False,
    resolver: DNSResolver | None = None,
) -> ValidatedTarget:
    """Validate URL, resolve DNS, reject prohibited IPs, and return a pinned target."""
    cleaned = url.strip()
    if len(cleaned) > 2048:
        raise SSRFError("Target URL exceeds maximum length of 2048 characters")

    parsed = urlsplit(cleaned)
    scheme = parsed.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise SSRFError(f"Disallowed URL scheme: {scheme or '<empty>'}")
    if parsed.username is not None or parsed.password is not None:
        raise SSRFError("Embedded credentials in URL are not allowed")
    if not parsed.hostname:
        raise SSRFError("Target URL must include a valid hostname")

    try:
        explicit_port = parsed.port
    except ValueError as exc:
        raise SSRFError("Target URL contains an invalid port") from exc

    port = explicit_port if explicit_port is not None else (443 if scheme == "https" else 80)
    if not allow_private_targets and port not in ALLOWED_PORTS:
        raise SSRFError(f"Disallowed port: {port}")

    hostname = parsed.hostname.lower().rstrip(".")
    if not allow_private_targets and (
        hostname in BLOCKED_HOSTNAMES or hostname.endswith(".localhost")
    ):
        raise SSRFError("Target hostname is not allowed")

    # Resolve IP literal directly or via DNS.
    try:
        literal_ip = ipaddress.ip_address(hostname)
    except ValueError:
        dns_fn = resolver or default_dns_resolver
        raw_ips = await dns_fn(hostname, port)
        parsed_ips: list[IPAddress] = []
        for raw_ip in raw_ips:
            try:
                parsed_ips.append(ipaddress.ip_address(raw_ip))
            except ValueError as exc:
                raise DNSResolutionError(f"Resolver returned invalid IP: {raw_ip}") from exc
    else:
        parsed_ips = [literal_ip]

    if not parsed_ips:
        raise DNSResolutionError(f"No IP addresses resolved for {hostname}")

    # Reject if ANY resolved address is prohibited (prevents round-robin SSRF bypasses).
    if not allow_private_targets:
        for ip_addr in parsed_ips:
            if _is_blocked_ip(ip_addr):
                raise SSRFError(f"Resolved IP {ip_addr} is blocked by SSRF policy")

    pinned_ip = str(parsed_ips[0])
    host_header = _build_host_header(hostname, scheme, port)
    pinned_netloc = f"{_format_host_for_url(pinned_ip)}:{port}"
    pinned_url = urlunsplit((scheme, pinned_netloc, parsed.path or "/", parsed.query, ""))

    return ValidatedTarget(
        original_url=cleaned,
        pinned_url=pinned_url,
        hostname=hostname,
        host_header=host_header,
        pinned_ip=pinned_ip,
        scheme=scheme,
        port=port,
    )
