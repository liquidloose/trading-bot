from django.core.management.base import BaseCommand

from trading.importers.alpaca import AlpacaImporter
from trading.importers.bitstamp import BitstampImporter
from trading.importers.coinbase import CoinbaseImporter
from trading.importers.mtgox import MtGoxImporter
from trading.importers.overlap import mark_primary
from trading.services.copy_load import bars_to_copy_rows, copy_bars

IMPORTERS = {
    "bitstamp": BitstampImporter,
    "coinbase": CoinbaseImporter,
    "alpaca": AlpacaImporter,
    "mtgox": MtGoxImporter,
}


class Command(BaseCommand):
    help = "Import BTC bars from a source via Postgres COPY (idempotent/resumable)."

    def add_arguments(self, parser):
        parser.add_argument("source", choices=sorted(IMPORTERS))
        parser.add_argument("--timeframe", default="4h")
        parser.add_argument("--limit", type=int, default=None)
        parser.add_argument("--mark-primary", action="store_true")

    def handle(self, *args, **options):
        source = options["source"]
        tf = options["timeframe"]
        importer = IMPORTERS[source]()
        self.stdout.write(f"Fetching {source} {tf}...")
        rows = importer.fetch(timeframe=tf, limit=options["limit"])
        packed = bars_to_copy_rows(rows)
        n = copy_bars(packed)
        self.stdout.write(self.style.SUCCESS(f"Upserted ~{n} rows ({len(rows)} fetched)"))
        if options["mark_primary"]:
            mark_primary(source, timeframe=tf)
            self.stdout.write(f"Marked {source} as primary for {tf}")
