import json
import logging

from app.core.logging import JsonFormatter


def test_json_formatter_redacts_sensitive_fields() -> None:
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="scoutradar.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="Request received",
        args=(),
        exc_info=None,
    )
    record.authorization = "Bearer super-secret-jwt"
    record.headers = {"Authorization": "Bearer nested-secret", "User-Agent": "ScoutRadar"}

    payload = json.loads(formatter.format(record))

    assert payload["level"] == "INFO"
    assert payload["message"] == "Request received"
    assert payload["extra"]["authorization"] == "[REDACTED]"
    assert payload["extra"]["headers"]["Authorization"] == "[REDACTED]"
    assert payload["extra"]["headers"]["User-Agent"] == "ScoutRadar"
