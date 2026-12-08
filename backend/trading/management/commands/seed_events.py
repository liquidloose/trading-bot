from django.core.management.base import BaseCommand

from trading.services.events_seed import seed_events


class Command(BaseCommand):
    help = "Seed FOMC/CPI event calendar"

    def handle(self, *args, **options):
        n = seed_events()
        self.stdout.write(self.style.SUCCESS(f"Created {n} new event rows"))
