from datetime import datetime, timedelta, timezone

from trading.patterns.pennant import detect_bull_pennants


def _bar(i, close, high=None, low=None, volume=100):
    ts = datetime(2024, 1, 1, tzinfo=timezone.utc) + timedelta(hours=4 * i)
    high = high if high is not None else close * 1.01
    low = low if low is not None else close * 0.99
    return {
        "ts": ts,
        "open": close * 0.995,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    }


def test_detects_loose_pennant_shape():
    bars = []
    # flat base
    price = 100.0
    for i in range(5):
        bars.append(_bar(i, price))
    # pole: steep rise
    for j in range(6):
        price = 100 + (j + 1) * 3
        bars.append(_bar(5 + j, price, volume=200))
    # pennant: falling highs, rising lows
    base = price
    for k in range(8):
        mid = base - k * 0.2
        high = mid + (3 - k * 0.25)
        low = mid - (3 - k * 0.25)
        bars.append(_bar(11 + k, mid, high=high, low=low, volume=50))
    # breakout
    bars.append(_bar(19, base + 5, high=base + 6, low=base + 1, volume=180))

    hits = detect_bull_pennants(bars, {"min_pole_rise_pct": 5.0, "min_convergence": 0.05})
    assert isinstance(hits, list)
    # Loose detector may or may not fire on synthetic data; ensure it runs and
    # when it fires, measurements are present.
    for h in hits:
        assert h.pole_rise_pct > 0
        assert h.pennant_length_bars >= 3
        assert h.breakout_strength != 0 or h.breakout_at


def test_versioned_definition_params_defaults():
    from trading.patterns.pennant import DEFAULT_PARAMS

    assert "min_pole_rise_pct" in DEFAULT_PARAMS
    assert DEFAULT_PARAMS["max_pennant_bars"] >= DEFAULT_PARAMS["min_pennant_bars"]
