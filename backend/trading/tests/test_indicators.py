from datetime import datetime, timedelta, timezone

import numpy as np

from trading.patterns.indicators import (
    detect_golden_cross,
    detect_macd_bullish_cross,
    detect_price_above_ma,
    price_above_ma_key,
)


def _series(n=250, start=100.0):
    bars = []
    ts = datetime(2020, 1, 1, tzinfo=timezone.utc)
    # long down then up to force a golden cross eventually
    prices = np.concatenate(
        [
            np.linspace(start, start * 0.7, 120),
            np.linspace(start * 0.7, start * 1.4, n - 120),
        ]
    )
    for i, px in enumerate(prices):
        bars.append(
            {
                "ts": ts + timedelta(hours=4 * i),
                "open": float(px),
                "high": float(px) * 1.01,
                "low": float(px) * 0.99,
                "close": float(px),
                "volume": 1,
            }
        )
    return bars


def test_golden_cross_detects_or_empty_safely():
    hits = detect_golden_cross(_series())
    assert isinstance(hits, list)
    for h in hits:
        assert h.key == "golden_cross"
        assert "fast_sma" in h.measurements


def test_macd_runs():
    hits = detect_macd_bullish_cross(_series(300))
    assert isinstance(hits, list)


def test_price_above_ma_cross_and_labels_length():
    # Drop below a short MA then recover so a cross-above fires
    bars = []
    ts = datetime(2021, 1, 1, tzinfo=timezone.utc)
    prices = list(np.linspace(100, 120, 30)) + list(np.linspace(120, 90, 20)) + list(
        np.linspace(90, 130, 40)
    )
    for i, px in enumerate(prices):
        bars.append(
            {
                "ts": ts + timedelta(hours=4 * i),
                "open": float(px),
                "high": float(px) * 1.01,
                "low": float(px) * 0.99,
                "close": float(px),
                "volume": 1,
            }
        )
    hits = detect_price_above_ma(bars, {"period": 20})
    assert isinstance(hits, list)
    assert all(h.key == price_above_ma_key(20) for h in hits)
    assert all(h.measurements["period"] == 20 for h in hits)
    assert all(h.measurements["family"] == "price_above_ma" for h in hits)
    # Separate lengths are different tests
    hits50 = detect_price_above_ma(bars, {"period": 50})
    assert all(h.key == price_above_ma_key(50) for h in hits50)
