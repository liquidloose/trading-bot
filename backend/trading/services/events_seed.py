"""Seed FOMC decision days and CPI release days (US).

Dates are curated from public Fed/BLS calendars for recent years.
Extend via admin or import_events as needed.
"""

from __future__ import annotations

from datetime import date

from trading.models import MarketEvent

# Representative seed set spanning Fear & Greed era onward. Not exhaustive of all history.
FOMC_DAYS = [
    # 2022
    date(2022, 1, 26),
    date(2022, 3, 16),
    date(2022, 5, 4),
    date(2022, 6, 15),
    date(2022, 7, 27),
    date(2022, 9, 21),
    date(2022, 11, 2),
    date(2022, 12, 14),
    # 2023
    date(2023, 2, 1),
    date(2023, 3, 22),
    date(2023, 5, 3),
    date(2023, 6, 14),
    date(2023, 7, 26),
    date(2023, 9, 20),
    date(2023, 11, 1),
    date(2023, 12, 13),
    # 2024
    date(2024, 1, 31),
    date(2024, 3, 20),
    date(2024, 5, 1),
    date(2024, 6, 12),
    date(2024, 7, 31),
    date(2024, 9, 18),
    date(2024, 11, 7),
    date(2024, 12, 18),
    # 2025
    date(2025, 1, 29),
    date(2025, 3, 19),
    date(2025, 5, 7),
    date(2025, 6, 18),
    date(2025, 7, 30),
    date(2025, 9, 17),
    date(2025, 10, 29),
    date(2025, 12, 10),
]

# CPI usually mid-month; seed known/typical release days (extend in admin)
CPI_DAYS = [
    date(2022, 1, 12),
    date(2022, 2, 10),
    date(2022, 3, 10),
    date(2022, 4, 12),
    date(2022, 5, 11),
    date(2022, 6, 10),
    date(2022, 7, 13),
    date(2022, 8, 10),
    date(2022, 9, 13),
    date(2022, 10, 13),
    date(2022, 11, 10),
    date(2022, 12, 13),
    date(2023, 1, 12),
    date(2023, 2, 14),
    date(2023, 3, 14),
    date(2023, 4, 12),
    date(2023, 5, 10),
    date(2023, 6, 13),
    date(2023, 7, 12),
    date(2023, 8, 10),
    date(2023, 9, 13),
    date(2023, 10, 12),
    date(2023, 11, 14),
    date(2023, 12, 12),
    date(2024, 1, 11),
    date(2024, 2, 13),
    date(2024, 3, 12),
    date(2024, 4, 10),
    date(2024, 5, 15),
    date(2024, 6, 12),
    date(2024, 7, 11),
    date(2024, 8, 14),
    date(2024, 9, 11),
    date(2024, 10, 10),
    date(2024, 11, 13),
    date(2024, 12, 11),
    date(2025, 1, 15),
    date(2025, 2, 12),
    date(2025, 3, 12),
    date(2025, 4, 10),
    date(2025, 5, 13),
    date(2025, 6, 11),
    date(2025, 7, 15),
    date(2025, 8, 12),
    date(2025, 9, 11),
    date(2025, 10, 15),
    date(2025, 11, 13),
    date(2025, 12, 10),
]


def seed_events() -> int:
    n = 0
    for d in FOMC_DAYS:
        _, created = MarketEvent.objects.get_or_create(
            event_type=MarketEvent.EventType.FOMC,
            day=d,
            defaults={"title": "FOMC decision"},
        )
        n += int(created)
    for d in CPI_DAYS:
        _, created = MarketEvent.objects.get_or_create(
            event_type=MarketEvent.EventType.CPI,
            day=d,
            defaults={"title": "CPI release"},
        )
        n += int(created)
    return n
