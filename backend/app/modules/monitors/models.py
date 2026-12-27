from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Monitor(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "monitors"
    __table_args__ = (
        CheckConstraint(
            "check_interval_seconds >= 30 AND check_interval_seconds <= 3600",
            name="interval_range",
        ),
        CheckConstraint(
            "timeout_seconds >= 1 AND timeout_seconds <= 30",
            name="timeout_range",
        ),
        CheckConstraint(
            "failure_threshold >= 1 AND failure_threshold <= 20",
            name="failure_threshold_range",
        ),
        CheckConstraint(
            "recovery_threshold >= 1 AND recovery_threshold <= 20",
            name="recovery_threshold_range",
        ),
        CheckConstraint("http_method = 'GET'", name="supported_method"),
        Index("ix_monitors_workspace_created_at", "workspace_id", text("created_at DESC")),
        Index(
            "ix_monitors_due_active",
            "next_check_at",
            postgresql_where=text("is_active = true"),
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    http_method: Mapped[str] = mapped_column(
        String(10), nullable=False, default="GET", server_default="GET"
    )
    check_interval_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=60, server_default="60"
    )
    timeout_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10, server_default="10"
    )
    expected_status_codes: Mapped[list[int]] = mapped_column(
        JSONB,
        nullable=False,
        default=lambda: [200],
        server_default=text("'[200]'::jsonb"),
    )
    failure_threshold: Mapped[int] = mapped_column(
        Integer, nullable=False, default=3, server_default="3"
    )
    recovery_threshold: Mapped[int] = mapped_column(
        Integer, nullable=False, default=2, server_default="2"
    )
    consecutive_failures: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    consecutive_successes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    last_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_check_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    locked_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
