"""Mirror of frontend/src/utils/niceAxis.ts — keep tick rules in sync."""

from __future__ import annotations

import math


def nice_axis(min_val: float, max_val: float) -> tuple[list[float], list[float]]:
    lo = min(min_val, 0.0)
    hi = max(max_val, 0.0)
    span = max(hi - lo, 1.0)
    rough = span / 4.0
    pow10 = 10 ** math.floor(math.log10(rough))
    residual = rough / pow10
    step = pow10
    if residual > 5:
        step = 10 * pow10
    elif residual > 2:
        step = 5 * pow10
    elif residual > 1:
        step = 2 * pow10

    nice_min = math.floor(lo / step) * step - step
    nice_max = math.ceil(hi / step) * step + step
    if nice_min > 0:
        nice_min = 0.0
    if nice_max < 0:
        nice_max = 0.0

    ticks: list[float] = []
    v = nice_min
    while v <= nice_max + step * 1e-9:
        ticks.append(round(v, 10))
        v += step
    if not any(abs(t) < 1e-12 for t in ticks):
        ticks.append(0.0)
        ticks.sort()
    return [nice_min, nice_max], ticks


def test_nice_axis_includes_zero_and_round_ticks():
    domain, ticks = nice_axis(-3.3, 2.4)
    assert 0.0 in ticks
    assert domain[0] <= -3.3
    assert domain[1] >= 2.4
    # No odd one-decimal artifacts like 2.4 / -1.3 as tick labels
    for t in ticks:
        assert abs(t) < 1e-12 or abs(t % 1) < 1e-9 or abs(t % 2) < 1e-9 or abs(t % 5) < 1e-9


def test_nice_axis_one_sided_positive():
    domain, ticks = nice_axis(0.2, 3.1)
    assert domain[0] <= 0
    assert 0.0 in ticks
