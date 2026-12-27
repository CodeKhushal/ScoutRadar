import asyncio
import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage as StdEmailMessage
from typing import Protocol

import httpx

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

BREVO_EMAIL_URL = "https://api.brevo.com/v3/smtp/email"


@dataclass(frozen=True)
class OutboundEmail:
    to: str
    subject: str
    text_body: str


class EmailSender(Protocol):
    async def send(self, message: OutboundEmail) -> None: ...


class ConsoleEmailSender:
    """Zero-cost development sender that logs outbound emails to stdout."""

    async def send(self, message: OutboundEmail) -> None:
        logger.info(
            "Outbound email dispatched (console provider)",
            extra={
                "to": message.to,
                "subject": message.subject,
                "body": message.text_body,
            },
        )


class BrevoEmailSender:
    """Free HTTPS email sender via Brevo API (works on Render Free where SMTP is blocked)."""

    def __init__(
        self,
        *,
        api_key: str,
        from_address: str,
        from_name: str = "ScoutRadar",
        timeout_seconds: int = 15,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.from_address = from_address
        self.from_name = from_name
        self.timeout_seconds = timeout_seconds
        self.transport = transport

    async def send(self, message: OutboundEmail) -> None:
        headers = {
            "api-key": self.api_key,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        payload = {
            "sender": {"name": self.from_name, "email": self.from_address},
            "to": [{"email": message.to}],
            "subject": message.subject,
            "textContent": message.text_body,
        }
        async with httpx.AsyncClient(
            timeout=self.timeout_seconds, transport=self.transport
        ) as client:
            resp = await client.post(BREVO_EMAIL_URL, headers=headers, json=payload)
        if resp.status_code >= 400:
            raise RuntimeError(f"Brevo API error ({resp.status_code}): {resp.text[:300]}")


class SMTPEmailSender:
    """Free SMTP sender using Python stdlib (local Mailpit, Gmail App Password, etc.)."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        from_address: str,
        username: str = "",
        password: str = "",
        use_tls: bool = True,
    ) -> None:
        self.host = host
        self.port = port
        self.from_address = from_address
        self.username = username
        self.password = password
        self.use_tls = use_tls

    def _send_sync(self, message: OutboundEmail) -> None:
        mime = StdEmailMessage()
        mime["From"] = self.from_address
        mime["To"] = message.to
        mime["Subject"] = message.subject
        mime.set_content(message.text_body)

        with smtplib.SMTP(self.host, self.port, timeout=15) as smtp:
            smtp.ehlo()
            if self.use_tls:
                smtp.starttls()
                smtp.ehlo()
            if self.username and self.password:
                smtp.login(self.username, self.password)
            smtp.send_message(mime)

    async def send(self, message: OutboundEmail) -> None:
        await asyncio.to_thread(self._send_sync, message)


def get_email_sender(settings: Settings | None = None) -> EmailSender:
    cfg = settings or get_settings()
    if cfg.email_provider == "brevo":
        if cfg.brevo_api_key:
            return BrevoEmailSender(
                api_key=cfg.brevo_api_key,
                from_address=cfg.email_from,
                from_name=cfg.email_from_name,
            )
        logger.warning(
            "EMAIL_PROVIDER=brevo but BREVO_API_KEY is empty; falling back to console sender"
        )
    if cfg.email_provider == "smtp":
        if cfg.smtp_host:
            return SMTPEmailSender(
                host=cfg.smtp_host,
                port=cfg.smtp_port,
                from_address=cfg.email_from,
                username=cfg.smtp_username,
                password=cfg.smtp_password,
                use_tls=cfg.smtp_use_tls,
            )
        logger.warning("EMAIL_PROVIDER=smtp but SMTP_HOST is empty; falling back to console sender")
    return ConsoleEmailSender()
