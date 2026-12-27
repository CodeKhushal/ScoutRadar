from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import get_settings
from app.modules.monitors.validators import validate_monitor_url


def _validate_status_codes(codes: list[int]) -> list[int]:
    if not codes:
        raise ValueError("expected_status_codes must contain at least one HTTP status code")
    if len(codes) > 20:
        raise ValueError("expected_status_codes may contain at most 20 codes")
    for code in codes:
        if not (100 <= code <= 599):
            raise ValueError("HTTP status codes must be between 100 and 599")
    return sorted(set(codes))


class MonitorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    target_url: str = Field(min_length=8, max_length=2048)
    http_method: Literal["GET"] = "GET"
    check_interval_seconds: int = Field(default=60, ge=30, le=3600)
    timeout_seconds: int = Field(default=10, ge=1, le=30)
    expected_status_codes: list[int] = Field(default_factory=lambda: [200])
    failure_threshold: int = Field(default=3, ge=1, le=20)
    recovery_threshold: int = Field(default=2, ge=1, le=20)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Monitor name cannot be blank")
        return cleaned

    @field_validator("target_url")
    @classmethod
    def check_target_url(cls, value: str) -> str:
        settings = get_settings()
        return validate_monitor_url(
            value, allow_private_targets=settings.allow_private_network_targets
        )

    @field_validator("expected_status_codes")
    @classmethod
    def check_status_codes(cls, value: list[int]) -> list[int]:
        return _validate_status_codes(value)


class MonitorUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    target_url: str | None = Field(default=None, min_length=8, max_length=2048)
    check_interval_seconds: int | None = Field(default=None, ge=30, le=3600)
    timeout_seconds: int | None = Field(default=None, ge=1, le=30)
    expected_status_codes: list[int] | None = None
    failure_threshold: int | None = Field(default=None, ge=1, le=20)
    recovery_threshold: int | None = Field(default=None, ge=1, le=20)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Monitor name cannot be blank")
        return cleaned

    @field_validator("target_url")
    @classmethod
    def check_target_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        settings = get_settings()
        return validate_monitor_url(
            value, allow_private_targets=settings.allow_private_network_targets
        )

    @field_validator("expected_status_codes")
    @classmethod
    def check_status_codes(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return None
        return _validate_status_codes(value)


class MonitorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    name: str
    description: str | None
    target_url: str
    http_method: str
    check_interval_seconds: int
    timeout_seconds: int
    expected_status_codes: list[int]
    failure_threshold: int
    recovery_threshold: int
    consecutive_failures: int
    consecutive_successes: int
    is_active: bool
    last_status: str | None
    last_checked_at: datetime | None
    next_check_at: datetime
    created_at: datetime
    updated_at: datetime
