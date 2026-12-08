from django.contrib import admin

from trading import models


@admin.register(models.Bar)
class BarAdmin(admin.ModelAdmin):
    list_display = ("ts", "source", "timeframe", "close", "volume", "is_primary", "era")
    list_filter = ("source", "timeframe", "is_primary", "era")
    date_hierarchy = "ts"
    search_fields = ("source", "symbol")


@admin.register(models.FearGreed)
class FearGreedAdmin(admin.ModelAdmin):
    list_display = ("day", "value", "label")
    date_hierarchy = "day"


@admin.register(models.MarketEvent)
class MarketEventAdmin(admin.ModelAdmin):
    list_display = ("day", "event_type", "title")
    list_filter = ("event_type",)


@admin.register(models.PatternDefinition)
class PatternDefinitionAdmin(admin.ModelAdmin):
    list_display = ("key", "version", "name", "locked_at", "is_active")


@admin.register(models.Detection)
class DetectionAdmin(admin.ModelAdmin):
    list_display = (
        "detected_at",
        "definition",
        "pole_rise_pct",
        "pennant_length_bars",
        "near_event",
        "era",
    )
    list_filter = ("definition", "near_event", "era", "is_weekend")
    date_hierarchy = "detected_at"


@admin.register(models.Outcome)
class OutcomeAdmin(admin.ModelAdmin):
    list_display = (
        "detection",
        "net_return_pct",
        "is_winner",
        "period_label",
        "policy_normal_net_pct",
        "policy_halt_net_pct",
        "policy_reduced_net_pct",
    )
    list_filter = ("period_label", "is_winner")


@admin.register(models.BacktestRun)
class BacktestRunAdmin(admin.ModelAdmin):
    list_display = ("id", "definition", "created_at", "label")
    readonly_fields = ("report", "settings")


admin.site.register(models.ContextSeries)
admin.site.register(models.SimilarityWindow)
admin.site.register(models.LookalikeCheck)
admin.site.register(models.Decision)
admin.site.register(models.Order)
admin.site.register(models.OverlapCheck)
