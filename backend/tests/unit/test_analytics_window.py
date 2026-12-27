from datetime import UTC, datetime, timedelta

import pytest

from app.core.exceptions import BadRequestError
from app.modules.analytics.service import resolve_time_window


def test_resolve_time_window_presets_and_buckets() -> None:
    now = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)

    label, start, end, bucket = resolve_time_window(range_preset="1h", now=now)
    assert label == "1h"
    assert end - start == timedelta(hours=1)
    assert bucket == "minute"

    label, start, end, bucket = resolve_time_window(range_preset="6h", now=now)
    assert label == "6h"
    assert end - start == timedelta(hours=6)
    assert bucket == "hour"

    label, start, end, bucket = resolve_time_window(range_preset="24h", now=now)
    assert label == "24h"
    assert end - start == timedelta(hours=24)
    assert bucket == "hour"

    label, start, end, bucket = resolve_time_window(range_preset="7d", now=now)
    assert label == "7d"
    assert end - start == timedelta(days=7)
    assert bucket == "day"

    label, start, end, bucket = resolve_time_window(range_preset="30d", now=now)
    assert label == "30d"
    assert end - start == timedelta(days=30)
    assert bucket == "day"


def test_resolve_time_window_rejects_invalid_inputs() -> None:
    now = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)
    with pytest.raises(BadRequestError, match="Invalid range"):
        resolve_time_window(range_preset="90d", now=now)

    with pytest.raises(BadRequestError, match="earlier"):
        resolve_time_window(from_dt=now, to_dt=now - timedelta(hours=1))
