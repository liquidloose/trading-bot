import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getJson } from "../api";
import { niceAxis } from "../utils/niceAxis";
import { shortLabel, wrapAxisLabel } from "../utils/shortLabel";

type PeriodMetric = {
  avg_net_pct: number;
  n: number;
  win_rate: number;
  thin: boolean;
  vs_baseline: number | null;
};

type CompareItem = {
  pattern: string;
  version: number | null;
  metrics: {
    tuning: PeriodMetric;
    held_out: PeriodMetric;
    baseline: PeriodMetric;
  } | null;
  report: {
    tuning?: { n: number; avg_net_pct: number; win_rate: number };
    held_out?: { n: number; avg_net_pct: number; win_rate: number };
    random_baseline_tuning?: { n: number; avg_net_pct: number; win_rate: number };
  } | null;
};

type CompareResponse = {
  items: CompareItem[];
  available: string[];
  min_slice_samples: number;
};

type PatternRow = { key: string; version: number; name: string };

const COLOR = {
  tuning: "#c4a35a",
  held_out: "#3d8f6e",
  baselineStroke: "#b8c4bc",
  baselineFill: "rgba(184, 196, 188, 0.14)",
};

function solidOrHatch(
  series: "tuning" | "held_out",
  thin: boolean
): string {
  return thin ? `url(#hatch-${series})` : COLOR[series];
}

function AxisTick(props: {
  x?: number;
  y?: number;
  payload?: { value: string };
}) {
  const { x = 0, y = 0, payload } = props;
  const lines = wrapAxisLabel(payload?.value ?? "", 11);
  return (
    <g transform={`translate(${x},${y})`}>
      {lines.map((line, i) => (
        <text
          key={i}
          x={0}
          y={0}
          dy={14 + i * 13}
          textAnchor="middle"
          fill="#8fa396"
          fontSize={11}
        >
          {line}
        </text>
      ))}
    </g>
  );
}

function NLabel(props: {
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  value?: number;
}) {
  const { x = 0, y = 0, width = 0, height = 0, value } = props;
  if (value == null) return null;
  // Sit just past the bar tip so n stays readable for + and − bars
  const tip = height >= 0 ? y - 3 : y + height - 3;
  return (
    <text
      x={x + width / 2}
      y={tip}
      textAnchor="middle"
      fill="#c5d0c8"
      fontSize={9}
      fontFamily="var(--mono, ui-monospace, monospace)"
    >
      {`n=${value}`}
    </text>
  );
}

type LegendPayload = { value?: string; color?: string; dataKey?: string | number };

function CompareLegend(props: {
  payload?: LegendPayload[];
  minN: number;
}) {
  const { payload = [], minN } = props;
  return (
    <ul className="compare-legend">
      {payload.map((entry) => {
        const key = String(entry.dataKey ?? entry.value);
        const isBaseline = key === "baseline";
        return (
          <li key={key} className="compare-legend-item">
            <span
              className={
                isBaseline ? "compare-legend-swatch outline" : "compare-legend-swatch"
              }
              style={
                isBaseline
                  ? { borderColor: COLOR.baselineStroke }
                  : { background: entry.color }
              }
            />
            <span>{entry.value}</span>
          </li>
        );
      })}
      <li className="compare-legend-item">
        <span className="compare-legend-swatch hatch" />
        <span>{`Striped = fewer than ${minN} trades (unreliable)`}</span>
      </li>
    </ul>
  );
}

export function CompareView() {
  const [available, setAvailable] = useState<string[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [data, setData] = useState<CompareResponse | null>(null);
  const [names, setNames] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getJson<PatternRow[]>("/api/patterns")
      .then((rows) => {
        const keys = [...new Set(rows.map((r) => r.key))];
        const label: Record<string, string> = {};
        rows.forEach((r) => {
          label[r.key] = r.name || r.key;
        });
        setNames(label);
        setAvailable(keys);
        setSelected(keys); // default: all
      })
      .catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, []);

  useEffect(() => {
    if (!selected.length) {
      setData({ items: [], available, min_slice_samples: 20 });
      return;
    }
    const q = encodeURIComponent(selected.join(","));
    getJson<CompareResponse>(`/api/compare?patterns=${q}`)
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, [selected, available]);

  const chartData = useMemo(
    () =>
      (data?.items ?? [])
        .filter((item) => item.metrics)
        .map((item) => {
          const m = item.metrics!;
          return {
            pattern: item.pattern,
            label: shortLabel(item.pattern, names[item.pattern]),
            fullName: names[item.pattern] || item.pattern,
            tuning: m.tuning.avg_net_pct,
            held_out: m.held_out.avg_net_pct,
            baseline: m.baseline.avg_net_pct,
            tuning_n: m.tuning.n,
            held_out_n: m.held_out.n,
            baseline_n: m.baseline.n,
            tuning_thin: m.tuning.thin,
            held_out_thin: m.held_out.thin,
            baseline_thin: m.baseline.thin,
            tuning_vs_baseline: m.tuning.vs_baseline ?? 0,
            held_out_vs_baseline: m.held_out.vs_baseline ?? 0,
          };
        }),
    [data, names]
  );

  const yAxis = useMemo(() => {
    const vals = chartData.flatMap((d) => [d.tuning, d.held_out, d.baseline]);
    if (!vals.length) return niceAxis(-1, 1);
    return niceAxis(Math.min(...vals), Math.max(...vals));
  }, [chartData]);

  const minN = data?.min_slice_samples ?? 20;

  function toggle(key: string) {
    setSelected((prev) =>
      prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key]
    );
  }

  function selectAll() {
    setSelected(available);
  }

  function selectNone() {
    setSelected([]);
  }

  return (
    <section className="panel">
      <h2>Compare</h2>
      <p className="note">
        Side-by-side patterns with sample counts and baselines. Striped bars mean n &lt; {minN}{" "}
        (unreliable). Random baseline is the outlined series. Prefer the vs-baseline delta in a
        down market.
      </p>
      {error && <p className="note">{error}</p>}

      <div className="compare-picker">
        <div className="compare-picker-actions">
          <button type="button" onClick={selectAll}>
            All
          </button>
          <button type="button" onClick={selectNone}>
            None
          </button>
        </div>
        <div className="compare-picker-list">
          {available.map((key) => (
            <label key={key} className="compare-picker-item">
              <input
                type="checkbox"
                checked={selected.includes(key)}
                onChange={() => toggle(key)}
              />
              <span>{shortLabel(key, names[key])}</span>
            </label>
          ))}
        </div>
      </div>

      <div style={{ width: "100%", height: 460 }}>
        <ResponsiveContainer>
          <BarChart
            data={chartData}
            margin={{ top: 12, right: 16, left: 52, bottom: 56 }}
            barCategoryGap="18%"
          >
            <defs>
              {(["tuning", "held_out"] as const).map((series) => (
                <pattern
                  key={series}
                  id={`hatch-${series}`}
                  patternUnits="userSpaceOnUse"
                  width={7}
                  height={7}
                  patternTransform="rotate(35)"
                >
                  <rect width={7} height={7} fill={COLOR[series]} fillOpacity={0.28} />
                  <line
                    x1={0}
                    y1={0}
                    x2={0}
                    y2={7}
                    stroke={COLOR[series]}
                    strokeWidth={2.2}
                    strokeOpacity={0.9}
                  />
                </pattern>
              ))}
              <pattern
                id="hatch-baseline"
                patternUnits="userSpaceOnUse"
                width={7}
                height={7}
                patternTransform="rotate(35)"
              >
                <rect width={7} height={7} fill={COLOR.baselineFill} />
                <line
                  x1={0}
                  y1={0}
                  x2={0}
                  y2={7}
                  stroke={COLOR.baselineStroke}
                  strokeWidth={2}
                  strokeOpacity={0.85}
                />
              </pattern>
            </defs>
            <CartesianGrid stroke="rgba(231,239,232,0.12)" />
            <XAxis
              dataKey="label"
              stroke="#8fa396"
              interval={0}
              height={52}
              tick={<AxisTick />}
              tickMargin={4}
            />
            <YAxis
              stroke="#8fa396"
              domain={yAxis.domain}
              ticks={yAxis.ticks}
              tickFormatter={(v) => `${Number(v)}`}
              width={48}
            />
            <Tooltip
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const row = payload[0]?.payload as (typeof chartData)[number] | undefined;
                if (!row) return null;
                return (
                  <div className="compare-tooltip">
                    <div>
                      <strong>{row.fullName}</strong>
                    </div>
                    <div>
                      Tuning {row.tuning.toFixed(2)}% · n={row.tuning_n}
                      {row.tuning_thin ? " (thin)" : ""} · vs baseline{" "}
                      {row.tuning_vs_baseline >= 0 ? "+" : ""}
                      {row.tuning_vs_baseline.toFixed(2)}%
                    </div>
                    <div>
                      Held-out {row.held_out.toFixed(2)}% · n={row.held_out_n}
                      {row.held_out_thin ? " (thin)" : ""} · vs baseline{" "}
                      {row.held_out_vs_baseline >= 0 ? "+" : ""}
                      {row.held_out_vs_baseline.toFixed(2)}%
                    </div>
                    <div>
                      Random baseline {row.baseline.toFixed(2)}% · n={row.baseline_n}
                      {row.baseline_thin ? " (thin)" : ""}
                    </div>
                  </div>
                );
              }}
            />
            <Legend
              verticalAlign="top"
              align="left"
              height={48}
              content={<CompareLegend minN={minN} />}
            />
            <Bar dataKey="tuning" name="Tuning avg %" fill={COLOR.tuning} maxBarSize={36}>
              {chartData.map((d) => (
                <Cell key={`t-${d.pattern}`} fill={solidOrHatch("tuning", d.tuning_thin)} />
              ))}
              <LabelList dataKey="tuning_n" content={<NLabel />} />
            </Bar>
            <Bar dataKey="held_out" name="Held-out avg %" fill={COLOR.held_out} maxBarSize={36}>
              {chartData.map((d) => (
                <Cell key={`h-${d.pattern}`} fill={solidOrHatch("held_out", d.held_out_thin)} />
              ))}
              <LabelList dataKey="held_out_n" content={<NLabel />} />
            </Bar>
            <Bar
              dataKey="baseline"
              name="Random baseline %"
              fill={COLOR.baselineFill}
              stroke={COLOR.baselineStroke}
              strokeWidth={1.5}
              strokeDasharray="4 3"
              maxBarSize={36}
            >
              {chartData.map((d) => (
                <Cell
                  key={`b-${d.pattern}`}
                  fill={d.baseline_thin ? "url(#hatch-baseline)" : COLOR.baselineFill}
                  stroke={COLOR.baselineStroke}
                  strokeWidth={1.5}
                  strokeDasharray="4 3"
                />
              ))}
              <LabelList dataKey="baseline_n" content={<NLabel />} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="compare-grid">
        {chartData.map((row) => (
          <div key={row.pattern} className="compare-col">
            <h3>{row.label}</h3>
            <div className="meta">
              <span className={row.tuning_thin ? "thin" : undefined}>
                Tuning n <strong>{row.tuning_n}</strong>
                {row.tuning_thin ? " (thin)" : ""} · avg {row.tuning.toFixed(2)}% · vs base{" "}
                <strong>
                  {row.tuning_vs_baseline >= 0 ? "+" : ""}
                  {row.tuning_vs_baseline.toFixed(2)}%
                </strong>
              </span>
              <span className={row.held_out_thin ? "thin" : undefined}>
                Held-out n <strong>{row.held_out_n}</strong>
                {row.held_out_thin ? " (thin)" : ""} · avg {row.held_out.toFixed(2)}% · vs base{" "}
                <strong>
                  {row.held_out_vs_baseline >= 0 ? "+" : ""}
                  {row.held_out_vs_baseline.toFixed(2)}%
                </strong>
              </span>
              <span className={row.baseline_thin ? "thin" : undefined}>
                Baseline n <strong>{row.baseline_n}</strong>
                {row.baseline_thin ? " (thin)" : ""} · avg {row.baseline.toFixed(2)}%
              </span>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
