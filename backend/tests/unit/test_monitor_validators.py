import pytest

from app.modules.monitors.validators import validate_monitor_url


@pytest.mark.parametrize(
    "url",
    [
        "https://api.example.com/health",
        "http://status.example.org:80/ping",
        "https://status.example.org:443/v1/health?verbose=1",
    ],
)
def test_valid_public_urls_accepted(url: str) -> None:
    assert validate_monitor_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com/file",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "https://user:pass@example.com/health",
        "https://api.example.com:8080/health",
        "http://localhost/health",
        "http://api.localhost/health",
        "http://127.0.0.1/health",
        "http://10.0.0.5/internal",
        "http://172.16.0.1/internal",
        "http://192.168.1.10/router",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/health",
        "http://[::ffff:127.0.0.1]/health",
        "http://0.0.0.0/health",
    ],
)
def test_unsafe_or_invalid_urls_rejected(url: str) -> None:
    with pytest.raises(ValueError):
        validate_monitor_url(url, allow_private_targets=False)


def test_private_target_allowed_only_when_explicitly_enabled() -> None:
    url = "http://127.0.0.1:8081/health"
    assert validate_monitor_url(url, allow_private_targets=True) == url
