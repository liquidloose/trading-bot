from datetime import datetime, timedelta, timezone

from trading.backtest.outcomes import measure_forward, random_baseline, round_trip_cost_pct


def test_round_trip_cost_includes_both_taker_sides():
    # 25 bps * 2 + 5 bps slip = 0.55%
    assert abs(round_trip_cost_pct(25, 5) - 0.55) < 1e-9


def test_measure_forward_applies_fees_and_policies():
    entry = 100.0
    future = []
    ts = datetime(2024, 1, 1, tzinfo=timezone.utc)
    for i in range(12):
        px = 100 + i * 0.5
        future.append(
            {
                "ts": ts + timedelta(hours=4 * i),
                "open": px,
                "high": px + 0.2,
                "low": px - 0.2,
                "close": px,
            }
        )
    normal = measure_forward(entry, future, near_event=False)
    assert normal.net_return_pct < normal.raw_return_pct
    assert normal.policy_halt_net_pct == normal.net_return_pct

    event = measure_forward(entry, future, near_event=True)
    assert event.policy_halt_net_pct is None
    assert abs(event.policy_reduced_net_pct - event.net_return_pct * 0.5) < 1e-9


def test_random_baseline_runs():
    bars = []
    ts = datetime(2024, 1, 1, tzinfo=timezone.utc)
    px = 100.0
    for i in range(100):
        px *= 1.001
        bars.append(
            {
                "ts": ts + timedelta(hours=4 * i),
                "open": px,
                "high": px * 1.01,
                "low": px * 0.99,
                "close": px,
                "volume": 1,
            }
        )
    base = random_baseline(bars, forward_bars=12, n=20, seed=1)
    assert base["n"] == 20
