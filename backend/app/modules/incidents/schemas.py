from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class IncidentEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    event_type: str
    description: str
    metadata: dict[str, Any]
    created_at: datetime

    @classmethod
    def from_orm_event(cls, event: Any) -> "IncidentEventRead":
        return cls(
            id=event.id,
            incident_id=event.incident_id,
            event_type=event.event_type,
            description=event.description,
            metadata=event.event_metadata or {},
            created_at=event.created_at,
        )


class IncidentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    monitor_id: UUID
    title: str
    description: str | None
    severity: str
    status: str
    started_at: datetime
    acknowledged_at: datetime | None
    acknowledged_by: UUID | None
    resolved_at: datetime | None
    resolved_by: UUID | None
    last_error_type: str | None
    last_error_message: str | None
    created_at: datetime
    updated_at: datetime


class IncidentDetailRead(IncidentRead):
    events: list[IncidentEventRead]
