from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    user_id: UUID
    incident_id: UUID | None
    channel: str
    event_type: str
    status: str
    message: str
    read_at: datetime | None
    sent_at: datetime | None
    created_at: datetime
