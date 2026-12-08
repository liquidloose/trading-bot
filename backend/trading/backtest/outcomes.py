"""Forward-outcome measurement with fees, slippage, TP/SL, baselines, slices, FOMC policies."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Sequence

import numpy as np
from django.conf import settings

from trading.importers.fear_greed import fear_greed_on
from trading.models import Detection, MarketEvent, Outcome
from trading.patterns.indicators import _rsi, _sma
from trading.services.eras import era_for


@dataclass
class ForwardResult:
    entry_price: float
    exit_price: float
    exit_reason: str
    max_favorable_pct: float
    max_adverse_pct: float
    raw_return_pct: float
    net_return_pct: float
    is_winner: bool
    policy_normal_net_pct: float
    policy_halt_net_pct: float | None
    policy_reduced_net_pct: float


def round_trip_cost_pct(
    taker_fee_bps: float | None = None, slippage_bps: float | None = None
) -> float:
    fee = (taker_fee_bps if taker_fee_bps is not None else settings.TAKER_FEE_BPS) / 100.0
    slip = (slippage_bps if slippage_bps is not None else settings.SLIPPAGE_BPS) / 100.0
    # taker each side + slippage allowance (applied once on round trip as pct of notional)
    return 2 * fee + slip


def measure_forward(
    entry_price: float,
    future_bars: Sequence[dict],
    *,
    take_profit_pct: float | None = None,
    stop_loss_pct: float | None = None,
    near_event: bool = False,
    reduced_size_factor: float = 0.5,
) -> ForwardResult:
    cost = round_trip_cost_pct()
    if not future_bars:
        return ForwardResult(
            entry_price=entry_price,
            exit_price=entry_price,
            exit_reason="no_future",
            max_favorable_pct=0.0,
            max_adverse_pct=0.0,
            raw_return_pct=0.0,
            net_return_pct=-cost,
            is_winner=False,
            policy_normal_net_pct=-cost,
            policy_halt_net_pct=None if near_event else -cost,
            policy_reduced_net_pct=-cost * reduced_size_factor,
        )

    highs = [float(b["high"]) for b in future_bars]
    lows = [float(b["low"]) for b in future_bars]
    closes = [float(b["close"]) for b in future_bars]
    mfe = (max(highs) - entry_price) / entry_price * 100.0
    mae = (min(lows) - entry_price) / entry_price * 100.0

    exit_price = closes[-1]
    exit_reason = "time"
    for i, b in enumerate(future_bars):
        hi = float(b["high"])
        lo = float(b["low"])
        if stop_loss_pct is not None and lo <= entry_price * (1 - stop_loss_pct / 100.0):
            exit_price = entry_price * (1 - stop_loss_pct / 100.0)
            exit_reason = "stop_loss"
            break
        if take_profit_pct is not None and hi >= entry_price * (1 + take_profit_pct / 100.0):
            exit_price = entry_price * (1 + take_profit_pct / 100.0)
            exit_reason = "take_profit"
            break

    raw = (exit_price - entry_price) / entry_price * 100.0
    net = raw - cost
    # Policies side by side — do not pick one:
    # 1) trade normally
    # 2) halt new buys on event days (no position / null contribution)
    # 3) reduced size (scale PnL by factor as proxy for smaller notional)
    reduced = net * (reduced_size_factor if near_event else 1.0)
    halt = None if near_event else net
    return ForwardResult(
        entry_price=entry_price,
        exit_price=exit_price,
        exit_reason=exit_reason,
        max_favorable_pct=mfe,
        max_adverse_pct=mae,
        raw_return_pct=raw,
        net_return_pct=net,
        is_winner=net > 0,
        policy_normal_net_pct=net,
        policy_halt_net_pct=halt,
        policy_reduced_net_pct=reduced,
    )


def event_days() -> set:
    return set(MarketEvent.objects.values_list("day", flat=True))


def is_near_event(ts: datetime, days: set | None = None) -> bool:
    days = days or event_days()
    return ts.date() in days


def random_baseline(
    bars: Sequence[dict],
    *,
    forward_bars: int,
    n: int = 500,
    seed: int = 42,
    take_profit_pct: float | None = None,
    stop_loss_pct: float | None = None,
) -> dict:
    rng = np.random.default_rng(seed)
    max_i = len(bars) - forward_bars - 1
    if max_i <= 1:
        return {"n": 0, "avg_net_pct": 0.0, "win_rate": 0.0}
    idxs = rng.integers(0, max_i, size=min(n, max_i))
    nets = []
    wins = 0
    for i in idxs:
        entry = float(bars[i]["close"])
        fr = measure_forward(
            entry,
            bars[i + 1 : i + 1 + forward_bars],
            take_profit_pct=take_profit_pct,
            stop_loss_pct=stop_loss_pct,
        )
        nets.append(fr.net_return_pct)
        wins += int(fr.is_winner)
    return {
        "n": len(nets),
        "avg_net_pct": float(np.mean(nets)),
        "median_net_pct": float(np.median(nets)),
        "win_rate": wins / len(nets) if nets else 0.0,
    }


def buy_and_hold(bars: Sequence[dict]) -> dict:
    if len(bars) < 2:
        return {"return_pct": 0.0}
    a = float(bars[0]["close"])
    b = float(bars[-1]["close"])
    raw = (b - a) / a * 100.0
    return {"return_pct": raw, "net_return_pct": raw - round_trip_cost_pct()}


def summarize_slices(rows: list[dict], min_samples: int | None = None) -> list[dict]:
    min_samples = min_samples if min_samples is not None else settings.MIN_SLICE_SAMPLES
    buckets: dict[tuple[str, str], list[float]] = defaultdict(list)
    for r in rows:
        for key in ("fear_greed_bucket", "rsi_bucket", "ma_trend", "session", "era"):
            buckets[(key, str(r.get(key, "")))].append(r["net_return_pct"])
    out = []
    for (dim, value), vals in sorted(buckets.items()):
        n = len(vals)
        out.append(
            {
                "dimension": dim,
                "value": value,
                "n": n,
                "avg_net_pct": float(np.mean(vals)) if vals else 0.0,
                "win_rate": float(np.mean([v > 0 for v in vals])) if vals else 0.0,
                "thin": n < min_samples,
            }
        )
    return out


def attach_context(bar_ts: datetime, closes_prefix: np.ndarray) -> dict:
    fg = fear_greed_on(bar_ts.date())
    rsi_val = None
    if len(closes_prefix) >= 15:
        rsi_series = _rsi(closes_prefix, 14)
        if not np.isnan(rsi_series[-1]):
            rsi_val = float(rsi_series[-1])
    ma_trend = ""
    if len(closes_prefix) >= 200:
        fast = _sma(closes_prefix, 50)
        slow = _sma(closes_prefix, 200)
        if not np.isnan(fast[-1]) and not np.isnan(slow[-1]):
            ma_trend = "up" if fast[-1] > slow[-1] else "down"
    fg_bucket = ""
    if fg is not None:
        v = fg.value
        if v <= 25:
            fg_bucket = "extreme_fear"
        elif v <= 45:
            fg_bucket = "fear"
        elif v <= 55:
            fg_bucket = "neutral"
        elif v <= 75:
            fg_bucket = "greed"
        else:
            fg_bucket = "extreme_greed"
    rsi_bucket = ""
    if rsi_val is not None:
        if rsi_val < 30:
            rsi_bucket = "oversold"
        elif rsi_val > 70:
            rsi_bucket = "overbought"
        else:
            rsi_bucket = "mid"
    return {
        "fear_greed": fg.value if fg else None,
        "fear_greed_bucket": fg_bucket,
        "rsi": rsi_val,
        "rsi_bucket": rsi_bucket,
        "ma_trend": ma_trend,
        "session": "weekend" if bar_ts.weekday() >= 5 else "weekday",
        "era": era_for(bar_ts),
        "is_weekend": bar_ts.weekday() >= 5,
        "weekday": bar_ts.weekday(),
    }


def persist_outcome(detection: Detection, result: ForwardResult, *, period_label: str, extras: dict):
    return Outcome.objects.update_or_create(
        detection=detection,
        defaults={
            "forward_bars": extras.get("forward_bars", settings.DEFAULT_FORWARD_BARS),
            "entry_price": result.entry_price,
            "exit_price": result.exit_price,
            "exit_reason": result.exit_reason,
            "max_favorable_pct": result.max_favorable_pct,
            "max_adverse_pct": result.max_adverse_pct,
            "raw_return_pct": result.raw_return_pct,
            "net_return_pct": result.net_return_pct,
            "is_winner": result.is_winner,
            "take_profit_pct": extras.get("take_profit_pct"),
            "stop_loss_pct": extras.get("stop_loss_pct"),
            "period_label": period_label,
            "policy_normal_net_pct": result.policy_normal_net_pct,
            "policy_halt_net_pct": result.policy_halt_net_pct,
            "policy_reduced_net_pct": result.policy_reduced_net_pct,
            "extras": extras,
        },
    )
