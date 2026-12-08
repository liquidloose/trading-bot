"""Loose, versioned rise-over-run bull pennant detector on 4h bars.

Definition is locked as pattern key `bull_pennant` version 1 before results are trusted.
Detector is deliberately loose; every detection records shape measurements.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Sequence

import numpy as np

from trading.models import PatternDefinition

DEFAULT_PARAMS = {
    "min_pole_rise_pct": 3.0,
    "max_pole_bars": 18,
    "min_pole_bars": 2,
    "min_pennant_bars": 3,
    "max_pennant_bars": 24,
    "max_pennant_drift_pct": 8.0,
    "min_convergence": 0.05,
    "breakout_buffer_pct": 0.1,
}


@dataclass
class PennantHit:
    detected_at: datetime
    pole_start: datetime
    pole_end: datetime
    pennant_start: datetime
    pennant_end: datetime
    breakout_at: datetime
    pole_rise_pct: float
    pole_length_bars: int
    pennant_length_bars: int
    convergence: float
    volume_drop: float
    breakout_strength: float
    upper_line: list[list[float]]
    lower_line: list[list[float]]


def ensure_definition() -> PatternDefinition:
    obj, _ = PatternDefinition.objects.get_or_create(
        key="bull_pennant",
        version=1,
        defaults={
            "name": "Bull pennant (rise-over-run, loose)",
            "description": (
                "Pole: steep percent rise over a short run of 4h bars. "
                "Pennant: falling highs and rising lows that converge. "
                "Breakout: close above the upper trendline."
            ),
            "params": DEFAULT_PARAMS,
            "is_active": True,
        },
    )
    return obj


def _linreg(y: np.ndarray) -> tuple[float, float]:
    x = np.arange(len(y), dtype=float)
    if len(y) < 2:
        return 0.0, float(y[0]) if len(y) else 0.0
    slope, intercept = np.polyfit(x, y, 1)
    return float(slope), float(intercept)


def detect_bull_pennants(
    bars: Sequence[dict],
    params: dict | None = None,
) -> list[PennantHit]:
    """bars: list of dicts with ts, open, high, low, close, volume (ascending)."""
    p = {**DEFAULT_PARAMS, **(params or {})}
    if len(bars) < p["min_pole_bars"] + p["min_pennant_bars"] + 2:
        return []

    closes = np.array([float(b["close"]) for b in bars], dtype=float)
    highs = np.array([float(b["high"]) for b in bars], dtype=float)
    lows = np.array([float(b["low"]) for b in bars], dtype=float)
    vols = np.array([float(b.get("volume", 0) or 0) for b in bars], dtype=float)
    hits: list[PennantHit] = []

    i = p["min_pole_bars"]
    while i < len(bars) - p["min_pennant_bars"] - 1:
        found = None
        for pole_len in range(p["min_pole_bars"], p["max_pole_bars"] + 1):
            pole_start = i - pole_len
            if pole_start < 0:
                continue
            pole_open = float(bars[pole_start]["open"])
            if pole_open <= 0:
                continue
            pole_rise = (closes[i - 1] - pole_open) / pole_open * 100.0
            if pole_rise < p["min_pole_rise_pct"]:
                continue
            # Require mostly rising pole
            if closes[i - 1] <= closes[pole_start]:
                continue

            for pen_len in range(p["min_pennant_bars"], p["max_pennant_bars"] + 1):
                pen_end = i + pen_len
                if pen_end >= len(bars):
                    break
                segment_h = highs[i:pen_end]
                segment_l = lows[i:pen_end]
                if len(segment_h) < 3:
                    continue
                slope_h, int_h = _linreg(segment_h)
                slope_l, int_l = _linreg(segment_l)
                if slope_h >= 0 or slope_l <= 0:
                    continue
                start_width = (int_h - int_l)
                end_width = ((int_h + slope_h * (pen_len - 1)) - (int_l + slope_l * (pen_len - 1)))
                if start_width <= 0:
                    continue
                convergence = 1.0 - (end_width / start_width)
                if convergence < p["min_convergence"]:
                    continue
                mid = float(np.mean(closes[i:pen_end]))
                drift = abs(closes[pen_end - 1] - closes[i]) / mid * 100.0 if mid else 999
                if drift > p["max_pennant_drift_pct"]:
                    continue
                # Breakout on next bar
                if pen_end >= len(bars):
                    continue
                upper_at_break = int_h + slope_h * pen_len
                break_close = closes[pen_end]
                buffer = upper_at_break * (p["breakout_buffer_pct"] / 100.0)
                if break_close <= upper_at_break + buffer:
                    continue
                pole_vol = float(np.mean(vols[pole_start:i])) or 1.0
                pen_vol = float(np.mean(vols[i:pen_end]))
                volume_drop = 1.0 - (pen_vol / pole_vol)
                breakout_strength = (break_close - upper_at_break) / upper_at_break * 100.0
                upper_line = [
                    [0.0, int_h],
                    [float(pen_len - 1), int_h + slope_h * (pen_len - 1)],
                ]
                lower_line = [
                    [0.0, int_l],
                    [float(pen_len - 1), int_l + slope_l * (pen_len - 1)],
                ]
                found = PennantHit(
                    detected_at=bars[pen_end]["ts"],
                    pole_start=bars[pole_start]["ts"],
                    pole_end=bars[i - 1]["ts"],
                    pennant_start=bars[i]["ts"],
                    pennant_end=bars[pen_end - 1]["ts"],
                    breakout_at=bars[pen_end]["ts"],
                    pole_rise_pct=float(pole_rise),
                    pole_length_bars=pole_len,
                    pennant_length_bars=pen_len,
                    convergence=float(convergence),
                    volume_drop=float(volume_drop),
                    breakout_strength=float(breakout_strength),
                    upper_line=upper_line,
                    lower_line=lower_line,
                )
                break
            if found:
                break
        if found:
            hits.append(found)
            # skip ahead to reduce duplicate overlapping detections
            i = i + max(found.pennant_length_bars, 1) + 1
        else:
            i += 1
    return hits


def hit_to_chart(hit: PennantHit) -> dict:
    return {
        "pole": {"start": hit.pole_start.isoformat(), "end": hit.pole_end.isoformat()},
        "pennant": {
            "start": hit.pennant_start.isoformat(),
            "end": hit.pennant_end.isoformat(),
            "upper": hit.upper_line,
            "lower": hit.lower_line,
        },
        "breakout": hit.breakout_at.isoformat(),
        "measurements": {
            k: v
            for k, v in asdict(hit).items()
            if k
            not in {
                "detected_at",
                "pole_start",
                "pole_end",
                "pennant_start",
                "pennant_end",
                "breakout_at",
                "upper_line",
                "lower_line",
            }
        },
    }
