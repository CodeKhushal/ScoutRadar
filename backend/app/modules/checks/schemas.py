from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class CheckResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    monitor_id: UUID
    status: str
    http_status_code: int | None
    response_time_ms: float | None
    error_type: str | None
    error_message: str | None
    checked_at: datetime
    created_at: datetime


class MonitorStatusRead(BaseModel):
    monitor_id: UUID
    name: str
    is_active: bool
    last_status: str | None
    last_checked_at: datetime | None
    next_check_at: datetime
    consecutive_failures: int
    consecutive_successes: int
    latest_http_status_code: int | None
    latest_response_time_ms: float | None
    active_incident_id: UUID | None
