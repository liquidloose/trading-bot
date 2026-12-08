"""pgvector similarity: log returns from window start + volatility + Fear & Greed."""

from __future__ import annotations

from datetime import datetime
from typing import Sequence

import numpy as np
from django.conf import settings
from pgvector.django import CosineDistance

from trading.backtest.outcomes import measure_forward
from trading.importers.fear_greed import fear_greed_on
from trading.models import Detection, LookalikeCheck, PatternDefinition, SimilarityWindow

WINDOW_BARS = 48  # ~8 days on 4h
EMBED_DIM = 64


def _fingerprint(closes: np.ndarray, fear: float | None) -> tuple[np.ndarray, float]:
    """Log returns vs window start, pad/trim to EMBED_DIM-2, append vol + fear."""
    if closes[0] <= 0:
        closes = np.maximum(closes, 1e-12)
    log_rel = np.log(closes / closes[0])
    # reserve 2 slots for vol + fear
    body_len = EMBED_DIM - 2
    if len(log_rel) >= body_len:
        body = log_rel[-body_len:]
    else:
        body = np.pad(log_rel, (body_len - len(log_rel), 0))
    rets = np.diff(np.log(np.maximum(closes, 1e-12)))
    vol = float(np.std(rets)) if len(rets) else 0.0
    fg = float(fear) / 100.0 if fear is not None else 0.5
    vec = np.concatenate([body, np.array([vol, fg], dtype=float)])
    # L2 normalize for cosine
    norm = np.linalg.norm(vec) or 1.0
    return (vec / norm).astype(float), vol


def build_windows(
    bars: Sequence[dict],
    *,
    forward_bars: int | None = None,
    source: str | None = None,
) -> int:
    forward_bars = forward_bars or settings.DEFAULT_FORWARD_BARS
    source = source or settings.PRIMARY_BAR_SOURCE
    if len(bars) < WINDOW_BARS + forward_bars + 1:
        return 0
    created = 0
    for i in range(WINDOW_BARS - 1, len(bars) - forward_bars):
        window = bars[i - WINDOW_BARS + 1 : i + 1]
        closes = np.array([float(b["close"]) for b in window], dtype=float)
        fg_row = fear_greed_on(window[-1]["ts"].date())
        fear = float(fg_row.value) if fg_row else None
        vec, vol = _fingerprint(closes, fear)
        future = bars[i + 1 : i + 1 + forward_bars]
        fwd = measure_forward(float(window[-1]["close"]), future)
        SimilarityWindow.objects.update_or_create(
            source=source,
            symbol="BTC/USD",
            timeframe="4h",
            window_start=window[0]["ts"],
            defaults={
                "window_end": window[-1]["ts"],
                "forward_complete": True,
                "volatility": vol,
                "fear_greed": fear,
                "embedding": vec.tolist(),
                "forward_return_pct": fwd.net_return_pct,
            },
        )
        created += 1
    return created


def dedupe_nearby(matches: list, min_bars_apart: int = 6) -> list:
    """Thin matches so no two are within min_bars_apart windows of each other."""
    if not matches:
        return []
    kept = [matches[0]]
    for m in matches[1:]:
        if abs((m.window_start - kept[-1].window_start).total_seconds()) >= min_bars_apart * 14400:
            kept.append(m)
    return kept


def find_similar(
    *,
    as_of: datetime,
    vector: list[float],
    top_k: int = 25,
    min_bars_apart: int = 6,
) -> list[SimilarityWindow]:
    """Point-in-time: only windows that ended before as_of, with complete forward period."""
    qs = (
        SimilarityWindow.objects.filter(forward_complete=True, window_end__lt=as_of)
        .annotate(distance=CosineDistance("embedding", vector))
        .order_by("distance")[: top_k * 3]
    )
    return dedupe_nearby(list(qs), min_bars_apart=min_bars_apart)[:top_k]


def evaluate_lookalike_filter(
    definition: PatternDefinition,
    bars: Sequence[dict],
    *,
    forward_bars: int,
    take_profit_pct: float | None = None,
    stop_loss_pct: float | None = None,
    min_matches: int = 8,
    min_win_rate: float = 0.45,
) -> dict:
    """Backtest with vs without look-alike filter (point-in-time)."""
    ts_to_idx = {b["ts"]: i for i, b in enumerate(bars)}
    without = []
    with_filter = []
    for det in Detection.objects.filter(definition=definition).order_by("detected_at"):
        idx = ts_to_idx.get(det.detected_at)
        if idx is None or idx < WINDOW_BARS or idx + forward_bars >= len(bars):
            continue
        window = bars[idx - WINDOW_BARS + 1 : idx + 1]
        closes = np.array([float(b["close"]) for b in window], dtype=float)
        fear = float(det.fear_greed) if det.fear_greed is not None else None
        vec, _ = _fingerprint(closes, fear)
        matches = find_similar(as_of=det.detected_at, vector=vec.tolist())
        win_rate = (
            float(np.mean([1 if (m.forward_return_pct or 0) > 0 else 0 for m in matches]))
            if matches
            else 0.0
        )
        avg_move = float(np.mean([m.forward_return_pct or 0 for m in matches])) if matches else 0.0
        would_skip = len(matches) < min_matches or win_rate < min_win_rate
        LookalikeCheck.objects.create(
            checked_at=det.detected_at,
            detection=det,
            match_count=len(matches),
            win_rate=win_rate,
            avg_move_pct=avg_move,
            would_skip=would_skip,
            mode="backtest",
            details={"min_matches": min_matches, "min_win_rate": min_win_rate},
        )
        future = bars[idx + 1 : idx + 1 + forward_bars]
        fr = measure_forward(
            float(bars[idx]["close"]),
            future,
            take_profit_pct=take_profit_pct,
            stop_loss_pct=stop_loss_pct,
        )
        without.append(fr.net_return_pct)
        if not would_skip:
            with_filter.append(fr.net_return_pct)

    def stats(xs):
        return {
            "n": len(xs),
            "avg_net_pct": float(np.mean(xs)) if xs else 0.0,
            "win_rate": float(np.mean([x > 0 for x in xs])) if xs else 0.0,
        }

    return {
        "without_lookalike": stats(without),
        "with_lookalike": stats(with_filter),
        "note": "Point-in-time replay; overlapping matches de-duplicated; incomplete forwards excluded",
    }
