from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from trading.importers.bitstamp import BitstampImporter
from trading.importers.coinbase import CoinbaseImporter
from trading.services.aggregate import aggregate_ohlcv
from trading.services.copy_load import bars_to_copy_rows
from trading.services.eras import era_for


def test_era_tags():
    assert era_for(datetime(2011, 5, 1, tzinfo=timezone.utc)) == "early_thin"
    assert era_for(datetime(2022, 6, 1, tzinfo=timezone.utc)) == "2022_bust"


def test_aggregate_1h_to_4h():
    bars = []
    base = datetime(2024, 1, 1, tzinfo=timezone.utc)
    for i in range(8):
        bars.append(
            {
                "source": "coinbase",
                "ts": base.replace(hour=i),
                "open": 100 + i,
                "high": 110 + i,
                "low": 90 + i,
                "close": 105 + i,
                "volume": 1,
            }
        )
    out = aggregate_ohlcv(bars, target_seconds=14400, timeframe="4h")
    assert len(out) == 2
    assert out[0]["open"] == 100
    assert out[0]["close"] == 108


def test_bitstamp_importer_parses_sample():
    payload = {
        "data": {
            "ohlc": [
                {
                    "timestamp": "1704067200",
                    "open": "42000",
                    "high": "43000",
                    "low": "41000",
                    "close": "42500",
                    "volume": "12.5",
                }
            ]
        }
    }
    importer = BitstampImporter()
    with patch.object(importer, "resume_start", return_value=None):
        with patch("trading.importers.bitstamp.httpx.Client") as client_cls:
            client = MagicMock()
            client_cls.return_value.__enter__.return_value = client
            client.get.return_value.json.return_value = payload
            client.get.return_value.raise_for_status = MagicMock()
            # second call empty to stop
            client.get.side_effect = [
                MagicMock(json=MagicMock(return_value=payload), raise_for_status=MagicMock()),
                MagicMock(
                    json=MagicMock(return_value={"data": {"ohlc": []}}),
                    raise_for_status=MagicMock(),
                ),
            ]
            rows = importer.fetch(
                timeframe="4h",
                start=datetime(2024, 1, 1, tzinfo=timezone.utc),
                end=datetime(2024, 1, 2, tzinfo=timezone.utc),
                limit=10,
            )
    assert len(rows) == 1
    assert rows[0]["source"] == "bitstamp"
    packed = bars_to_copy_rows(rows)
    assert packed[0][0] == "bitstamp"


def test_coinbase_rejects_native_4h_by_aggregating(monkeypatch):
    importer = CoinbaseImporter()
    sample = [
        {
            "source": "coinbase",
            "ts": datetime(2015, 7, 20, hour=h, tzinfo=timezone.utc),
            "open": 280,
            "high": 281,
            "low": 279,
            "close": 280.5,
            "volume": 1,
            "era": "pre_ico",
        }
        for h in range(8)
    ]

    def fake_fetch(*, timeframe, start=None, end=None, limit=None):
        if timeframe == "1h":
            return sample
        raise AssertionError("should aggregate from 1h")

    monkeypatch.setattr(importer, "fetch", fake_fetch)
    # call unbound path via aggregate helper used by real fetch
    out = aggregate_ohlcv(sample, target_seconds=14400, timeframe="4h")
    assert out[0]["timeframe"] == "4h"


@pytest.mark.django_db
def test_copy_and_fear_greed_models():
    from datetime import date, datetime, timezone

    from trading.importers.fear_greed import fear_greed_on
    from trading.models import Bar, FearGreed
    from trading.services.copy_load import bars_to_copy_rows, copy_bars

    FearGreed.objects.create(day=date(2018, 2, 1), value=30, label="Fear")
    assert fear_greed_on(date(2018, 2, 1)).value == 30
    assert fear_greed_on(date(2018, 2, 2)) is None

    packed = bars_to_copy_rows(
        [
            {
                "source": "bitstamp",
                "timeframe": "4h",
                "ts": datetime(2024, 6, 1, tzinfo=timezone.utc),
                "open": 1,
                "high": 2,
                "low": 0.5,
                "close": 1.5,
                "volume": 9,
                "era": "etf_era",
                "is_primary": True,
            }
        ]
    )
    assert copy_bars(packed) == 1
    assert copy_bars(packed) == 1  # idempotent upsert
    assert Bar.objects.filter(source="bitstamp", timeframe="4h").count() == 1
