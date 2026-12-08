from django.core.management.base import BaseCommand

from trading.backtest.study import run_indicator_studies, run_pennant_study


class Command(BaseCommand):
    help = "Run Phase 1A pattern studies (pennant + indicators)"

    def add_arguments(self, parser):
        parser.add_argument("--forward-bars", type=int, default=None)
        parser.add_argument("--take-profit", type=float, default=None)
        parser.add_argument("--stop-loss", type=float, default=None)
        parser.add_argument("--skip-indicators", action="store_true")

    def handle(self, *args, **options):
        run = run_pennant_study(
            forward_bars=options["forward_bars"],
            take_profit_pct=options["take_profit"],
            stop_loss_pct=options["stop_loss"],
        )
        self.stdout.write(self.style.SUCCESS(f"Pennant backtest {run.id}"))
        if not options["skip_indicators"]:
            runs = run_indicator_studies(
                forward_bars=options["forward_bars"],
                take_profit_pct=options["take_profit"],
                stop_loss_pct=options["stop_loss"],
            )
            self.stdout.write(self.style.SUCCESS(f"Indicator backtests: {[r.id for r in runs]}"))
