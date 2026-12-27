from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class MonitorMetricsRead(BaseModel):
    monitor_id: UUID
    range: str
    from_at: datetime
    to_at: datetime
    total_checks: int
    healthy_checks: int
    failed_checks: int
    uptime_percentage: float | None
    error_rate_percentage: float | None
    avg_response_time_ms: float | None
    min_response_time_ms: float | None
    max_response_time_ms: float | None
    p95_response_time_ms: float | None
    status_breakdown: dict[str, int]


class DashboardSummaryRead(BaseModel):
    range: str
    from_at: datetime
    to_at: datetime
    total_monitors: int
    active_monitors: int
    paused_monitors: int
    healthy_monitors: int
    unhealthy_monitors: int
    pending_monitors: int
    open_incidents: int
    acknowledged_incidents: int
    active_incidents: int
    total_checks: int
    overall_uptime_percentage: float | None


class UptimeTrendPoint(BaseModel):
    timestamp: datetime
    total_checks: int
    healthy_checks: int
    failed_checks: int
    uptime_percentage: float | None


class UptimeTrendRead(BaseModel):
    monitor_id: UUID | None
    range: str
    bucket: str
    from_at: datetime
    to_at: datetime
    points: list[UptimeTrendPoint]


class PerformanceTrendPoint(BaseModel):
    timestamp: datetime
    total_checks: int
    failed_checks: int
    error_rate_percentage: float | None
    avg_response_time_ms: float | None
    p95_response_time_ms: float | None


class PerformanceTrendRead(BaseModel):
    monitor_id: UUID | None
    range: str
    bucket: str
    from_at: datetime
    to_at: datetime
    points: list[PerformanceTrendPoint]
