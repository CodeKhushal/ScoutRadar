from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.pagination import PaginationParams
from app.modules.auth.models import User
from app.modules.notifications.models import (
    Notification,
    NotificationChannel,
    NotificationEventType,
    NotificationStatus,
)
from app.modules.notifications.sender import ConsoleNotificationSender, NotificationSender
from app.modules.workspaces.models import WorkspaceMember


def build_dedupe_key(
    *,
    incident_id: UUID,
    event_type: NotificationEventType,
    channel: NotificationChannel,
    user_id: UUID,
) -> str:
    return f"incident:{incident_id}:{event_type.value.lower()}:{channel.value.lower()}:{user_id}"


async def create_incident_notifications(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    incident_id: UUID,
    event_type: NotificationEventType,
    message: str,
    email_sender: NotificationSender | None = None,
) -> int:
    """Create deduplicated IN_APP notifications (and optional console email dispatch)."""
    stmt = (
        select(User.id, User.email)
        .join(WorkspaceMember, WorkspaceMember.user_id == User.id)
        .where(
            WorkspaceMember.workspace_id == workspace_id,
            User.is_active.is_(True),
        )
    )
    recipients = (await db.execute(stmt)).all()
    if not recipients:
        return 0

    now = datetime.now(tz=UTC)
    sender = email_sender or ConsoleNotificationSender()
    created_count = 0

    for user_id, email in recipients:
        dedupe_key = build_dedupe_key(
            incident_id=incident_id,
            event_type=event_type,
            channel=NotificationChannel.IN_APP,
            user_id=user_id,
        )
        insert_stmt = (
            pg_insert(Notification)
            .values(
                id=uuid4(),
                workspace_id=workspace_id,
                user_id=user_id,
                incident_id=incident_id,
                channel=NotificationChannel.IN_APP.value,
                event_type=event_type.value,
                status=NotificationStatus.SENT.value,
                dedupe_key=dedupe_key,
                message=message,
                sent_at=now,
            )
            .on_conflict_do_nothing(index_elements=["dedupe_key"])
            .returning(Notification.id)
        )
        inserted = (await db.execute(insert_stmt)).scalar_one_or_none()
        if inserted is not None:
            created_count += 1
            # Lightweight MVP hook for email delivery adapter (non-blocking log in console mode).
            await sender.send(
                Notification(
                    id=inserted,
                    workspace_id=workspace_id,
                    user_id=user_id,
                    incident_id=incident_id,
                    channel=NotificationChannel.EMAIL.value,
                    event_type=event_type.value,
                    status=NotificationStatus.SENT.value,
                    dedupe_key=dedupe_key,
                    message=message,
                ),
                email,
            )

    return created_count


async def list_notifications(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    user_id: UUID,
    pagination: PaginationParams,
    unread_only: bool = False,
) -> tuple[list[Notification], int]:
    conditions = [
        Notification.workspace_id == workspace_id,
        Notification.user_id == user_id,
    ]
    if unread_only:
        conditions.append(Notification.read_at.is_(None))

    count_stmt = select(func.count(Notification.id)).where(*conditions)
    total = int((await db.execute(count_stmt)).scalar_one())

    stmt = (
        select(Notification)
        .where(*conditions)
        .order_by(Notification.created_at.desc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
    )
    items = list((await db.execute(stmt)).scalars().all())
    return items, total


async def mark_notification_read(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    user_id: UUID,
    notification_id: UUID,
) -> Notification:
    stmt = select(Notification).where(
        Notification.id == notification_id,
        Notification.workspace_id == workspace_id,
        Notification.user_id == user_id,
    )
    notification = (await db.execute(stmt)).scalar_one_or_none()
    if notification is None:
        raise NotFoundError("Notification not found", code="NOTIFICATION_NOT_FOUND")

    if notification.read_at is None:
        notification.read_at = datetime.now(tz=UTC)
        await db.commit()
        await db.refresh(notification)
    return notification
