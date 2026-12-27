import ipaddress
from urllib.parse import urlsplit

ALLOWED_SCHEMES = frozenset({"http", "https"})
ALLOWED_PORTS = frozenset({80, 443})
BLOCKED_HOSTNAMES = frozenset({"localhost", "localhost.localdomain"})


def _is_blocked_ip(addr: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped
    return (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
    )


def validate_monitor_url(url: str, *, allow_private_targets: bool = False) -> str:
    """Validate a user-supplied target URL at API ingress (early SSRF check).

    Full DNS resolution, IP pinning, and redirect-hop revalidation also run
    inside the monitoring worker immediately prior to every outbound request.
    """
    cleaned = url.strip()
    if len(cleaned) > 2048:
        raise ValueError("Target URL must be at most 2048 characters")

    parsed = urlsplit(cleaned)
    scheme = parsed.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise ValueError("Target URL must use http or https scheme")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Target URL must not contain embedded credentials")
    if not parsed.hostname:
        raise ValueError("Target URL must include a valid hostname")

    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Target URL contains an invalid port") from exc

    if not allow_private_targets and port is not None and port not in ALLOWED_PORTS:
        raise ValueError("Target URL port must be 80 or 443")

    hostname = parsed.hostname.lower().rstrip(".")
    if not allow_private_targets:
        if hostname in BLOCKED_HOSTNAMES or hostname.endswith(".localhost"):
            raise ValueError("Target URL must not point to localhost")
        try:
            ip_addr = ipaddress.ip_address(hostname)
        except ValueError:
            # Domain name — DNS resolution validation happens in the worker before connect.
            pass
        else:
            if _is_blocked_ip(ip_addr):
                raise ValueError("Target URL must not point to a private or reserved IP address")

    return cleaned
