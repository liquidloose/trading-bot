from django.core.management.base import BaseCommand

from trading.importers.fear_greed import import_fear_greed


class Command(BaseCommand):
    help = "Import Fear & Greed daily history from alternative.me"

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=0, help="0 = full history")

    def handle(self, *args, **options):
        n = import_fear_greed(limit=options["limit"])
        self.stdout.write(self.style.SUCCESS(f"Imported/updated Fear & Greed; new rows≈{n}"))
