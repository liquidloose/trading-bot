from datetime import datetime, timezone

from django.core.management.base import BaseCommand, CommandError

from trading.importers.alpaca import AlpacaImporter
from trading.importers.bitstamp import BitstampImporter
from trading.importers.coinbase import CoinbaseImporter
from trading.importers.mtgox import MtGoxImporter
from trading.importers.overlap import mark_primary
from trading.services.copy_load import bars_to_copy_rows, copy_bars
from trading.services.timeframes import recent_window_start

IMPORTERS = {
    "bitstamp": BitstampImporter,
    "coinbase": CoinbaseImporter,
    "alpaca": AlpacaImporter,
    "mtgox": MtGoxImporter,
}


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError as exc:
        raise CommandError(f"Invalid datetime {value!r}; use ISO-8601, e.g. 2024-01-01") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


class Command(BaseCommand):
    help = (
        "Import BTC bars from a source via Postgres COPY (idempotent/resumable). "
        "With --limit and no --start, fetches the most recent bars (not the oldest)."
    )

    def add_arguments(self, parser):
        parser.add_argument("source", choices=sorted(IMPORTERS))
        parser.add_argument("--timeframe", default="4h")
        parser.add_argument("--limit", type=int, default=None)
        parser.add_argument(
            "--start",
            default=None,
            help="Inclusive start (ISO-8601 UTC). Example: 2024-01-01 or 2024-01-01T00:00:00Z",
        )
        parser.add_argument(
            "--end",
            default=None,
            help="Exclusive/upper end (ISO-8601 UTC). Defaults to now.",
        )
        parser.add_argument("--mark-primary", action="store_true")

    def handle(self, *args, **options):
        source = options["source"]
        tf = options["timeframe"]
        start = _parse_dt(options["start"])
        end = _parse_dt(options["end"])
        limit = options["limit"]

        # --limit alone used to pull the oldest bars; default to a recent window instead.
        if limit is not None and start is None:
            start = recent_window_start(timeframe=tf, limit=limit, end=end)
            self.stdout.write(
                f"No --start given with --limit={limit}; using recent window from {start.isoformat()}"
            )

        importer = IMPORTERS[source]()
        self.stdout.write(f"Fetching {source} {tf}...")
        rows = importer.fetch(timeframe=tf, start=start, end=end, limit=limit)
        packed = bars_to_copy_rows(rows)
        n = copy_bars(packed)
        self.stdout.write(self.style.SUCCESS(f"Upserted ~{n} rows ({len(rows)} fetched)"))
        if options["mark_primary"]:
            mark_primary(source, timeframe=tf)
            self.stdout.write(f"Marked {source} as primary for {tf}")
