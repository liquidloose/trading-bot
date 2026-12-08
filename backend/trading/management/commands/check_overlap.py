from django.core.management.base import BaseCommand

from trading.importers.overlap import compare_sources, mark_primary, source_coverage


class Command(BaseCommand):
    help = "Compare overlapping sources and optionally mark primary series"

    def add_arguments(self, parser):
        parser.add_argument("--a", default="bitstamp")
        parser.add_argument("--b", default="coinbase")
        parser.add_argument("--timeframe", default="4h")
        parser.add_argument("--mark-primary", default=None)

    def handle(self, *args, **options):
        check = compare_sources(options["a"], options["b"], options["timeframe"])
        self.stdout.write(
            f"Overlap {check.overlap_bars} bars; median |Δclose|={check.median_abs_close_diff_pct:.4f}% "
            f"p95={check.p95_abs_close_diff_pct:.4f}%"
        )
        if options["mark_primary"]:
            n = mark_primary(options["mark_primary"], timeframe=options["timeframe"])
            self.stdout.write(self.style.SUCCESS(f"Marked primary on {n} bars"))
        for row in source_coverage():
            self.stdout.write(str(row))
