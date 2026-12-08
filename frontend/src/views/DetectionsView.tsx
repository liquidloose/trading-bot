import { useEffect, useRef, useState } from "react";
import {
  createChart,
  type IChartApi,
  type ISeriesApi,
  type CandlestickData,
  type Time,
} from "lightweight-charts";
import { getJson } from "../api";

type Bar = {
  ts: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
};

type Detection = {
  id: number;
  pattern: string;
  detected_at: string;
  chart: {
    pole?: { start: string; end: string };
    pennant?: { start: string; end: string; upper: number[][]; lower: number[][] };
    breakout?: string;
  };
  outcome?: {
    net_return_pct: number;
    period_label: string;
    is_winner: boolean;
  } | null;
  pole_rise_pct?: number;
  pennant_length_bars?: number;
};

const BAR_SECONDS = 4 * 3600;

function centerOnDetection(chart: IChartApi, detectedAt: string) {
  const t = Math.floor(new Date(detectedAt).getTime() / 1000);
  try {
    chart.timeScale().setVisibleRange({
      from: (t - 48 * BAR_SECONDS) as Time,
      to: (t + 24 * BAR_SECONDS) as Time,
    });
  } catch {
    // Range may fall outside loaded data; keep current view.
    chart.timeScale().scrollToPosition(0, false);
  }
}

export function DetectionsView() {
  const ref = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const [detections, setDetections] = useState<Detection[]>([]);
  const [selected, setSelected] = useState<Detection | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [bars, dets] = await Promise.all([
          getJson<Bar[]>("/api/bars?timeframe=4h&limit=500"),
          getJson<Detection[]>("/api/detections?pattern=bull_pennant&limit=100"),
        ]);
        if (cancelled) return;
        setDetections(dets);
        if (!ref.current) return;
        if (chartRef.current) chartRef.current.remove();
        const chart = createChart(ref.current, {
          layout: {
            background: { color: "transparent" },
            textColor: "#8fa396",
          },
          grid: {
            vertLines: { color: "rgba(231,239,232,0.06)" },
            horzLines: { color: "rgba(231,239,232,0.06)" },
          },
          width: ref.current.clientWidth,
          height: ref.current.clientHeight,
        });
        const series = chart.addCandlestickSeries({
          upColor: "#3d8f6e",
          downColor: "#b85c4a",
          borderVisible: false,
          wickUpColor: "#3d8f6e",
          wickDownColor: "#b85c4a",
        });
        const data: CandlestickData[] = bars.map((b) => ({
          time: Math.floor(new Date(b.ts).getTime() / 1000) as Time,
          open: b.open,
          high: b.high,
          low: b.low,
          close: b.close,
        }));
        series.setData(data);
        chartRef.current = chart;
        seriesRef.current = series;
        if (dets[0]) {
          setSelected(dets[0]);
          centerOnDetection(chart, dets[0].detected_at);
        } else {
          chart.timeScale().fitContent();
        }
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      }
    })();
    return () => {
      cancelled = true;
      chartRef.current?.remove();
      chartRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!selected || !seriesRef.current || !chartRef.current) return;
    const markers = [
      {
        time: Math.floor(new Date(selected.detected_at).getTime() / 1000) as Time,
        position: "aboveBar" as const,
        color: "#c4a35a",
        shape: "arrowDown" as const,
        text: "breakout",
      },
    ];
    seriesRef.current.setMarkers(markers);
    centerOnDetection(chartRef.current, selected.detected_at);
  }, [selected]);

  return (
    <section className="panel">
      <h2>Detections</h2>
      <p className="note">
        Each bull pennant is drawn on 4h candles. Select a row to mark its breakout and center the
        chart.
      </p>
      {error && <p className="note">{error}</p>}
      <div id="chart" ref={ref} />
      <table className="table">
        <thead>
          <tr>
            <th>Detected</th>
            <th>Pole rise</th>
            <th>Pennant bars</th>
            <th>Net %</th>
            <th>Period</th>
          </tr>
        </thead>
        <tbody>
          {detections.map((d) => (
            <tr
              key={d.id}
              onClick={() => setSelected(d)}
              style={{
                cursor: "pointer",
                background: selected?.id === d.id ? "rgba(196,163,90,0.12)" : undefined,
              }}
            >
              <td>{new Date(d.detected_at).toISOString().slice(0, 16)}</td>
              <td>{d.pole_rise_pct?.toFixed(2) ?? "—"}</td>
              <td>{d.pennant_length_bars ?? "—"}</td>
              <td>{d.outcome?.net_return_pct?.toFixed(2) ?? "—"}</td>
              <td>{d.outcome?.period_label ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
