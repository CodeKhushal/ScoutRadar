import socket
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urljoin

import httpx

from app.modules.checks.models import CheckStatus
from app.worker.ssrf import (
    DNSResolutionError,
    DNSResolver,
    SSRFError,
    resolve_and_validate_target,
)

MAX_REDIRECTS = 5
REDIRECT_STATUS_CODES = frozenset({301, 302, 303, 307, 308})
MAX_ERROR_MESSAGE_LENGTH = 500
USER_AGENT = "ScoutRadar/0.1 (+https://scoutradar.local)"


@dataclass(frozen=True)
class CheckExecutionResult:
    status: CheckStatus
    http_status_code: int | None
    response_time_ms: float | None
    error_type: str | None
    error_message: str | None
    checked_at: datetime


def _truncate(message: str | None) -> str | None:
    if not message:
        return None
    cleaned = message.strip().replace("\r", " ").replace("\n", " ")
    if len(cleaned) > MAX_ERROR_MESSAGE_LENGTH:
        return cleaned[: MAX_ERROR_MESSAGE_LENGTH - 3] + "..."
    return cleaned


def _is_dns_error(exc: Exception) -> bool:
    current: BaseException | None = exc
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if isinstance(current, socket.gaierror):
            return True
        current = current.__cause__ or current.__context__
    text = str(exc).lower()
    return "name or service not known" in text or "nodename nor servname" in text


async def execute_http_check(
    *,
    target_url: str,
    timeout_seconds: int,
    expected_status_codes: list[int],
    allow_private_targets: bool = False,
    resolver: DNSResolver | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> CheckExecutionResult:
    """Execute an SSRF-guarded async HTTP GET check and classify the result."""
    checked_at = datetime.now(tz=UTC)
    expected = set(expected_status_codes)
    current_url = target_url
    deadline = time.monotonic() + timeout_seconds

    client_kwargs: dict[str, object] = {
        "follow_redirects": False,
        "verify": True,
    }
    if transport is not None:
        client_kwargs["transport"] = transport

    try:
        async with httpx.AsyncClient(**client_kwargs) as client:  # type: ignore[arg-type]
            for hop in range(MAX_REDIRECTS + 1):
                validated = await resolve_and_validate_target(
                    current_url,
                    allow_private_targets=allow_private_targets,
                    resolver=resolver,
                )

                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return CheckExecutionResult(
                        status=CheckStatus.TIMEOUT,
                        http_status_code=None,
                        response_time_ms=None,
                        error_type="TimeoutExpired",
                        error_message=_truncate(
                            f"Request exceeded {timeout_seconds}s total timeout"
                        ),
                        checked_at=checked_at,
                    )

                headers = {
                    "Host": validated.host_header,
                    "User-Agent": USER_AGENT,
                }
                extensions: dict[str, object] = {}
                if validated.scheme == "https":
                    extensions["sni_hostname"] = validated.hostname

                start = time.monotonic()
                response = await client.get(
                    validated.pinned_url,
                    headers=headers,
                    extensions=extensions,
                    timeout=httpx.Timeout(remaining),
                )
                elapsed_ms = round((time.monotonic() - start) * 1000.0, 2)

                if response.status_code in REDIRECT_STATUS_CODES:
                    location = response.headers.get("location")
                    if not location:
                        break
                    if hop >= MAX_REDIRECTS:
                        return CheckExecutionResult(
                            status=CheckStatus.CONNECTION_ERROR,
                            http_status_code=response.status_code,
                            response_time_ms=None,
                            error_type="TooManyRedirects",
                            error_message=_truncate(f"Exceeded {MAX_REDIRECTS} redirects"),
                            checked_at=checked_at,
                        )
                    current_url = urljoin(validated.original_url, location)
                    continue

                if response.status_code in expected:
                    return CheckExecutionResult(
                        status=CheckStatus.HEALTHY,
                        http_status_code=response.status_code,
                        response_time_ms=elapsed_ms,
                        error_type=None,
                        error_message=None,
                        checked_at=checked_at,
                    )

                return CheckExecutionResult(
                    status=CheckStatus.UNHEALTHY,
                    http_status_code=response.status_code,
                    response_time_ms=elapsed_ms,
                    error_type="UnexpectedStatus",
                    error_message=_truncate(
                        f"Expected status in {sorted(expected)}, received {response.status_code}"
                    ),
                    checked_at=checked_at,
                )

            # Redirect status without Location header falls through here.
            return CheckExecutionResult(
                status=CheckStatus.UNHEALTHY,
                http_status_code=response.status_code,
                response_time_ms=elapsed_ms,
                error_type="UnexpectedStatus",
                error_message=_truncate(
                    f"Redirect status {response.status_code} missing Location header"
                ),
                checked_at=checked_at,
            )

    except SSRFError as exc:
        return CheckExecutionResult(
            status=CheckStatus.CONNECTION_ERROR,
            http_status_code=None,
            response_time_ms=None,
            error_type="SSRFBlocked",
            error_message=_truncate(str(exc)),
            checked_at=checked_at,
        )
    except DNSResolutionError as exc:
        return CheckExecutionResult(
            status=CheckStatus.DNS_ERROR,
            http_status_code=None,
            response_time_ms=None,
            error_type="DNSResolutionError",
            error_message=_truncate(str(exc)),
            checked_at=checked_at,
        )
    except httpx.TimeoutException as exc:
        return CheckExecutionResult(
            status=CheckStatus.TIMEOUT,
            http_status_code=None,
            response_time_ms=None,
            error_type=type(exc).__name__,
            error_message=_truncate(str(exc) or f"Request timed out after {timeout_seconds}s"),
            checked_at=checked_at,
        )
    except httpx.RequestError as exc:
        if _is_dns_error(exc):
            return CheckExecutionResult(
                status=CheckStatus.DNS_ERROR,
                http_status_code=None,
                response_time_ms=None,
                error_type="DNSResolutionError",
                error_message=_truncate(str(exc)),
                checked_at=checked_at,
            )
        return CheckExecutionResult(
            status=CheckStatus.CONNECTION_ERROR,
            http_status_code=None,
            response_time_ms=None,
            error_type=type(exc).__name__,
            error_message=_truncate(str(exc)),
            checked_at=checked_at,
        )
    except Exception as exc:
        return CheckExecutionResult(
            status=CheckStatus.CONNECTION_ERROR,
            http_status_code=None,
            response_time_ms=None,
            error_type=type(exc).__name__,
            error_message=_truncate(str(exc)),
            checked_at=checked_at,
        )
