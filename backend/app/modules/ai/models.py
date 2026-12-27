from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, TimestampMixin, UUIDPrimaryKeyMixin


class InvestigationStatus(StrEnum):
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class EvidenceType(StrEnum):
    CHECK_RESULT = "CHECK_RESULT"
    INCIDENT_EVENT = "INCIDENT_EVENT"
    RUNBOOK_CHUNK = "RUNBOOK_CHUNK"
    METRIC_SUMMARY = "METRIC_SUMMARY"


class Runbook(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "runbooks"
    __table_args__ = (
        Index("ix_runbooks_workspace_updated_at", "workspace_id", text("updated_at DESC")),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    tags: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    created_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    chunks: Mapped[list["RunbookChunk"]] = relationship(
        back_populates="runbook",
        cascade="all, delete-orphan",
        order_by="RunbookChunk.chunk_index",
    )


class RunbookChunk(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "runbook_chunks"
    __table_args__ = (
        Index("ix_runbook_chunks_workspace_id", "workspace_id"),
        Index("ix_runbook_chunks_runbook_index", "runbook_id", "chunk_index"),
    )

    runbook_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("runbooks.id", ondelete="CASCADE"),
        nullable=False,
    )
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # Stored as JSONB list of floats for portability across Postgres setups (no pgvector required).
    embedding: Mapped[list[float]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    embedding_provider: Mapped[str] = mapped_column(String(40), nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    runbook: Mapped[Runbook] = relationship(back_populates="chunks")


class AIInvestigation(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "ai_investigations"
    __table_args__ = (
        CheckConstraint("status IN ('COMPLETED', 'FAILED')", name="valid_status"),
        Index(
            "ix_ai_investigations_incident_created_at",
            "incident_id",
            text("created_at DESC"),
        ),
        Index("ix_ai_investigations_workspace_id", "workspace_id"),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    )
    incident_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("incidents.id", ondelete="CASCADE"),
        nullable=False,
    )
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    prompt_question: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=InvestigationStatus.COMPLETED.value
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    confirmed_observations: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    hypotheses: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    suggested_steps: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    missing_information: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    cited_evidence_refs: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    raw_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    evidence: Mapped[list["AIInvestigationEvidence"]] = relationship(
        back_populates="investigation",
        cascade="all, delete-orphan",
        order_by="AIInvestigationEvidence.ref_id",
    )


class AIInvestigationEvidence(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "ai_investigation_evidence"
    __table_args__ = (
        CheckConstraint(
            "evidence_type IN "
            "('CHECK_RESULT', 'INCIDENT_EVENT', 'RUNBOOK_CHUNK', 'METRIC_SUMMARY')",
            name="valid_evidence_type",
        ),
        Index("ix_ai_investigation_evidence_investigation_id", "investigation_id"),
    )

    investigation_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("ai_investigations.id", ondelete="CASCADE"),
        nullable=False,
    )
    ref_id: Mapped[str] = mapped_column(String(40), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(30), nullable=False)
    source_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    relevance_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    investigation: Mapped[AIInvestigation] = relationship(back_populates="evidence")
