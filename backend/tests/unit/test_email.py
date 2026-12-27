import json

import httpx
import pytest

from app.core.config import Settings
from app.core.email import (
    BREVO_EMAIL_URL,
    BrevoEmailSender,
    ConsoleEmailSender,
    OutboundEmail,
    SMTPEmailSender,
    get_email_sender,
)


async def test_brevo_email_sender_posts_expected_payload() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["api_key"] = request.headers.get("api-key")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(201, json={"messageId": "<msg-1>"})

    sender = BrevoEmailSender(
        api_key="xkeysib-test-key",
        from_address="founder@example.com",
        from_name="ScoutRadar",
        transport=httpx.MockTransport(handler),
    )
    await sender.send(
        OutboundEmail(
            to="user@example.com",
            subject="Verify your ScoutRadar email",
            text_body="Your code is 123456",
        )
    )

    assert captured["url"] == BREVO_EMAIL_URL
    assert captured["api_key"] == "xkeysib-test-key"
    assert captured["body"] == {
        "sender": {"name": "ScoutRadar", "email": "founder@example.com"},
        "to": [{"email": "user@example.com"}],
        "subject": "Verify your ScoutRadar email",
        "textContent": "Your code is 123456",
    }


async def test_brevo_email_sender_raises_on_api_error() -> None:
    sender = BrevoEmailSender(
        api_key="bad-key",
        from_address="founder@example.com",
        transport=httpx.MockTransport(
            lambda _r: httpx.Response(401, json={"message": "Key not found"})
        ),
    )
    with pytest.raises(RuntimeError, match="Brevo API error \\(401\\)"):
        await sender.send(OutboundEmail(to="u@example.com", subject="Hi", text_body="Body"))


def test_get_email_sender_selects_expected_adapter() -> None:
    brevo_cfg = Settings(email_provider="brevo", brevo_api_key="xkeysib-123")
    assert isinstance(get_email_sender(brevo_cfg), BrevoEmailSender)

    brevo_missing_cfg = Settings(email_provider="brevo", brevo_api_key="")
    assert isinstance(get_email_sender(brevo_missing_cfg), ConsoleEmailSender)

    smtp_cfg = Settings(email_provider="smtp", smtp_host="smtp.example.com")
    assert isinstance(get_email_sender(smtp_cfg), SMTPEmailSender)

    console_cfg = Settings(email_provider="console")
    assert isinstance(get_email_sender(console_cfg), ConsoleEmailSender)
