"""Tag bars by market era / regime."""

from __future__ import annotations

from datetime import date, datetime


def era_for(ts: datetime | date) -> str:
    d = ts.date() if isinstance(ts, datetime) else ts
    if d < date(2013, 1, 1):
        return "early_thin"
    if d < date(2017, 1, 1):
        return "pre_ico"
    if d < date(2018, 1, 1):
        return "2017_boom"
    if d < date(2020, 3, 1):
        return "2018_2020_bear_sideways"
    if d < date(2021, 11, 1):
        return "2020_2021_boom"
    if d < date(2023, 1, 1):
        return "2022_bust"
    if d < date(2024, 1, 1):
        return "2023_recovery"
    return "etf_era"
