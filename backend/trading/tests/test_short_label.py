"""Mirror of frontend/src/utils/shortLabel.ts shortLabel() — keep display names in sync."""


def short_label(key: str, name: str | None = None) -> str:
    short = {
        "bull_pennant": "Bull pennant",
        "golden_cross": "Golden cross",
        "rsi_bullish_divergence": "RSI divergence",
        "bollinger_squeeze_breakout": "Bollinger squeeze",
        "macd_bullish_cross": "MACD cross",
    }
    if key in short:
        return short[key]
    if key.startswith("price_above_ma_"):
        period = key.removeprefix("price_above_ma_")
        if period.isdigit():
            return f"Price > MA{period}"
    if name:
        cleaned = name
        if "(" in cleaned:
            cleaned = cleaned[: cleaned.index("(")].strip()
        if cleaned.lower().endswith(" breakout"):
            cleaned = cleaned[: -len(" breakout")].strip()
        return cleaned or key
    return key.replace("_", " ")


def test_short_labels_match_user_examples():
    assert short_label("bollinger_squeeze_breakout") == "Bollinger squeeze"
    assert short_label("bull_pennant") == "Bull pennant"
    assert short_label("price_above_ma_20") == "Price > MA20"
    assert short_label("golden_cross") == "Golden cross"
