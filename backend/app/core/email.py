import asyncio
import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage as StdEmailMessage
from typing import Protocol

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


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


class SMTPEmailSender:
    """Free SMTP sender using Python stdlib (Gmail App Password, Mailpit, Brevo, etc.)."""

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
    if cfg.email_provider == "smtp" and cfg.smtp_host:
        return SMTPEmailSender(
            host=cfg.smtp_host,
            port=cfg.smtp_port,
            from_address=cfg.email_from,
            username=cfg.smtp_username,
            password=cfg.smtp_password,
            use_tls=cfg.smtp_use_tls,
        )
    if cfg.email_provider == "smtp" and not cfg.smtp_host:
        logger.warning("EMAIL_PROVIDER=smtp but SMTP_HOST is empty; falling back to console sender")
    return ConsoleEmailSender()
