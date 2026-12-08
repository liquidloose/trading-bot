from datetime import datetime, timezone

from trading.management.commands.import_bars import _parse_dt
from trading.services.timeframes import recent_window_start, timeframe_seconds


def test_recent_window_start_for_4h_limit():
    end = datetime(2024, 6, 1, tzinfo=timezone.utc)
    start = recent_window_start(timeframe="4h", limit=10, end=end)
    assert (end - start).total_seconds() == 10 * timeframe_seconds("4h")


def test_parse_dt_accepts_date_and_z():
    assert _parse_dt("2024-01-01").year == 2024
    assert _parse_dt("2024-01-01T12:00:00Z").hour == 12
    assert _parse_dt(None) is None
