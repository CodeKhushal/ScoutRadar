import logging
from typing import Protocol

from app.modules.notifications.models import Notification

logger = logging.getLogger(__name__)


class NotificationSender(Protocol):
    """Pluggable delivery interface for outbound notification channels (email, Slack, etc.)."""

    async def send(self, notification: Notification, recipient_email: str) -> bool: ...


class ConsoleNotificationSender:
    """MVP email adapter that logs notification delivery metadata without secrets."""

    async def send(self, notification: Notification, recipient_email: str) -> bool:
        logger.info(
            "Email notification dispatched (console adapter)",
            extra={
                "notification_id": str(notification.id),
                "workspace_id": str(notification.workspace_id),
                "event_type": notification.event_type,
                "recipient": recipient_email,
            },
        )
        return True
