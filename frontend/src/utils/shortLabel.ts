/** Compact axis / picker labels for pattern keys. */
const SHORT: Record<string, string> = {
  bull_pennant: "Bull pennant",
  golden_cross: "Golden cross",
  rsi_bullish_divergence: "RSI divergence",
  bollinger_squeeze_breakout: "Bollinger squeeze",
  macd_bullish_cross: "MACD cross",
};

export function shortLabel(key: string, name?: string): string {
  if (SHORT[key]) return SHORT[key];
  const ma = key.match(/^price_above_ma_(\d+)$/);
  if (ma) return `Price > MA${ma[1]}`;
  if (name) {
    return name.replace(/\s*\(.*\)\s*$/, "").replace(/\s+breakout$/i, "").trim() || key;
  }
  return key.replace(/_/g, " ");
}

/** Split a label into up to two lines for a horizontal axis tick. */
export function wrapAxisLabel(text: string, maxLen = 12): string[] {
  if (text.length <= maxLen) return [text];
  const parts = text.split(/\s+/);
  if (parts.length < 2) return [text];
  let best = 1;
  let bestScore = Infinity;
  for (let i = 1; i < parts.length; i++) {
    const a = parts.slice(0, i).join(" ");
    const b = parts.slice(i).join(" ");
    const score = Math.max(a.length, b.length);
    if (score < bestScore) {
      bestScore = score;
      best = i;
    }
  }
  return [parts.slice(0, best).join(" "), parts.slice(best).join(" ")];
}
