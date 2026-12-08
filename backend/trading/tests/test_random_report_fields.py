"""Per-period Random report fields from study helpers."""

from datetime import datetime, timedelta, timezone

from trading.backtest.study import _random_report_fields


def _bars(n: int, start_price: float = 100.0):
    out = []
    ts0 = datetime(2020, 1, 1, tzinfo=timezone.utc)
    for i in range(n):
        px = start_price + i * 0.1
        out.append(
            {
                "ts": ts0 + timedelta(hours=4 * i),
                "open": px,
                "high": px + 1,
                "low": px - 1,
                "close": px,
                "volume": 1.0,
                "source": "test",
                "era": "test",
            }
        )
    return out


def test_random_report_fields_writes_new_and_legacy_keys():
    tuning = _bars(80)
    held = _bars(40, start_price=120.0)
    fields = _random_report_fields(tuning, held, forward_bars=12)
    assert "random_tuning" in fields
    assert "random_held_out" in fields
    assert fields["random_baseline_tuning"] is fields["random_tuning"]
    assert fields["random_baseline_held_out"] is fields["random_held_out"]
    assert fields["random_tuning"]["n"] > 0
    assert fields["random_held_out"]["n"] > 0
    # Distinct periods should not be forced to identical averages
    assert isinstance(fields["random_tuning"]["avg_net_pct"], float)
    assert isinstance(fields["random_held_out"]["avg_net_pct"], float)
