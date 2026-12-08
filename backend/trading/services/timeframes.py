"""Shared timeframe helpers."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

SECONDS = {"1m": 60, "1h": 3600, "4h": 14400, "1d": 86400}


def timeframe_seconds(timeframe: str) -> int:
    if timeframe not in SECONDS:
        raise ValueError(f"unsupported timeframe {timeframe}")
    return SECONDS[timeframe]


def recent_window_start(
    *,
    timeframe: str,
    limit: int,
    end: datetime | None = None,
) -> datetime:
    """Start timestamp so a forward fetch of ``limit`` bars ends near ``end``."""
    end = end or datetime.now(tz=timezone.utc)
    return end - timedelta(seconds=timeframe_seconds(timeframe) * limit)
