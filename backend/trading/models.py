"""Phase 1A research models. Order placement fields exist as seams for Phase 1B."""

from __future__ import annotations

from django.db import models
from pgvector.django import HnswIndex, VectorField


class Bar(models.Model):
    class Timeframe(models.TextChoices):
        M1 = "1m", "1 minute"
        H1 = "1h", "1 hour"
        H4 = "4h", "4 hour"
        D1 = "1d", "1 day"

    source = models.CharField(max_length=32, db_index=True)
    symbol = models.CharField(max_length=16, default="BTC/USD", db_index=True)
    timeframe = models.CharField(max_length=8, choices=Timeframe.choices, db_index=True)
    ts = models.DateTimeField(db_index=True)
    open = models.DecimalField(max_digits=20, decimal_places=8)
    high = models.DecimalField(max_digits=20, decimal_places=8)
    low = models.DecimalField(max_digits=20, decimal_places=8)
    close = models.DecimalField(max_digits=20, decimal_places=8)
    volume = models.DecimalField(max_digits=28, decimal_places=10, default=0)
    is_primary = models.BooleanField(default=False, db_index=True)
    era = models.CharField(max_length=64, blank=True, default="", db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source", "symbol", "timeframe", "ts"],
                name="uniq_bar_source_symbol_tf_ts",
            )
        ]
        indexes = [
            models.Index(fields=["symbol", "timeframe", "ts"]),
            models.Index(fields=["is_primary", "timeframe", "ts"]),
        ]
        ordering = ["ts"]

    def __str__(self) -> str:
        return f"{self.source} {self.symbol} {self.timeframe} {self.ts}"


class FearGreed(models.Model):
    day = models.DateField(unique=True)
    value = models.PositiveSmallIntegerField()
    label = models.CharField(max_length=64)

    class Meta:
        ordering = ["day"]
        verbose_name_plural = "Fear & Greed"

    def __str__(self) -> str:
        return f"{self.day}: {self.value} ({self.label})"


class MarketEvent(models.Model):
    class EventType(models.TextChoices):
        FOMC = "fomc", "FOMC"
        CPI = "cpi", "CPI"
        OTHER = "other", "Other"

    event_type = models.CharField(max_length=16, choices=EventType.choices)
    day = models.DateField(db_index=True)
    title = models.CharField(max_length=255, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["event_type", "day"], name="uniq_event_type_day")
        ]
        ordering = ["day"]

    def __str__(self) -> str:
        return f"{self.event_type} {self.day}"


class ContextSeries(models.Model):
    """Placeholder for ETF flows / stablecoin / funding (filters later; not Phase 1A study)."""

    series = models.CharField(max_length=64, db_index=True)
    ts = models.DateTimeField(db_index=True)
    value = models.DecimalField(max_digits=28, decimal_places=10)
    meta = models.JSONField(default=dict, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["series", "ts"], name="uniq_context_series_ts")
        ]
        verbose_name_plural = "Context series"


class PatternDefinition(models.Model):
    key = models.CharField(max_length=64, db_index=True)
    version = models.PositiveIntegerField()
    name = models.CharField(max_length=128)
    description = models.TextField()
    params = models.JSONField(default=dict)
    locked_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["key", "version"], name="uniq_pattern_key_version")
        ]
        ordering = ["key", "-version"]

    def __str__(self) -> str:
        return f"{self.key}@v{self.version}"


class Detection(models.Model):
    definition = models.ForeignKey(
        PatternDefinition, on_delete=models.PROTECT, related_name="detections"
    )
    symbol = models.CharField(max_length=16, default="BTC/USD")
    timeframe = models.CharField(max_length=8, default="4h")
    source = models.CharField(max_length=32)
    detected_at = models.DateTimeField(db_index=True)
    pole_start = models.DateTimeField()
    pole_end = models.DateTimeField()
    pennant_start = models.DateTimeField(null=True, blank=True)
    pennant_end = models.DateTimeField(null=True, blank=True)
    breakout_at = models.DateTimeField(null=True, blank=True)
    # Shape measurements (pennant) / signal metadata (indicators)
    pole_rise_pct = models.FloatField(null=True, blank=True)
    pole_length_bars = models.PositiveIntegerField(null=True, blank=True)
    pennant_length_bars = models.PositiveIntegerField(null=True, blank=True)
    convergence = models.FloatField(null=True, blank=True)
    volume_drop = models.FloatField(null=True, blank=True)
    breakout_strength = models.FloatField(null=True, blank=True)
    measurements = models.JSONField(default=dict, blank=True)
    chart_payload = models.JSONField(default=dict, blank=True)
    near_event = models.BooleanField(default=False)
    era = models.CharField(max_length=64, blank=True, default="")
    weekday = models.PositiveSmallIntegerField(null=True, blank=True)
    is_weekend = models.BooleanField(default=False)
    fear_greed = models.PositiveSmallIntegerField(null=True, blank=True)
    rsi = models.FloatField(null=True, blank=True)
    ma_trend = models.CharField(max_length=16, blank=True, default="")

    class Meta:
        indexes = [
            models.Index(fields=["definition", "detected_at"]),
            models.Index(fields=["timeframe", "detected_at"]),
        ]
        ordering = ["detected_at"]

    def __str__(self) -> str:
        return f"{self.definition_id} @ {self.detected_at}"


class Outcome(models.Model):
    detection = models.OneToOneField(Detection, on_delete=models.CASCADE, related_name="outcome")
    forward_bars = models.PositiveIntegerField(default=12)
    entry_price = models.DecimalField(max_digits=20, decimal_places=8)
    exit_price = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    exit_reason = models.CharField(max_length=32, blank=True, default="")
    max_favorable_pct = models.FloatField(null=True, blank=True)
    max_adverse_pct = models.FloatField(null=True, blank=True)
    raw_return_pct = models.FloatField(null=True, blank=True)
    net_return_pct = models.FloatField(null=True, blank=True)  # after fees + slippage
    is_winner = models.BooleanField(null=True)
    take_profit_pct = models.FloatField(null=True, blank=True)
    stop_loss_pct = models.FloatField(null=True, blank=True)
    period_label = models.CharField(max_length=16, default="tuning")  # tuning | held_out
    # FOMC/CPI policy comparison results (side by side; do not pick one)
    policy_normal_net_pct = models.FloatField(null=True, blank=True)
    policy_halt_net_pct = models.FloatField(null=True, blank=True)
    policy_reduced_net_pct = models.FloatField(null=True, blank=True)
    extras = models.JSONField(default=dict, blank=True)

    def __str__(self) -> str:
        return f"outcome:{self.detection_id}"


class SimilarityWindow(models.Model):
    symbol = models.CharField(max_length=16, default="BTC/USD")
    timeframe = models.CharField(max_length=8, default="4h")
    source = models.CharField(max_length=32)
    window_start = models.DateTimeField(db_index=True)
    window_end = models.DateTimeField()
    forward_complete = models.BooleanField(default=False)
    volatility = models.FloatField()
    fear_greed = models.FloatField(null=True, blank=True)
    embedding = VectorField(dimensions=64)
    forward_return_pct = models.FloatField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source", "symbol", "timeframe", "window_start"],
                name="uniq_similarity_window",
            )
        ]
        indexes = [
            HnswIndex(
                name="similarity_embedding_hnsw",
                fields=["embedding"],
                m=16,
                ef_construction=64,
                opclasses=["vector_cosine_ops"],
            )
        ]


class LookalikeCheck(models.Model):
    checked_at = models.DateTimeField(db_index=True)
    detection = models.ForeignKey(
        Detection, null=True, blank=True, on_delete=models.SET_NULL, related_name="lookalikes"
    )
    match_count = models.PositiveIntegerField(default=0)
    win_rate = models.FloatField(null=True, blank=True)
    avg_move_pct = models.FloatField(null=True, blank=True)
    would_skip = models.BooleanField(default=False)
    mode = models.CharField(max_length=32, default="record_only")  # Phase 1B live seam
    details = models.JSONField(default=dict, blank=True)


class Decision(models.Model):
    """Trade journal seam — Phase 1A may log research decisions; fills belong to 1B."""

    created_at = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=32)  # buy/sell/hold/skip/research
    reason = models.TextField()
    detection = models.ForeignKey(
        Detection, null=True, blank=True, on_delete=models.SET_NULL, related_name="decisions"
    )
    payload = models.JSONField(default=dict, blank=True)


class Order(models.Model):
    """Phase 1B seam — no live/paper placement in Phase 1A."""

    created_at = models.DateTimeField(auto_now_add=True)
    client_order_id = models.CharField(max_length=64, unique=True)
    status = models.CharField(max_length=32, default="planned")
    side = models.CharField(max_length=8)
    notional = models.DecimalField(max_digits=16, decimal_places=2)
    payload = models.JSONField(default=dict, blank=True)


class BacktestRun(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    definition = models.ForeignKey(
        PatternDefinition, on_delete=models.PROTECT, related_name="backtests"
    )
    start = models.DateTimeField()
    end = models.DateTimeField()
    settings = models.JSONField(default=dict)
    report = models.JSONField(default=dict)
    label = models.CharField(max_length=128, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"backtest {self.id} {self.definition}"


class OverlapCheck(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    source_a = models.CharField(max_length=32)
    source_b = models.CharField(max_length=32)
    timeframe = models.CharField(max_length=8)
    overlap_bars = models.PositiveIntegerField()
    median_abs_close_diff_pct = models.FloatField()
    p95_abs_close_diff_pct = models.FloatField()
    details = models.JSONField(default=dict, blank=True)
