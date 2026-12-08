"""Phase 1 indicator signals (locked definitions).

Chosen for Phase 1:
- golden cross (50/200)
- RSI bullish divergence
- Bollinger squeeze breakout
- MACD bullish cross
- price above MA (Detzel et al. 2021) — one locked test per MA length
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Sequence

import numpy as np
from django.conf import settings

from trading.models import PatternDefinition


@dataclass
class SignalHit:
    key: str
    detected_at: datetime
    bar_index: int
    measurements: dict


def price_above_ma_key(period: int) -> str:
    return f"price_above_ma_{period}"


def ma_lengths() -> list[int]:
    lengths = getattr(settings, "PRICE_ABOVE_MA_LENGTHS", [20, 50, 100, 200])
    return [int(n) for n in lengths if int(n) > 1]


def ensure_indicator_definitions() -> list[PatternDefinition]:
    defs = [
        (
            "golden_cross",
            1,
            "Golden cross 50/200",
            "50-period SMA crosses above 200-period SMA on 4h closes.",
            {"fast": 50, "slow": 200},
        ),
        (
            "rsi_bullish_divergence",
            1,
            "RSI bullish divergence",
            "Price makes a lower low while RSI makes a higher low (lookback 30 bars).",
            {"rsi_period": 14, "lookback": 30},
        ),
        (
            "bollinger_squeeze_breakout",
            1,
            "Bollinger squeeze breakout",
            "Bandwidth in lowest 10th percentile of lookback, then close above upper band.",
            {"period": 20, "num_std": 2.0, "squeeze_lookback": 120, "squeeze_pct": 10},
        ),
        (
            "macd_bullish_cross",
            1,
            "MACD bullish cross",
            "MACD line crosses above signal line (12/26/9).",
            {"fast": 12, "slow": 26, "signal": 9},
        ),
    ]
    for period in ma_lengths():
        key = price_above_ma_key(period)
        defs.append(
            (
                key,
                1,
                f"Price above MA({period})",
                (
                    f"Detzel-style SMA rule (length={period}): long / in-market while close "
                    f"is above the {period}-period SMA; entry when close crosses back above "
                    f"the SMA. Each length is a separate labeled test (multiple comparisons). "
                    "Ref: Detzel et al. 2021, SSRN 3115846."
                ),
                {"period": period, "family": "price_above_ma", "citation": "Detzel et al. 2021"},
            )
        )
    out = []
    for key, version, name, desc, params in defs:
        obj, _ = PatternDefinition.objects.get_or_create(
            key=key,
            version=version,
            defaults={"name": name, "description": desc, "params": params, "is_active": True},
        )
        out.append(obj)
    return out


def _sma(x: np.ndarray, n: int) -> np.ndarray:
    out = np.full_like(x, np.nan, dtype=float)
    if len(x) < n:
        return out
    c = np.cumsum(x, dtype=float)
    c[n:] = c[n:] - c[:-n]
    out[n - 1 :] = c[n - 1 :] / n
    return out


def _ema(x: np.ndarray, n: int) -> np.ndarray:
    out = np.full_like(x, np.nan, dtype=float)
    if len(x) < n:
        return out
    alpha = 2 / (n + 1)
    out[n - 1] = np.mean(x[:n])
    for i in range(n, len(x)):
        out[i] = alpha * x[i] + (1 - alpha) * out[i - 1]
    return out


def _rsi(closes: np.ndarray, period: int = 14) -> np.ndarray:
    out = np.full_like(closes, np.nan, dtype=float)
    if len(closes) < period + 1:
        return out
    delta = np.diff(closes)
    gains = np.where(delta > 0, delta, 0.0)
    losses = np.where(delta < 0, -delta, 0.0)
    avg_gain = np.mean(gains[:period])
    avg_loss = np.mean(losses[:period])
    for i in range(period, len(delta)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        rs = avg_gain / avg_loss if avg_loss else np.inf
        out[i + 1] = 100 - (100 / (1 + rs))
    return out


def detect_golden_cross(bars: Sequence[dict], params: dict | None = None) -> list[SignalHit]:
    p = {"fast": 50, "slow": 200, **(params or {})}
    closes = np.array([float(b["close"]) for b in bars], dtype=float)
    fast = _sma(closes, p["fast"])
    slow = _sma(closes, p["slow"])
    hits = []
    for i in range(1, len(bars)):
        if np.isnan(fast[i]) or np.isnan(slow[i]) or np.isnan(fast[i - 1]) or np.isnan(slow[i - 1]):
            continue
        if fast[i - 1] <= slow[i - 1] and fast[i] > slow[i]:
            hits.append(
                SignalHit(
                    key="golden_cross",
                    detected_at=bars[i]["ts"],
                    bar_index=i,
                    measurements={"fast_sma": float(fast[i]), "slow_sma": float(slow[i])},
                )
            )
    return hits


def detect_macd_bullish_cross(bars: Sequence[dict], params: dict | None = None) -> list[SignalHit]:
    p = {"fast": 12, "slow": 26, "signal": 9, **(params or {})}
    closes = np.array([float(b["close"]) for b in bars], dtype=float)
    macd = _ema(closes, p["fast"]) - _ema(closes, p["slow"])
    signal = _ema(np.nan_to_num(macd, nan=0.0), p["signal"])
    # recompute signal only on valid macd region
    hits = []
    for i in range(1, len(bars)):
        if np.isnan(macd[i]) or np.isnan(macd[i - 1]):
            continue
        # simple signal EMA on macd series
        if i < p["slow"] + p["signal"]:
            continue
        if macd[i - 1] <= signal[i - 1] and macd[i] > signal[i]:
            hits.append(
                SignalHit(
                    key="macd_bullish_cross",
                    detected_at=bars[i]["ts"],
                    bar_index=i,
                    measurements={"macd": float(macd[i]), "signal": float(signal[i])},
                )
            )
    return hits


def detect_rsi_bullish_divergence(bars: Sequence[dict], params: dict | None = None) -> list[SignalHit]:
    p = {"rsi_period": 14, "lookback": 30, **(params or {})}
    closes = np.array([float(b["close"]) for b in bars], dtype=float)
    rsi = _rsi(closes, p["rsi_period"])
    hits = []
    lb = p["lookback"]
    for i in range(lb, len(bars)):
        window_c = closes[i - lb : i + 1]
        window_r = rsi[i - lb : i + 1]
        if np.isnan(window_r).any():
            continue
        # prior low in first half, recent low in second half
        mid = lb // 2
        i1 = int(np.argmin(window_c[: mid + 1]))
        i2 = mid + int(np.argmin(window_c[mid:]))
        if i2 <= i1:
            continue
        if window_c[i2] < window_c[i1] and window_r[i2] > window_r[i1] and i2 == lb:
            hits.append(
                SignalHit(
                    key="rsi_bullish_divergence",
                    detected_at=bars[i]["ts"],
                    bar_index=i,
                    measurements={
                        "price_low_1": float(window_c[i1]),
                        "price_low_2": float(window_c[i2]),
                        "rsi_1": float(window_r[i1]),
                        "rsi_2": float(window_r[i2]),
                    },
                )
            )
    return hits


def detect_bollinger_squeeze_breakout(bars: Sequence[dict], params: dict | None = None) -> list[SignalHit]:
    p = {"period": 20, "num_std": 2.0, "squeeze_lookback": 120, "squeeze_pct": 10, **(params or {})}
    closes = np.array([float(b["close"]) for b in bars], dtype=float)
    mid = _sma(closes, p["period"])
    hits = []
    for i in range(len(bars)):
        if np.isnan(mid[i]) or i < p["period"]:
            continue
        window = closes[i - p["period"] + 1 : i + 1]
        std = float(np.std(window, ddof=0))
        upper = mid[i] + p["num_std"] * std
        lower = mid[i] - p["num_std"] * std
        bandwidth = (upper - lower) / mid[i] if mid[i] else 0.0
        # store bandwidth temporarily via scanning history
        if i < p["squeeze_lookback"]:
            continue
        # recompute bandwidth series for percentile
        bws = []
        for j in range(i - p["squeeze_lookback"] + 1, i + 1):
            w = closes[j - p["period"] + 1 : j + 1]
            if len(w) < p["period"] or np.isnan(mid[j]):
                continue
            s = float(np.std(w, ddof=0))
            u = mid[j] + p["num_std"] * s
            lower_b = mid[j] - p["num_std"] * s
            bws.append((u - lower_b) / mid[j] if mid[j] else 0.0)
        if not bws:
            continue
        thresh = np.percentile(bws, p["squeeze_pct"])
        squeezed = bandwidth <= thresh
        if squeezed and closes[i] > upper and closes[i - 1] <= (
            mid[i - 1] + p["num_std"] * float(np.std(closes[i - p["period"] : i], ddof=0))
        ):
            hits.append(
                SignalHit(
                    key="bollinger_squeeze_breakout",
                    detected_at=bars[i]["ts"],
                    bar_index=i,
                    measurements={
                        "bandwidth": float(bandwidth),
                        "upper": float(upper),
                        "close": float(closes[i]),
                    },
                )
            )
    return hits


def detect_price_above_ma(bars: Sequence[dict], params: dict | None = None) -> list[SignalHit]:
    """Entry when close crosses back above the N-period SMA (Detzel-style).

    Economic rule: long / in-market while close > SMA(N). Discrete study events
    fire on the cross-above. ``period`` is required (or taken from params).
    """
    p = {"period": 50, **(params or {})}
    period = int(p["period"])
    key = price_above_ma_key(period)
    closes = np.array([float(b["close"]) for b in bars], dtype=float)
    ma = _sma(closes, period)
    hits: list[SignalHit] = []
    for i in range(1, len(bars)):
        if np.isnan(ma[i]) or np.isnan(ma[i - 1]):
            continue
        # Cross back above: was at/below MA, now strictly above
        if closes[i - 1] <= ma[i - 1] and closes[i] > ma[i]:
            hits.append(
                SignalHit(
                    key=key,
                    detected_at=bars[i]["ts"],
                    bar_index=i,
                    measurements={
                        "period": period,
                        "ma": float(ma[i]),
                        "close": float(closes[i]),
                        "distance_pct": float((closes[i] - ma[i]) / ma[i] * 100.0) if ma[i] else 0.0,
                        "family": "price_above_ma",
                        "rule": "long_while_close_above_ma; entry_on_cross_above",
                    },
                )
            )
    return hits


def _make_price_above_ma_detector(
    period: int,
) -> Callable[[Sequence[dict], dict | None], list[SignalHit]]:
    def _detect(bars: Sequence[dict], params: dict | None = None) -> list[SignalHit]:
        merged = {**(params or {}), "period": period}
        return detect_price_above_ma(bars, merged)

    return _detect


def build_detectors() -> dict[str, Callable[[Sequence[dict], dict | None], list[SignalHit]]]:
    detectors: dict[str, Callable[[Sequence[dict], dict | None], list[SignalHit]]] = {
        "golden_cross": detect_golden_cross,
        "macd_bullish_cross": detect_macd_bullish_cross,
        "rsi_bullish_divergence": detect_rsi_bullish_divergence,
        "bollinger_squeeze_breakout": detect_bollinger_squeeze_breakout,
    }
    for period in ma_lengths():
        # Each length is an independent labeled test (multiple comparisons).
        detectors[price_above_ma_key(period)] = _make_price_above_ma_detector(period)
    return detectors


# Resolved at import; settings must be configured (Django setup) before use in studies.
DETECTORS = build_detectors()


def refresh_detectors() -> dict[str, Callable[[Sequence[dict], dict | None], list[SignalHit]]]:
    """Rebuild DETECTORS after settings changes (tests / management commands)."""
    global DETECTORS
    DETECTORS = build_detectors()
    return DETECTORS
