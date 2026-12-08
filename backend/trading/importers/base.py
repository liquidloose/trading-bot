from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime


class BarImporter(ABC):
    source: str

    @abstractmethod
    def fetch(
        self,
        *,
        timeframe: str,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int | None = None,
    ) -> list[dict]:
        """Return bar dicts ready for COPY. Must be idempotent when re-run."""

    def resume_start(self, timeframe: str) -> datetime | None:
        from trading.models import Bar

        last = (
            Bar.objects.filter(source=self.source, symbol="BTC/USD", timeframe=timeframe)
            .order_by("-ts")
            .values_list("ts", flat=True)
            .first()
        )
        return last
